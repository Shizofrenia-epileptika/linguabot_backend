# Linguabot Backend

Django REST Framework modular monolith for a language-learning application. The repository includes an API and a small browser-based demo screen for recording a feature walkthrough.

## Run using the restored PostgreSQL database

The restored backup is in the local PostgreSQL database `linguabot_local` on port `5433`. The actual schema includes the lower-case `users` table with a `password_hash` column, 40 placement-test questions, 12 scenarios and 120 exercises. The `.env` file is loaded automatically and is excluded from Git; do not share or commit it.

From PowerShell in the repository directory, run:

```powershell
.\run_local.ps1
```

The script checks settings, applies additive Django migrations (including Django auth/content-type support, language preferences and progress), and starts the server at `http://127.0.0.1:8000/`. The migrations router leaves the restored `scenarios`, `exercises`, `exercise_attempts`, `chat_sessions`, and `chat_messages` tables in place; APIs read and write those existing tables rather than creating replacements.

The restored database currently has no user rows. Register an account from the login screen or API before trying to sign in; registration stores Django password hashes in the existing `users.password_hash` column.

```powershell
.\.venv\Scripts\python.exe manage.py test modules.users.tests modules.placement_test.tests --settings=config.test_settings
```

The existing database name is `linguabot_local`, not `postgres_local`. Local connection values are in the ignored `.env`; update that file only if your PostgreSQL connection changes. The example template `.env.example` contains placeholders.

The browser UI is available at `/`; the API health endpoint is `/api/v1/health/`.

## Run the isolated SQLite demo

The SQLite demo remains available as a separate fallback. It uses `demo_local.sqlite3` and does not connect to or modify PostgreSQL:

```powershell
.\run_demo.ps1
```

Demo account: `demo@linguabot.local` / `LinguabotDemo2026!`. Demo seed commands are restricted to the isolated SQLite settings and cannot seed or add sample questions to the restored PostgreSQL database.

## What can be demonstrated

1. Sign in with the local demo account or register another account.
2. Use the English scenarios and exercises included in the restored backup.
3. Browse the sample A1 scenario and submit an exercise; its result is recorded.
4. Load and submit the 40-question English placement test from the backup; the API records answers and updates the profile level.
5. Send a message to the local tutor and view the persisted conversation and any correction.
6. Refresh the progress card to see activity totals.

The built-in tutor is deterministic demonstration logic, not a trained language model. To connect an already-running local Ollama server, set `LOCAL_AI_PROVIDER=ollama`, `LOCAL_AI_BASE_URL` and `LOCAL_AI_MODEL` in the process environment. For example, the Qwen3-4B-Instruct-2507 Q4_K_M model is `qwen3:4b-instruct-2507-q4_K_M`. The adapter sends one request to Ollama's local `/api/chat` endpoint and requires the `corrected`, `corrections`, and `reply` response contract. It requests a 16,384-token context so the rule catalog and examples fit; Ollama's 4,096-token default is too small for this prompt. The live Qwen3 chat was validated through the DRF endpoint using isolated SQLite test settings. This did not exercise the restored PostgreSQL database; configure the local, untracked `.env` before running against PostgreSQL.

The current 95-rule catalog is packaged at `modules/assistant/grammar_rules.json`. Rules were confirmed human-reviewed and marked accordingly in the packaged catalog. The backend decides which catalog-backed grammar corrections to explain: A1–A2 get at most one Russian explanation per turn; B1–B2 get at most two English explanations. Vocabulary, spelling, `dependent_preposition`, `other`, and rules unavailable at the learner's level are not explained. A rule already explained in the same conversation does not use another explanation slot.

The restored scenario schema stores target grammar as free text (`target_grammar_ru`), not as rule IDs. Scenario-specific priority is applied only when structured `target_rules` are available; with the current backup, the selection falls back to the configured high-priority errors and then sentence order. `topics.json` contains 12 topic-level grammar IDs (`g_*`); these are not part of the backend's 95-rule catalog and must be mapped before they can populate scenario `target_rules`.

## Restored PostgreSQL schema

The project loads `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST` and `POSTGRES_PORT` from `.env`. Legacy user and placement-test models map to the restored schema. The models for existing learning content, exercise attempts, and chat history are unmanaged and map directly to the existing PostgreSQL tables. New Django-owned tables store progress events. English is currently the only supported study language; the existing language preference table remains unused for compatibility.

Verified facts from the restored database:

- PostgreSQL 18 is responding on `127.0.0.1:5432`.
- The existing database is `linguabot_local`; a database named `postgres_local` was not present when inspected.
- The `cefr_level` enum exists with values A1, A2, B1, B2, C1 and C2.
- `users` enforces a unique email address; the local walkthrough account is present.
- The backup contains 40 level-test items across A1–B2, 12 English-learning scenarios and 120 exercises.
- The schema does not record a language code for each scenario or exercise. The existing learning content is therefore exposed as English learning; the Russian/Italian sample courses are available only in the isolated demo mode.

Do not run `seed_placement_test` or `seed_learning` against PostgreSQL. The restored backup already has learning content; those commands are deliberately restricted to the SQLite demo.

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
| `GET`, `PUT` | `/api/v1/users/me/language/` | Return fixed `en`; legacy route accepts only `en` |
| `GET` | `/api/v1/languages/` | List currently supported languages (English only) |
| `GET` | `/api/v1/placement-test/questions/` | Read placement questions and choices, not correct answers |
| `POST` | `/api/v1/placement-test/submit/` | Submit every answer, save the attempt and update the user's level |
| `GET` | `/api/v1/scenarios/` | Browse English practice scenarios and exercises |
| `GET` | `/api/v1/exercises/?scenario=1` | List exercises, optionally filtered by scenario |
| `POST` | `/api/v1/exercises/<id>/submit/` | Check and record one exercise answer |
| `POST` | `/api/v1/chat/sessions/` | Start an English chat, optionally with a scenario |
| `GET` | `/api/v1/chat/sessions/` | List the current user's chat sessions |
| `GET`, `POST` | `/api/v1/chat/sessions/<id>/messages/` | Read chat history or send a message |
| `GET` | `/api/v1/chat/sessions/<id>/summary/` | Summarize all recorded corrections by rule for a chat |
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

The complete placement submission must include one answer per question currently in the database. The restored backup contains 40 English questions across levels A1–B2. The score is a basic placement heuristic, not an official CEFR certification.

Chat-session request:

```json
{"scenario_id": 1}
```

Chat-message request:

```json
{"content": "I has a book."}
```

The assistant response includes the complete corrected learner message, every detected correction (`original`, `correct`, `rule_id`), the backend's `explained` decision and trusted explanation text when eligible, plus a separate conversational `content` reply. All errors are recorded in the existing PostgreSQL `user_errors` table; the new metadata table stores the chat session, turn number, and whether an explanation was shown. The summary endpoint groups those errors by rule. The demo provider is deterministic and is only suitable for a walkthrough; the Ollama provider uses the configured local model.

## Project structure

```text
config/                     Django settings, root URLs, WSGI/ASGI
modules/users/              registration, JWT, profile and test history
modules/languages/          English-only catalogue and compatibility endpoint
modules/placement_test/      CEFR test, scoring and sample-question setup
modules/learning/            scenarios, exercises and attempts
modules/assistant/           chat history and local model adapter
modules/progress/             learning activity totals
templates/demo/index.html    browser demo screen
run_demo.ps1                  Windows PowerShell demo launcher
```
