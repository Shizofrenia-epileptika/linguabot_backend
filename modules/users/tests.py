from django.contrib.auth.hashers import check_password
from django.db import connection
from django.test import SimpleTestCase
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User
from .serializers import EmailTokenObtainPairSerializer


class UserApiTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE "Users" (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL,
                    password TEXT NOT NULL,
                    current_lvl TEXT NULL,
                    created_at DATETIME NOT NULL
                )
                """
            )

    @classmethod
    def tearDownClass(cls):
        with connection.cursor() as cursor:
            cursor.execute('DROP TABLE "Users"')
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


class TokenConfigurationTests(SimpleTestCase):
    def test_token_contains_email_claim(self):
        user = User(id=10, email="learner@example.com", password="unused")

        token = EmailTokenObtainPairSerializer.get_token(user)

        self.assertEqual(token["email"], "learner@example.com")
        self.assertEqual(token["user_id"], "10")
        self.assertIsInstance(token, RefreshToken)
