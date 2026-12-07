# ExamSphere project report

## Overview

ExamSphere is an online exam system designed to make basic multiple-choice assessments easy to publish and complete. It provides separate workflows for administrators and students, with automatic scoring and immediate results.

## Objectives

- Provide authenticated student and administrator workflows.
- Allow administrators to create exams and questions and control publication.
- Let students complete each published exam once.
- Calculate a weighted score from question point values.
- Keep the application easy to run locally with SQLite.

## Technology

- Python and Flask for application routing and server-rendered pages.
- SQLite for persistent storage and relational constraints.
- Jinja templates, CSS, and JavaScript for the interface and countdown timer.
- Werkzeug password hashing for account credentials.

## Main workflows

1. An administrator is created through the Flask CLI, creates an exam, adds questions, then publishes it.
2. A student registers or signs in and selects a published exam.
3. The submitted choices are validated against the questions, graded, and saved as an attempt.
4. The student sees the score and can revisit the result from the dashboard.

## Scope and limitations

The current version supports multiple-choice questions and a single attempt per exam. The countdown is presented in the browser; it is not intended as a proctoring or high-stakes exam control. There is no email verification, password reset, or detailed answer review.

## Future improvements

- Add server-enforced timing and configurable retake policies.
- Add additional question types and instructor analytics.
- Add CSRF protection, rate limiting, and operational deployment hardening for public production use.
