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
- SQLite for local development and Neon PostgreSQL for deployment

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

## Deploy to Vercel

1. Create a Neon PostgreSQL database and copy its pooled connection string.
2. Import this GitHub repository into Vercel.
3. Add these Production environment variables in the Vercel project settings:
   - `DATABASE_URL`: the Neon pooled connection string
   - `EXAMSPHERE_SECRET_KEY`: a long, random secret
4. Deploy. The PostgreSQL schema is initialized automatically on startup.
5. To create the first administrator, set `DATABASE_URL` and `EXAMSPHERE_SECRET_KEY` in your local shell and run:

   ```powershell
   flask --app app create-admin
   ```

Never commit database credentials or production secrets. Vercel deployments require the persistent PostgreSQL database; the local SQLite file is not used there.

## Tests

Run the included standard-library test suite:

```powershell
py -m unittest discover -s tests -v
```

## Project layout

- `app.py`, `config.py`: Flask application, routes, and configuration
- `database/schema.sql`, `database/schema.postgres.sql`: SQLite and PostgreSQL schemas; `database.sql` is a root-level SQLite copy
- `templates/`: shared, admin, student, and exam pages
- `static/`: application styles and the exam countdown
- `tests/`: focused integration tests
- `docs/`: architecture overview and project report

For production, set a strong `EXAMSPHERE_SECRET_KEY`, disable Flask debug mode, use HTTPS, and place the app behind a production WSGI server.
