# ExamSphere

ExamSphere is a Flask-based online multiple-choice exam application. Administrators create exams, write questions, and publish assessments. Students register, complete each published exam once, and see an automatically calculated result.

## Features

- Student registration and sign-in with securely hashed passwords
- Administrator account creation through a Flask CLI command
- Teacher sign-in opens the exam creation form; student sign-in opens the exam dashboard
- Admin exam and question management, including draft/publish and delete
- One multiple-choice attempt per student and exam
- Per-question points and automatic score calculation
- Exam timer in the browser and result summaries
- SQLite database initialized automatically

## Requirements

- Python 3.9+
- Dependencies from `requirements.txt`

## Run locally

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:EXAMSPHERE_SECRET_KEY = "replace-with-a-long-random-value"
flask --app app run --debug
```

Open `http://127.0.0.1:5000`. The SQLite database is created at `instance/examsphere.sqlite` on first run. Set `EXAMSPHERE_DATABASE` to use another database file.

Create an administrator in a second terminal:

```powershell
flask --app app create-admin
```

The CLI prompts for the username, email, and password. Public registration creates student accounts only.

## Tests

Run the included standard-library test suite:

```powershell
py -m unittest discover -s tests -v
```

## Project layout

- `app.py`, `config.py`: Flask application, routes, and configuration
- `database/schema.sql`: SQLite schema; `database.sql` is a root-level copy
- `templates/`: shared, admin, student, and exam pages
- `static/`: application styles and the exam countdown
- `tests/`: focused integration tests
- `docs/`: architecture overview and project report

For production, set a strong `EXAMSPHERE_SECRET_KEY`, disable Flask debug mode, use HTTPS, and place the app behind a production WSGI server.
