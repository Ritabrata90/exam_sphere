# System architecture

ExamSphere is a server-rendered Flask application backed by SQLite.

## Request flow

1. Flask resolves a route and loads the signed-in user from the session.
2. Role-protected routes enforce student or administrator access.
3. Route handlers use parameterized SQLite queries through the request-scoped database connection.
4. Jinja templates render pages; static assets provide responsive styling and the exam countdown.

## Data model

- **users**: unique username and email, password hash, and `admin`/`student` role.
- **exams**: title, description, duration, publish state, and creator.
- **questions / options**: ordered exam questions, point values, answer choices, and correct-choice flags.
- **attempts**: one record per student and exam, with start/completion times and score.
- **answers**: selected choices for submitted attempts.

Foreign-key cascades remove exam questions, options, attempts, and submitted answers when an exam is deleted. A unique constraint enforces one attempt per student per exam.

## Roles

- Students can register, view published exams, submit an attempt, and view their own results.
- Administrators are provisioned with `flask --app app create-admin`; there is no public admin registration. Administrators can create and publish exams and add questions.

## Local database

`database/schema.sql` initializes the SQLite database when the Flask app starts. The default database path is `instance/examsphere.sqlite` and can be overridden with `EXAMSPHERE_DATABASE`.
