# Linguabot Backend

Django REST Framework modular monolith for a language-learning application. The repository includes an API and a small browser-based demo screen for recording a feature walkthrough.

## Run the demo locally

The demo uses a separate SQLite database (`demo.sqlite3`) and does not connect to or alter the project's existing PostgreSQL database.

In PowerShell, from the repository directory:

```powershell
.\run_demo.ps1
```

The script applies Django migrations, creates the legacy tables needed by the current API in the demo database, loads original sample questions and learning exercises, and starts the server at `http://127.0.0.1:8000/`.

Demo account:

- Email: `demo@linguabot.local`
- Password: `LinguabotDemo2026!`

The setup command is restricted to `config.demo_settings` and a SQLite connection. To initialize without starting the server:

```powershell
.\.venv\Scripts\python.exe manage.py setup_demo --settings=config.demo_settings
```

To run the checks:

```powershell
.\.venv\Scripts\python.exe manage.py check --settings=config.demo_settings
.\.venv\Scripts\python.exe manage.py test modules.users.tests modules.placement_test.tests --settings=config.test_settings
```

## What can be demonstrated

1. Sign in with the demo account or register another account.
2. Select Russian, English, or Italian.
3. Browse the sample A1 scenario and submit an exercise; its result is recorded.
4. Load and submit the 18-question English placement test; the API records answers and updates the profile level.
5. Send a message to the local tutor and view the persisted conversation and any correction.
6. Refresh the progress card to see activity totals.

The built-in tutor is deterministic demonstration logic, not a trained language model. To connect an already-running local Ollama server, set `LOCAL_AI_PROVIDER=ollama`, `LOCAL_AI_BASE_URL` and `LOCAL_AI_MODEL` in the process environment. The adapter sends requests to Ollama's local `/api/chat` endpoint and returns an explicit service error if Ollama is unavailable; it does not silently substitute the demo response. Ollama integration has not been validated against a running model in this workspace.

## Existing PostgreSQL database

The normal project settings connect to PostgreSQL using `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST` and `POSTGRES_PORT`. Django migrations create the new language preference, learning content, chat history, and progress tables. Legacy user and placement-test models are unmanaged and map to the supplied schema.

Before using the existing database:

1. Configure PostgreSQL environment variables in the process that starts Django. `.env.example` is a reference file; Django does not load it automatically.
2. Confirm that the PostgreSQL enum `cefr_level` exists and has values `A1` through `C2`; its declaration is absent from the provided SQL schema.
3. Review the existing `Users` records. The API stores Django password hashes for new accounts; it does not convert plaintext or incompatible legacy passwords.
4. Check for duplicate email addresses and consider adding a unique constraint after reviewing existing data. The supplied `Users.email` column is not declared unique.
5. Run `python manage.py migrate`, then `python manage.py seed_placement_test`. The connection to the target PostgreSQL server and the schema have not been verified from this development environment.

Do not use the development secret key or `DJANGO_DEBUG=true` in production.

## API

All current routes are under `/api/v1/`. Protected endpoints require `Authorization: Bearer <access-token>`. The original `/api/` auth and placement-test routes remain available for compatibility.

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/v1/auth/register/` | Register using email and password; return profile and JWT tokens |
| `POST` | `/api/v1/auth/token/` | Obtain access and refresh JWTs |
| `POST` | `/api/v1/auth/token/refresh/` | Refresh the access token |
| `GET`, `PATCH` | `/api/v1/users/me/` | Read or update the current user's email |
| `GET` | `/api/v1/users/me/placement-test-attempts/` | Read placement-test history |
| `GET`, `PUT` | `/api/v1/users/me/language/` | Read or save the selected learning language |
| `GET` | `/api/v1/languages/` | List Russian, English and Italian |
| `GET` | `/api/v1/placement-test/questions/` | Read placement questions and choices, not correct answers |
| `POST` | `/api/v1/placement-test/submit/` | Submit every answer, save the attempt and update the user's level |
| `GET` | `/api/v1/scenarios/?language=en` | Browse practice scenarios and their exercises |
| `GET` | `/api/v1/exercises/?scenario=1` | List exercises, optionally filtered by scenario |
| `POST` | `/api/v1/exercises/<id>/submit/` | Check and record one exercise answer |
| `POST` | `/api/v1/chat/sessions/` | Start a chat, optionally with a language and scenario |
| `GET` | `/api/v1/chat/sessions/` | List the current user's chat sessions |
| `GET`, `POST` | `/api/v1/chat/sessions/<id>/messages/` | Read chat history or send a message |
| `GET` | `/api/v1/progress/` | Read activity and score totals |
| `GET` | `/api/v1/health/` | Check application/database readiness |

Placement-test request example:

```json
{
  "answers": [
    {"item_id": 1, "answer": "She is a student.", "response_time_ms": 1800}
  ]
}
```

The complete placement submission must include one answer per question currently in the database. The sample test contains 18 English questions, three per CEFR level. The score is a basic placement heuristic, not an official CEFR certification.

Chat-session request:

```json
{"language": "en", "scenario_id": 1}
```

Chat-message request:

```json
{"content": "I has a book."}
```

The response contains the assistant message and a `corrections` array. The demo provider returns a fixed, local response and one illustrative English correction; the Ollama provider uses the configured local model.

## Project structure

```text
config/                     Django settings, root URLs, WSGI/ASGI
modules/users/              registration, JWT, profile and test history
modules/languages/          language catalogue and user preference
modules/placement_test/      CEFR test, scoring and sample-question setup
modules/learning/            scenarios, exercises and attempts
modules/assistant/           chat history and local model adapter
modules/progress/             learning activity totals
templates/demo/index.html    browser demo screen
run_demo.ps1                  Windows PowerShell demo launcher
```
