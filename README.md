# Linguabot API

Django REST Framework API organized as a modular monolith: user/authentication and placement testing are separate Django apps in one deployable project.

## Database

The API maps the existing PostgreSQL tables `Users`, `level_test_items`, `level_test_attempts`, `level_test_answers`, and `data_sources`. Those models are unmanaged by Django, so Django migrations will not recreate or alter the existing tables.

The supplied schema uses a PostgreSQL enum named `cefr_level`, but the schema file does not define that enum. Before starting the API, confirm the database has `cefr_level` with values `A1`, `A2`, `B1`, `B2`, `C1`, and `C2`.

The `Users` table does not declare `email` unique. Registration and profile updates check for an existing email, but deployments should clean up any duplicate emails and add a unique constraint/index in PostgreSQL to make that guarantee atomic under concurrent requests. Review the existing data before applying a schema change.

Passwords created by this API are stored as Django password hashes. Existing accounts whose `password` values are not Django-compatible hashes need a deliberate password migration/reset before they can log in; the API does not accept or store plaintext passwords.

## Setup

1. Create and activate a virtual environment.
2. Install dependencies: `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and set Django/PostgreSQL environment variables. The application reads environment variables directly; load `.env` in your process manager or shell.
4. Ensure the existing PostgreSQL schema is installed and configure the connection.
5. Apply Django's built-in migrations (needed by Django auth/contenttypes): `python manage.py migrate`.
6. Add the built-in original test questions: `python manage.py seed_placement_test`.
7. Start the server: `python manage.py runserver`.

Never use the development secret key or `DJANGO_DEBUG=true` in production.

## API

All API routes are under `/api/`. Protected endpoints require `Authorization: Bearer <access-token>`.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/register/` | Create an account and return profile plus access/refresh JWTs |
| POST | `/api/auth/token/` | Obtain JWTs with `email` and `password` |
| POST | `/api/auth/token/refresh/` | Refresh an access token |
| GET, PATCH | `/api/users/me/` | Read or update the authenticated user's email |
| GET | `/api/users/me/placement-test-attempts/` | Read the authenticated user's test history |
| GET | `/api/placement-test/questions/` | Read test questions and choices (no correct answers) |
| POST | `/api/placement-test/submit/` | Submit all question answers, save the attempt and update `Users.current_lvl` |

Test submission body:

```json
{
  "answers": [
    {"item_id": 1, "answer": "She is a student.", "response_time_ms": 1800}
  ]
}
```

Submit each question exactly once. `response_time_ms` is optional and defaults to `0`. The included 18-question test has three questions per CEFR level. A level is passed at two-thirds correct; the result is the highest sequential level passed, with A1 as the minimum result. This is a basic placement heuristic, not a standardized CEFR certification.

The existing attempt schema requires both `started_at` and `finished_at`, so a completed attempt is stored at submission time with both timestamps set to the server time. Starting and resuming in-progress attempts would require changing that schema.

## Tests and checks

Run the focused pure-logic tests without connecting to PostgreSQL:

```powershell
python manage.py test modules.users.tests modules.placement_test.tests --settings=config.test_settings
```

Run `python manage.py check` and `python manage.py migrate --plan` with the PostgreSQL settings to validate deployment configuration.
