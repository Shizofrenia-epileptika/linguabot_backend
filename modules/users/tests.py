from django.contrib.auth.hashers import check_password
from django.contrib.auth.hashers import check_password, make_password
from django.core.management import call_command
from django.db import connection
from django.test import SimpleTestCase
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from modules.assistant.models import ChatSession, ChatUserErrorMetadata
from modules.assistant.legacy_models import LegacyUserError
from modules.learning.models import Exercise, Scenario
from modules.placement_test.models import LevelTestItem
from modules.progress.models import ProgressEvent
from .models import User
from .serializers import EmailTokenObtainPairSerializer


class UserApiTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    current_lvl TEXT NULL,
                    created_at DATETIME NOT NULL
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE user_errors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    origin TEXT NOT NULL,
                    topic_id INTEGER NULL,
                    rule_id TEXT NOT NULL,
                    original TEXT NOT NULL,
                    corrected TEXT NULL,
                    created_at DATETIME NOT NULL
                )
                """
            )

    @classmethod
    def tearDownClass(cls):
        with connection.cursor() as cursor:
            cursor.execute("DROP TABLE user_errors")
            cursor.execute("DROP TABLE users")
        super().tearDownClass()

    def test_registration_login_and_profile_update(self):
        client = APIClient()
        registration = client.post(
            "/api/auth/register/",
            {"email": "Learner@example.com", "password": "a-strong-password"},
            format="json",
        )

        self.assertEqual(registration.status_code, 201)
        user = User.objects.get(email="learner@example.com")
        self.assertTrue(check_password("a-strong-password", user.password))

        login = client.post(
            "/api/auth/token/",
            {"email": "learner@example.com", "password": "a-strong-password"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)

        client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        profile = client.get("/api/users/me/")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data["email"], "learner@example.com")

        updated = client.patch(
            "/api/users/me/",
            {"email": "new-address@example.com"},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["email"], "new-address@example.com")

    def test_refresh_uses_legacy_user_table(self):
        client = APIClient()
        client.post(
            "/api/v1/auth/register/",
            {"email": "learner@example.com", "password": "a-strong-password"},
            format="json",
        )
        login = client.post(
            "/api/v1/auth/token/",
            {"email": "learner@example.com", "password": "a-strong-password"},
            format="json",
        )

        refreshed = client.post(
            "/api/v1/auth/token/refresh/",
            {"refresh": login.data["refresh"]},
            format="json",
        )

        self.assertEqual(refreshed.status_code, 200)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {refreshed.data['access']}")
        self.assertEqual(client.get("/api/v1/users/me/").status_code, 200)

    def test_registration_rejects_duplicate_email_case_insensitively(self):
        client = APIClient()
        client.post(
            "/api/auth/register/",
            {"email": "learner@example.com", "password": "a-strong-password"},
            format="json",
        )

        duplicate = client.post(
            "/api/auth/register/",
            {"email": "LEARNER@example.com", "password": "another-strong-password"},
            format="json",
        )

        self.assertEqual(duplicate.status_code, 400)

    def test_languages_learning_chat_and_progress(self):
        user = User.objects.create(
            email="learner@example.com",
            password=make_password("a-strong-password"),
            current_lvl="A1",
            created_at=timezone.now(),
        )
        client = APIClient()
        client.force_authenticate(user=user)

        languages = client.get("/api/v1/languages/")
        self.assertEqual(languages.status_code, 200)
        self.assertEqual({item["code"] for item in languages.data}, {"en"})

        selection = client.put(
            "/api/v1/users/me/language/",
            {"language": "en"},
            format="json",
        )
        self.assertEqual(selection.data["language"], "en")
        unsupported_language = client.put(
            "/api/v1/users/me/language/",
            {"language": "it"},
            format="json",
        )
        self.assertEqual(unsupported_language.status_code, 400)

        scenario = Scenario.objects.create(
            language_code="en",
            level="A1",
            title="First conversations",
            description="Practise greetings.",
        )
        exercise = Exercise.objects.create(
            scenario=scenario,
            skill="vocabulary",
            prompt="Choose a greeting.",
            options=["Hello", "Goodbye"],
            correct_answer="Hello",
        )
        scenarios = client.get("/api/v1/scenarios/?language=en")
        self.assertEqual(scenarios.status_code, 200)
        self.assertEqual(len(scenarios.data), 1)
        unsupported_scenarios = client.get("/api/v1/scenarios/?language=it")
        self.assertEqual(unsupported_scenarios.status_code, 400)

        answer = client.post(
            f"/api/v1/exercises/{exercise.pk}/submit/",
            {"answer": "Hello"},
            format="json",
        )
        self.assertTrue(answer.data["is_correct"])

        unsupported_session = client.post(
            "/api/v1/chat/sessions/",
            {"language": "it", "scenario_id": scenario.pk},
            format="json",
        )
        self.assertEqual(unsupported_session.status_code, 400)

        session_response = client.post(
            "/api/v1/chat/sessions/",
            {"scenario_id": scenario.pk},
            format="json",
        )
        self.assertEqual(session_response.status_code, 201)
        self.assertEqual(session_response.data["language"], "en")
        session = ChatSession.objects.get(pk=session_response.data["id"])
        message_response = client.post(
            f"/api/v1/chat/sessions/{session.pk}/messages/",
            {"content": "I has a book."},
            format="json",
        )
        self.assertEqual(message_response.status_code, 201)
        self.assertEqual(
            message_response.data["assistant_message"]["corrections"][0]["corrected"],
            "I have",
        )
        self.assertTrue(
            message_response.data["assistant_message"]["corrections"][0]["explained"]
        )
        self.assertEqual(
            LegacyUserError.objects.filter(user_id=user.pk, origin="chat").count(),
            1,
        )
        self.assertTrue(
            ChatUserErrorMetadata.objects.get(session_id=session.pk).explained_in_chat
        )
        repeated_response = client.post(
            f"/api/v1/chat/sessions/{session.pk}/messages/",
            {"content": "I has a book."},
            format="json",
        )
        self.assertEqual(repeated_response.status_code, 201)
        self.assertFalse(
            repeated_response.data["assistant_message"]["corrections"][0]["explained"]
        )
        history = client.get(f"/api/v1/chat/sessions/{session.pk}/messages/")
        self.assertEqual(len(history.data), 4)
        self.assertEqual(history.data[1]["corrected"], "I have a book.")
        summary = client.get(f"/api/v1/chat/sessions/{session.pk}/summary/")
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.data["total_turns"], 2)
        self.assertEqual(summary.data["error_free_turns"], 0)
        self.assertEqual(summary.data["errors"][0]["count"], 2)

        progress = client.get("/api/v1/progress/")
        self.assertEqual(progress.data["completed_activities"], 3)
        self.assertEqual(progress.data["score"], 1)
        self.assertEqual(ProgressEvent.objects.filter(user_id=user.pk).count(), 3)

    def test_placement_test_saves_result_and_progress_in_demo_database(self):
        call_command("setup_demo", verbosity=0)
        user = User.objects.get(email="demo@linguabot.local")
        client = APIClient()
        client.force_authenticate(user=user)
        questions = client.get("/api/v1/placement-test/questions/")
        correct_answers = {
            item.pk: item.correct_answer for item in LevelTestItem.objects.all()
        }
        answers = [
            {
                "item_id": question["id"],
                "answer": correct_answers[question["id"]],
            }
            for question in questions.data
        ]

        result = client.post(
            "/api/v1/placement-test/submit/",
            {"answers": answers},
            format="json",
        )

        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.data["result_level"], "C2")
        user.refresh_from_db()
        self.assertEqual(user.current_lvl, "C2")
        self.assertEqual(
            ProgressEvent.objects.filter(
                user_id=user.pk,
                event_type="placement_test",
            ).count(),
            1,
        )


class TokenConfigurationTests(SimpleTestCase):
    def test_token_contains_email_claim(self):
        user = User(id=10, email="learner@example.com", password="unused")

        token = EmailTokenObtainPairSerializer.get_token(user)

        self.assertEqual(token["email"], "learner@example.com")
        self.assertEqual(token["user_id"], "10")
        self.assertIsInstance(token, RefreshToken)
