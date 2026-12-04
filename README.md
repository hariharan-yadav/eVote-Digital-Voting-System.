# eVote – Digital Voting System

A web-based Digital Voting System developed using Python and Flask to demonstrate a simple, organized and secure electronic voting workflow.

## About the Project

eVote is an academic project designed to digitize the voting process. It provides a web interface where eligible voters can register, verify their identity, view candidates and cast their vote.

The system also includes administrative functionality for managing elections and viewing results.

## Features

- **Voter Registration:** Allows users to register through the application.
- **Email OTP Verification:** Uses Gmail-based OTP verification during registration.
- **Webcam Photo Capture:** Supports capturing a voter photo through a webcam.
- **Candidate Selection:** Allows voters to select a candidate or choose NOTA.
- **One-Vote Validation:** Checks voting records to prevent multiple votes.
- **Admin Dashboard:** Provides administrative election management features.
- **Election Results:** Displays voting results and winner information.
- **Eligible Voter Management:** Supports uploading an eligible-voter list.
- **Face Verification:** Includes a face-matching feature intended to help identify duplicate registrations.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| HTML | Web page structure |
| CSS | User interface styling |
| JavaScript | Frontend interactions |
| SQLite | Database management |
| Gmail SMTP | Email OTP verification |
| OpenCV | Webcam photo capture |
| Face Recognition | Face-matching functionality |

## Project Structure

```text
eVote-Digital-Voting-System/
│
├── static/          # CSS, JavaScript and static assets
├── templates/       # HTML templates
├── app.py           # Main Flask application
├── requirements.txt # Python dependencies
└── README.md        # Project documentation
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Hariharan825-ff/eVote-Digital-Voting-System.git
```

### 2. Open the Project Folder

```bash
cd eVote-Digital-Voting-System
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Run the Application

```bash
python app.py
```

Open the local URL displayed in your terminal.

## Security and Usage Disclaimer

This project is developed for educational and demonstration purposes only. It is not certified or approved for conducting real-world elections.

- Use test data rather than real voter information.
- Keep email credentials and secret keys out of the repository.
- Face-matching functionality requires separate testing and validation.
- Do not treat the prototype as a production-grade voting or identity-verification system.

## Project Objective

The objective of eVote is to explore how web technologies, database management, email verification and identity-validation concepts can be combined to create a digital voting application.

---

**Developed as an academic project using Python and Flask.**
