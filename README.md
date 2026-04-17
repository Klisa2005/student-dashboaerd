# Student Dashboard

A simple Flask student dashboard app with authentication, student CRUD, and a clean UI.

## Features

- User registration and login with email or username
- Password hashing
- Dashboard with student count summary
- Add, edit, and delete student records
- Flash messages and form validation
- Responsive UI using Jinja2 templates

## Getting Started

1. Create a virtual environment:
   ```bash
   python -m venv venv
   .\venv\Scripts\activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the app:
   ```bash
   python app.py
   ```
4. Open `http://127.0.0.1:5000` in your browser.

## Notes

- Use a secure secret key in `app.py` before deploying.
- The SQLite database file is created automatically on first run.
