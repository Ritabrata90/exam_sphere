import os
import tempfile
import unittest
from unittest.mock import patch

from werkzeug.security import generate_password_hash

from app import create_app, get_db


class ExamSphereTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = os.path.join(self.temp_dir.name, "test.sqlite")
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "DATABASE": self.database,
        })
        self.client = self.app.test_client()
        with self.app.app_context():
            get_db().execute(
                "INSERT INTO users (username, email, password_hash, role) "
                "VALUES (?, ?, ?, 'admin')",
                ("admin", "admin@example.com", generate_password_hash("admin-pass-123")),
            )
            get_db().commit()

    def tearDown(self):
        self.temp_dir.cleanup()

    def login(self, identity, password):
        return self.client.post("/login", data={
            "identity": identity,
            "password": password,
        }, follow_redirects=True)

    def test_admin_login_opens_exam_creation(self):
        response = self.client.post("/login", data={
            "identity": "admin",
            "password": "admin-pass-123",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/admin/exams/new")
        form = self.client.get(response.headers["Location"])
        self.assertEqual(form.status_code, 200)
        self.assertIn(b"Create an exam", form.data)

    def test_student_can_register_take_exam_and_view_score(self):
        response = self.client.post("/register", data={
            "username": "student1",
            "email": "student@example.com",
            "password": "student-pass-123",
        })
        self.assertEqual(response.status_code, 302)
        self.login("student@example.com", "student-pass-123")

        with self.app.app_context():
            db = get_db()
            admin_id = db.execute(
                "SELECT id FROM users WHERE username = 'admin'"
            ).fetchone()["id"]
            exam_id = db.execute(
                "INSERT INTO exams (title, description, duration_minutes, is_published, created_by) "
                "VALUES (?, ?, ?, 1, ?)",
                ("Science basics", "A short test", 15, admin_id),
            ).lastrowid
            question_id = db.execute(
                "INSERT INTO questions (exam_id, prompt, points, position) VALUES (?, ?, ?, ?)",
                (exam_id, "What is H2O?", 2, 1),
            ).lastrowid
            correct_id = db.execute(
                "INSERT INTO options (question_id, text, is_correct) VALUES (?, ?, 1)",
                (question_id, "Water"),
            ).lastrowid
            db.execute(
                "INSERT INTO options (question_id, text, is_correct) VALUES (?, ?, 0)",
                (question_id, "Oxygen"),
            )
            db.commit()

        dashboard = self.client.get("/student")
        self.assertEqual(dashboard.status_code, 200)
        started = self.client.get(f"/exam/{exam_id}")
        self.assertEqual(started.status_code, 200)
        submitted = self.client.post(
            f"/exam/{exam_id}",
            data={f"question_{question_id}": str(correct_id)},
        )
        self.assertEqual(submitted.status_code, 302)
        result = self.client.get(submitted.headers["Location"])
        self.assertEqual(result.status_code, 200)
        self.assertIn(b"2", result.data)

        repeated = self.client.get(f"/exam/{exam_id}")
        self.assertEqual(repeated.status_code, 302)
        self.assertEqual(repeated.headers["Location"], submitted.headers["Location"])

    def test_admin_can_create_and_publish_exam(self):
        self.login("admin", "admin-pass-123")
        created = self.client.post("/admin/exams/new", data={
            "title": "Geography",
            "description": "World capitals",
            "duration_minutes": "20",
        })
        self.assertEqual(created.status_code, 302)
        manage_url = created.headers["Location"]
        exam_id = int(manage_url.rsplit("/", 1)[1])

        question = self.client.post(
            f"/admin/exams/{exam_id}/questions/new",
            data={
                "prompt": "Capital of France?",
                "options": "Paris\nRome",
                "correct_option": "1",
                "points": "1",
            },
        )
        self.assertEqual(question.status_code, 302)
        published = self.client.post(f"/admin/exams/{exam_id}/publish", follow_redirects=True)
        self.assertEqual(published.status_code, 200)
        with self.app.app_context():
            exam = get_db().execute(
                "SELECT is_published FROM exams WHERE id = ?", (exam_id,)
            ).fetchone()
            self.assertEqual(exam["is_published"], 1)

    def test_students_cannot_access_admin_pages(self):
        self.client.post("/register", data={
            "username": "student1",
            "email": "student@example.com",
            "password": "student-pass-123",
        })
        self.login("student1", "student-pass-123")
        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 403)

    def test_vercel_requires_persistent_database_configuration(self):
        with patch.dict(os.environ, {
            "VERCEL": "1",
            "EXAMSPHERE_SECRET_KEY": "test-secret",
        }):
            with self.assertRaisesRegex(RuntimeError, "DATABASE_URL"):
                create_app({
                    "SECRET_KEY": "test-secret",
                    "DATABASE": self.database,
                })


if __name__ == "__main__":
    unittest.main()
