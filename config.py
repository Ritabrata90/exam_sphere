import os


class Config:
    SECRET_KEY = os.environ.get("EXAMSPHERE_SECRET_KEY", "dev-only-change-me")
    DATABASE_URL = os.environ.get("DATABASE_URL")
    DATABASE = os.environ.get(
        "EXAMSPHERE_DATABASE",
        os.path.join(os.path.dirname(__file__), "instance", "examsphere.sqlite"),
    )
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
