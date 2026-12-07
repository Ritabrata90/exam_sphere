import os
import re
import sqlite3
from functools import wraps

import click
import psycopg
from flask import (
    Flask,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config


class PostgresConnection:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, parameters=()):
        return self.connection.execute(query.replace("?", "%s"), parameters)

    def executemany(self, query, parameters):
        return self.connection.cursor().executemany(query.replace("?", "%s"), parameters)

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()


def get_db():
    if "db" not in g:
        database_url = current_app.config.get("DATABASE_URL")
        if database_url:
            from psycopg.rows import dict_row

            g.db = PostgresConnection(
                psycopg.connect(database_url, row_factory=dict_row)
            )
        else:
            database = current_app.config["DATABASE"]
            os.makedirs(os.path.dirname(os.path.abspath(database)), exist_ok=True)
            g.db = sqlite3.connect(database)
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    database = g.pop("db", None)
    if database is not None:
        database.close()


def init_db():
    if current_app.config.get("DATABASE_URL"):
        with current_app.open_resource("database/schema.postgres.sql") as schema_file:
            schema = schema_file.read().decode("utf8")
        for statement in schema.split(";"):
            if statement.strip():
                get_db().execute(statement)
    else:
        with current_app.open_resource("database/schema.sql") as schema_file:
            get_db().executescript(schema_file.read().decode("utf8"))
    get_db().commit()


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
        if "DATABASE" in test_config and "DATABASE_URL" not in test_config:
            app.config["DATABASE_URL"] = None
    if os.environ.get("VERCEL"):
        if not app.config.get("DATABASE_URL"):
            raise RuntimeError("Set DATABASE_URL to a persistent PostgreSQL database on Vercel.")
        if app.config["SECRET_KEY"] == "dev-only-change-me":
            raise RuntimeError("Set EXAMSPHERE_SECRET_KEY to a strong random value on Vercel.")
    if not app.config.get("DATABASE_URL"):
        os.makedirs(app.instance_path, exist_ok=True)
    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db()

    @app.cli.command("create-admin")
    @click.option("--username", prompt=True)
    @click.option("--email", prompt=True)
    @click.password_option()
    def create_admin(username, email, password):
        """Create an administrator account."""
        try:
            get_db().execute(
                "INSERT INTO users (username, email, password_hash, role) "
                "VALUES (?, ?, ?, 'admin')",
                (username.strip(), email.strip().lower(), generate_password_hash(password)),
            )
            get_db().commit()
        except (sqlite3.IntegrityError, psycopg.IntegrityError) as error:
            raise click.ClickException("That username or email is already registered.") from error
        click.echo("Administrator account created.")

    def login_required(view):
        @wraps(view)
        def wrapped_view(**kwargs):
            if g.user is None:
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("login"))
            return view(**kwargs)

        return wrapped_view

    def role_required(role):
        def decorator(view):
            @wraps(view)
            @login_required
            def wrapped_view(**kwargs):
                if g.user["role"] != role:
                    abort(403)
                return view(**kwargs)

            return wrapped_view

        return decorator

    @app.before_request
    def load_logged_in_user():
        user_id = session.get("user_id")
        g.user = get_db().execute(
            "SELECT id, username, email, role FROM users WHERE id = ?", (user_id,)
        ).fetchone() if user_id else None

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/register", methods=("GET", "POST"))
    def register():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            error = None
            if len(username) < 3 or len(username) > 40:
                error = "Username must be between 3 and 40 characters."
            elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                error = "Enter a valid email address."
            elif len(password) < 8:
                error = "Password must be at least 8 characters."

            if error is None:
                try:
                    get_db().execute(
                        "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                        (username, email, generate_password_hash(password)),
                    )
                    get_db().commit()
                except (sqlite3.IntegrityError, psycopg.IntegrityError):
                    error = "That username or email is already in use."
                else:
                    flash("Your account is ready. Please sign in.", "success")
                    return redirect(url_for("login"))
            flash(error, "danger")
        return render_template("register.html")

    @app.route("/login", methods=("GET", "POST"))
    def login():
        if request.method == "POST":
            identity = request.form.get("identity", "").strip()
            user = get_db().execute(
                "SELECT * FROM users WHERE username = ? OR email = ?",
                (identity, identity.lower()),
            ).fetchone()
            if user is None or not check_password_hash(user["password_hash"], request.form.get("password", "")):
                flash("The email/username or password is incorrect.", "danger")
            else:
                session.clear()
                session["user_id"] = user["id"]
                endpoint = "create_exam" if user["role"] == "admin" else "student_dashboard"
                return redirect(url_for(endpoint))
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        session.clear()
        flash("You have been signed out.", "info")
        return redirect(url_for("index"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        endpoint = "admin_dashboard" if g.user["role"] == "admin" else "student_dashboard"
        return redirect(url_for(endpoint))

    @app.route("/student")
    @role_required("student")
    def student_dashboard():
        exams = get_db().execute(
            """
            SELECT e.*, COUNT(DISTINCT q.id) AS question_count,
                   a.id AS attempt_id, a.score, a.total_points, a.completed_at
            FROM exams e
            LEFT JOIN questions q ON q.exam_id = e.id
            LEFT JOIN attempts a ON a.exam_id = e.id AND a.user_id = ?
            WHERE e.is_published = 1
            GROUP BY e.id
            ORDER BY e.created_at DESC
            """,
            (g.user["id"],),
        ).fetchall()
        return render_template("student/dashboard.html", exams=exams)

    @app.route("/admin")
    @role_required("admin")
    def admin_dashboard():
        exams = get_db().execute(
            """
            SELECT e.*, COUNT(DISTINCT q.id) AS question_count,
                   COUNT(DISTINCT a.id) AS attempt_count
            FROM exams e
            LEFT JOIN questions q ON q.exam_id = e.id
            LEFT JOIN attempts a ON a.exam_id = e.id AND a.completed_at IS NOT NULL
            GROUP BY e.id
            ORDER BY e.created_at DESC
            """
        ).fetchall()
        return render_template("admin/dashboard.html", exams=exams)

    @app.route("/admin/exams/new", methods=("GET", "POST"))
    @role_required("admin")
    def create_exam():
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            description = request.form.get("description", "").strip()
            try:
                duration = int(request.form.get("duration_minutes", "0"))
            except ValueError:
                duration = 0
            error = None
            if not title:
                error = "Exam title is required."
            elif not 1 <= duration <= 600:
                error = "Duration must be between 1 and 600 minutes."
            if error:
                flash(error, "danger")
            else:
                cursor = get_db().execute(
                    "INSERT INTO exams (title, description, duration_minutes, created_by) "
                    "VALUES (?, ?, ?, ?) RETURNING id",
                    (title, description, duration, g.user["id"]),
                )
                exam_id = cursor.fetchone()["id"]
                get_db().commit()
                flash("Exam created. Add questions before publishing it.", "success")
                return redirect(url_for("manage_exam", exam_id=exam_id))
        return render_template("admin/exam_form.html")

    @app.route("/admin/exams/<int:exam_id>")
    @role_required("admin")
    def manage_exam(exam_id):
        exam = get_db().execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if exam is None:
            abort(404)
        questions = get_db().execute(
            """
            SELECT q.id, q.prompt, q.points, q.position, COUNT(o.id) AS option_count
            FROM questions q LEFT JOIN options o ON o.question_id = q.id
            WHERE q.exam_id = ? GROUP BY q.id ORDER BY q.position, q.id
            """,
            (exam_id,),
        ).fetchall()
        return render_template("admin/manage_exam.html", exam=exam, questions=questions)

    @app.route("/admin/exams/<int:exam_id>/questions/new", methods=("GET", "POST"))
    @role_required("admin")
    def create_question(exam_id):
        exam = get_db().execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if exam is None:
            abort(404)
        if request.method == "POST":
            prompt = request.form.get("prompt", "").strip()
            options = [line.strip() for line in request.form.get("options", "").splitlines() if line.strip()]
            correct_value = request.form.get("correct_option", "")
            try:
                points = int(request.form.get("points", "1"))
                correct_index = int(correct_value) - 1
            except ValueError:
                points, correct_index = 0, -1
            if not prompt or len(options) < 2:
                flash("Add a question and at least two non-empty options.", "danger")
            elif not 1 <= points <= 100:
                flash("Points must be between 1 and 100.", "danger")
            elif not 0 <= correct_index < len(options):
                flash("Choose a valid correct option number.", "danger")
            else:
                db = get_db()
                position = db.execute(
                    "SELECT COALESCE(MAX(position), 0) + 1 AS next_position "
                    "FROM questions WHERE exam_id = ?",
                    (exam_id,),
                ).fetchone()["next_position"]
                question_cursor = db.execute(
                    "INSERT INTO questions (exam_id, prompt, points, position) "
                    "VALUES (?, ?, ?, ?) RETURNING id",
                    (exam_id, prompt, points, position),
                )
                question_id = question_cursor.fetchone()["id"]
                db.executemany(
                    "INSERT INTO options (question_id, text, is_correct) VALUES (?, ?, ?)",
                    [
                        (question_id, option, index == correct_index)
                        for index, option in enumerate(options)
                    ],
                )
                db.commit()
                flash("Question added.", "success")
                return redirect(url_for("manage_exam", exam_id=exam_id))
        return render_template("admin/question_form.html", exam=exam)

    @app.post("/admin/exams/<int:exam_id>/publish")
    @role_required("admin")
    def toggle_exam_publish(exam_id):
        db = get_db()
        exam = db.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if exam is None:
            abort(404)
        question_count = db.execute(
            "SELECT COUNT(*) AS question_count FROM questions WHERE exam_id = ?", (exam_id,)
        ).fetchone()["question_count"]
        if not exam["is_published"] and question_count == 0:
            flash("Add at least one question before publishing.", "danger")
        else:
            db.execute(
                "UPDATE exams SET is_published = ? WHERE id = ?",
                (not bool(exam["is_published"]), exam_id),
            )
            db.commit()
            flash("Exam visibility updated.", "success")
        return redirect(url_for("manage_exam", exam_id=exam_id))

    @app.post("/admin/exams/<int:exam_id>/delete")
    @role_required("admin")
    def delete_exam(exam_id):
        db = get_db()
        exam = db.execute("SELECT id FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if exam is None:
            abort(404)
        db.execute("DELETE FROM exams WHERE id = ?", (exam_id,))
        db.commit()
        flash("Exam deleted.", "info")
        return redirect(url_for("admin_dashboard"))

    @app.route("/exam/<int:exam_id>", methods=("GET", "POST"))
    @role_required("student")
    def take_exam(exam_id):
        db = get_db()
        exam = db.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if exam is None:
            abort(404)
        attempt = db.execute(
            "SELECT * FROM attempts WHERE exam_id = ? AND user_id = ?",
            (exam_id, g.user["id"]),
        ).fetchone()
        if not exam["is_published"] and attempt is None:
            abort(404)
        if attempt and attempt["completed_at"]:
            return redirect(url_for("view_result", attempt_id=attempt["id"]))
        if attempt is None:
            cursor = db.execute(
                "INSERT INTO attempts (user_id, exam_id) VALUES (?, ?) RETURNING id",
                (g.user["id"], exam_id),
            )
            attempt_id = cursor.fetchone()["id"]
            db.commit()
            attempt = db.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,)).fetchone()

        questions = db.execute(
            """
            SELECT q.id AS question_id, q.prompt, q.points, o.id AS option_id, o.text
            FROM questions q JOIN options o ON o.question_id = q.id
            WHERE q.exam_id = ? ORDER BY q.position, q.id, o.id
            """,
            (exam_id,),
        ).fetchall()
        grouped_questions = []
        for row in questions:
            if not grouped_questions or grouped_questions[-1]["id"] != row["question_id"]:
                grouped_questions.append({
                    "id": row["question_id"],
                    "prompt": row["prompt"],
                    "points": row["points"],
                    "options": [],
                })
            grouped_questions[-1]["options"].append({"id": row["option_id"], "text": row["text"]})

        if request.method == "POST":
            if attempt["completed_at"]:
                return redirect(url_for("view_result", attempt_id=attempt["id"]))
            answers = []
            score = 0
            total_points = sum(question["points"] for question in grouped_questions)
            for question in grouped_questions:
                selected = request.form.get(f"question_{question['id']}")
                valid_option = next(
                    (option for option in question["options"] if str(option["id"]) == selected),
                    None,
                )
                if valid_option:
                    answers.append((attempt["id"], question["id"], valid_option["id"]))
                    correct = db.execute(
                        "SELECT is_correct FROM options WHERE id = ? AND question_id = ?",
                        (valid_option["id"], question["id"]),
                    ).fetchone()
                    if correct and correct["is_correct"]:
                        score += question["points"]
            db.executemany(
                "INSERT INTO answers (attempt_id, question_id, option_id) VALUES (?, ?, ?)",
                answers,
            )
            db.execute(
                """
                UPDATE attempts SET completed_at = CURRENT_TIMESTAMP, score = ?, total_points = ?
                WHERE id = ? AND completed_at IS NULL
                """,
                (score, total_points, attempt["id"]),
            )
            db.commit()
            return redirect(url_for("view_result", attempt_id=attempt["id"]))

        return render_template(
            "exam/take_exam.html",
            exam=exam,
            questions=grouped_questions,
            attempt=attempt,
        )

    @app.route("/results/<int:attempt_id>")
    @login_required
    def view_result(attempt_id):
        result = get_db().execute(
            """
            SELECT a.*, e.title AS exam_title, u.username
            FROM attempts a JOIN exams e ON e.id = a.exam_id
            JOIN users u ON u.id = a.user_id WHERE a.id = ?
            """,
            (attempt_id,),
        ).fetchone()
        if result is None:
            abort(404)
        if g.user["role"] != "admin" and result["user_id"] != g.user["id"]:
            abort(403)
        if result["completed_at"] is None:
            return redirect(url_for("take_exam", exam_id=result["exam_id"]))
        return render_template("exam/result.html", result=result)

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("error.html", code=403, message="You do not have permission to view this page."), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, message="The page you requested could not be found."), 404

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
