# Election Commission of India - Prime Minister Election (demo)

Flask OTP + face-capture voting demo. Any voter can register with their own Gmail address; the app sends the OTP to that Gmail. Candidates and logos are created automatically.

## Run (Windows)
    python -m pip install -r requirements.txt
    set SMTP_HOST=smtp.gmail.com
    set SMTP_USER=your-sender-gmail@gmail.com
    set SMTP_PASS=your-gmail-app-password-without-spaces
    set ADMIN_PASSWORD=choose-a-password
    python app.py
Open http://127.0.0.1:5000  |  Admin: http://127.0.0.1:5000/admin
Skip the SMTP lines to see the OTP in the terminal instead.
Uses a new database file (voting3.db). Delete it to reset all votes.

### Voter Gmail access
The voter email is not hard-coded to one person. Any valid `@gmail.com` address can register once and receive its own OTP. The `SMTP_USER` account is only the sender account used by the application; it does not restrict who can vote.

For Gmail SMTP, use a Google App Password for `SMTP_PASS` rather than your normal Gmail password.
