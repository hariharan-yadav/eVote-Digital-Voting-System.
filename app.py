import base64, binascii, hashlib, hmac, os, re, secrets, smtplib, sqlite3, time
from email.message import EmailMessage
from functools import wraps

import click
from flask import (Flask, flash, g, redirect, render_template, request,
                   session, url_for)

app = Flask(__name__)
# Set SECRET_KEY in the environment so sessions survive restarts.
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  MAX_CONTENT_LENGTH=1024 * 1024)

DB_PATH = os.environ.get("DB_PATH", "voting3.db")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "change-me")
OTP_TTL = 300        # seconds an OTP stays valid
MAX_ATTEMPTS = 3     # wrong guesses before the OTP is void
RESEND_GAP = 30      # seconds between OTP requests

SCHEMA = """
CREATE TABLE IF NOT EXISTS voters (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
  has_voted INTEGER NOT NULL DEFAULT 0, face_photo TEXT, voted_at TEXT);
CREATE TABLE IF NOT EXISTS candidates (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, party TEXT NOT NULL, logo TEXT NOT NULL DEFAULT '');
-- votes deliberately has no voter column: the ballot stays secret.
CREATE TABLE IF NOT EXISTS votes (
  id INTEGER PRIMARY KEY, candidate_id INTEGER NOT NULL REFERENCES candidates(id));
CREATE TABLE IF NOT EXISTS otps (
  voter_pk INTEGER PRIMARY KEY, otp_hash TEXT NOT NULL,
  expires REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, sent_at REAL NOT NULL);
"""

# ---------- database ----------
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    conn = g.pop("db", None)
    if conn:
        conn.close()

CANDIDATES = [
    ("Narendra Modi", "Bharatiya Janata Party", "bjp.png"),
    ("Rahul Gandhi", "Indian National Congress", "inc.png"),
    ("Annamalai Kuppusamy", "We The Leaders", "wtl.png"),
]

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(SCHEMA)
        if not conn.execute("SELECT 1 FROM candidates").fetchone():
            conn.executemany("INSERT INTO candidates (name, party, logo) VALUES (?,?,?)", CANDIDATES)

# ---------- OTP helpers ----------
def hash_otp(voter_pk, otp):
    msg = f"{voter_pk}:{otp}".encode()
    return hmac.new(app.secret_key.encode(), msg, hashlib.sha256).hexdigest()

def send_otp(email, otp):
    host = os.environ.get("SMTP_HOST")
    if not host:  # dev mode: print to the terminal instead of emailing
        print(f"\n[DEV] OTP for {email}: {otp}\n")
        return
    msg = EmailMessage()
    msg["Subject"] = f"Your voting OTP is {otp}"
    msg["From"] = os.environ.get("SMTP_FROM", os.environ.get("SMTP_USER", ""))
    msg["To"] = email
    msg.set_content(f"Your one-time password is {otp}. It expires in "
                    f"{OTP_TTL // 60} minutes. Do not share it with anyone.")
    with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", 587)), timeout=20) as s:
        s.starttls()
        s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])
        s.send_message(msg)

def issue_otp(voter):
    now = time.time()
    row = db().execute("SELECT sent_at FROM otps WHERE voter_pk=?", (voter["id"],)).fetchone()
    if row and now - row["sent_at"] < RESEND_GAP:
        return "wait"
    otp = f"{secrets.randbelow(10**6):06d}"
    db().execute("INSERT OR REPLACE INTO otps VALUES (?,?,?,0,?)",
                 (voter["id"], hash_otp(voter["id"], otp), now + OTP_TTL, now))
    db().commit()
    try:
        send_otp(voter["email"], otp)
    except Exception as e:  # show the real reason in the terminal
        print(f"\n[EMAIL ERROR] could not send to {voter['email']}: {e!r}\n")
        db().execute("DELETE FROM otps WHERE voter_pk=?", (voter["id"],))
        db().commit()
        return "error"
    return "sent"

# ---------- page helpers ----------
STEPS = {"index": 1, "verify": 2, "vote": 3, "done": 4}

@app.context_processor
def inject():
    ctx = {"step": STEPS.get(request.endpoint)}
    if request.endpoint == "index":
        ctx["preview"] = db().execute("SELECT * FROM candidates ORDER BY id").fetchall()
    return ctx

def mask_email(email):
    name, _, domain = email.partition("@")
    if len(name) <= 2:
        return name[:1] + "*@" + domain
    return name[0] + "*" * (len(name) - 2) + name[-1] + "@" + domain

def otp_state(pk):
    row = db().execute("SELECT expires, sent_at FROM otps WHERE voter_pk=?", (pk,)).fetchone()
    if not row:
        return 0, 0
    now = time.time()
    return max(0, int(row["expires"] - now)), max(0, int(row["sent_at"] + RESEND_GAP - now))

@app.route("/resend", methods=["POST"])
def resend():
    pk = session.get("pending")
    if not pk:
        return redirect(url_for("index"))
    voter = db().execute("SELECT * FROM voters WHERE id=?", (pk,)).fetchone()
    result = issue_otp(voter)
    flash({"sent": "A new OTP has been sent.",
           "error": "We couldn't send the email. Try again in a moment."}.get(
          result, f"Please wait {RESEND_GAP} seconds before requesting another OTP."))
    return redirect(url_for("verify"))

# ---------- voter flow ----------
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        name = request.form.get("name", "").strip()[:80]
        email = request.form.get("email", "").strip().lower()
        if not name or not EMAIL_RE.match(email):
            flash("Enter your full name and a valid email address.")
            return render_template("index.html")
        if not request.form.get("consent"):
            flash("You must agree to the photo capture to continue.")
            return render_template("index.html")
        conn = db()
        voter = conn.execute("SELECT * FROM voters WHERE email=?", (email,)).fetchone()
        if voter and voter["has_voted"]:
            flash("This email has already been used to vote.")
            return render_template("index.html")
        if voter:
            conn.execute("UPDATE voters SET name=? WHERE id=?", (name, voter["id"]))
        else:
            conn.execute("INSERT INTO voters (name, email) VALUES (?,?)", (name, email))
        conn.commit()
        voter = conn.execute("SELECT * FROM voters WHERE email=?", (email,)).fetchone()
        result = issue_otp(voter)
        if result == "error":
            flash("We couldn't send the email. Check the address and try again.")
            return render_template("index.html")
        if result == "wait":
            flash(f"Please wait {RESEND_GAP} seconds before requesting another OTP.")
            return render_template("index.html")
        session.clear()
        session["pending"] = voter["id"]
        return redirect(url_for("verify"))
    return render_template("index.html")

@app.route("/verify", methods=["GET", "POST"])
def verify():
    pk = session.get("pending")
    if not pk:
        return redirect(url_for("index"))
    if request.method == "POST":
        row = db().execute("SELECT * FROM otps WHERE voter_pk=?", (pk,)).fetchone()
        if not row or time.time() > row["expires"] or row["attempts"] >= MAX_ATTEMPTS:
            flash("This OTP has expired or is locked. Request a new one.")
            return redirect(url_for("index"))
        guess = request.form.get("otp", "").strip()
        if hmac.compare_digest(row["otp_hash"], hash_otp(pk, guess)):
            db().execute("DELETE FROM otps WHERE voter_pk=?", (pk,))
            db().commit()
            session.pop("pending")
            session["verified"] = pk
            return redirect(url_for("vote"))
        db().execute("UPDATE otps SET attempts=attempts+1 WHERE voter_pk=?", (pk,))
        db().commit()
        left = MAX_ATTEMPTS - row["attempts"] - 1
        flash(f"Wrong OTP. {left} attempt(s) left." if left else
              "Too many wrong attempts. Request a new OTP.")
        if not left:
            return redirect(url_for("index"))
    voter = db().execute("SELECT email FROM voters WHERE id=?", (pk,)).fetchone()
    remaining, wait = otp_state(pk)
    return render_template("verify.html", masked=mask_email(voter["email"]),
                           remaining=remaining, wait=wait)

def valid_photo(data):
    """Accept only a reasonably small JPEG sent as a data URL."""
    prefix = "data:image/jpeg;base64,"
    if not data or not data.startswith(prefix) or len(data) > 600_000:
        return False
    try:
        return base64.b64decode(data[len(prefix):], validate=True)[:2] == b"\xff\xd8"
    except (binascii.Error, ValueError):
        return False

@app.route("/vote", methods=["GET", "POST"])
def vote():
    pk = session.get("verified")
    if not pk:
        return redirect(url_for("index"))
    candidates = db().execute("SELECT * FROM candidates ORDER BY id").fetchall()
    if request.method == "POST":
        cid = request.form.get("candidate", type=int)
        photo = request.form.get("photo", "")
        if cid not in [c["id"] for c in candidates]:
            flash("Choose a candidate to continue.")
        elif not valid_photo(photo):
            flash("Capture your face photo before submitting.")
        else:
            conn = db()
            # Atomic: only succeeds if this voter hasn't voted yet.
            done = conn.execute(
                "UPDATE voters SET has_voted=1, face_photo=?, voted_at=datetime('now') "
                "WHERE id=? AND has_voted=0", (photo, pk))
            if done.rowcount == 1:
                conn.execute("INSERT INTO votes (candidate_id) VALUES (?)", (cid,))
            conn.commit()
            session.clear()
            return redirect(url_for("done", ok=done.rowcount))
    return render_template("vote.html", candidates=candidates)

@app.route("/done")
def done():
    return render_template("done.html", ok=request.args.get("ok") == "1")

# ---------- admin ----------
def admin_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not session.get("admin"):
            return redirect(url_for("admin_login"))
        return f(*a, **kw)
    return wrapper

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        if hmac.compare_digest(request.form.get("password", ""), ADMIN_PASSWORD):
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("Incorrect password.")
    return render_template("admin_login.html")

def tally():
    rows = db().execute(
        """SELECT c.id, c.name, c.party, c.logo, COUNT(v.id) AS total FROM candidates c
           LEFT JOIN votes v ON v.candidate_id=c.id GROUP BY c.id ORDER BY c.id""").fetchall()
    return [dict(r) for r in rows]

def turnout():
    r = db().execute("SELECT COUNT(*) AS n, COALESCE(SUM(has_voted),0) AS v FROM voters").fetchone()
    return r["n"], r["v"]

@app.route("/admin")
@admin_required
def admin():
    results = tally()
    registered, voted = turnout()
    voters = db().execute("SELECT name, email, face_photo, voted_at FROM voters "
                          "WHERE has_voted=1 ORDER BY voted_at DESC").fetchall()
    return render_template("admin.html", results=results, registered=registered,
                           voted=voted, voters=voters)

@app.route("/admin/results.json")
@admin_required
def admin_results():
    registered, voted = turnout()
    return {"results": tally(), "registered": registered, "voted": voted}

# ---------- CLI ----------
@app.cli.command("seed")
def seed():
    """Candidates are created automatically; kept so old instructions still work."""
    init_db()
    click.echo("Candidates are ready.")

init_db()

if __name__ == "__main__":
    app.run(debug=True)
