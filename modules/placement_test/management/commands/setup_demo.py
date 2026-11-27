from django.conf import settings
from django.core.management import BaseCommand, call_command
from django.contrib.auth.hashers import make_password
from django.db import connection
from django.utils import timezone

from modules.users.models import User


class Command(BaseCommand):
    help = "Prepare the local SQLite demo database and seed video-ready sample data."

    def handle(self, *args, **options):
        if not settings.DEMO_MODE or connection.vendor != "sqlite":
            raise RuntimeError(
                "setup_demo is restricted to config.demo_settings and its SQLite database."
            )

        call_command("migrate", interactive=False, verbosity=options["verbosity"])
        self._create_legacy_tables()
        call_command("seed_placement_test", verbosity=options["verbosity"])
        call_command("seed_learning", verbosity=options["verbosity"])
        self._create_demo_user()

        self.stdout.write(
            self.style.SUCCESS(
                "Demo is ready. Sign in with demo@linguabot.local / LinguabotDemo2026!"
            )
        )

    @staticmethod
    def _create_legacy_tables():
        statements = (
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                current_lvl TEXT NULL,
                created_at DATETIME NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS data_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS level_test_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                level TEXT NOT NULL,
                skill TEXT NOT NULL,
                question_type TEXT NOT NULL,
                context TEXT NULL,
                prompt TEXT NOT NULL,
                options TEXT NOT NULL,
                correct_answer TEXT NOT NULL,
                source_id INTEGER NULL,
                origin TEXT NOT NULL,
                human_reviewed INTEGER NOT NULL DEFAULT 0
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS level_test_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                started_at DATETIME NOT NULL,
                finished_at DATETIME NULL,
                result_level TEXT NULL,
                score INTEGER NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS level_test_answers (
                attempt_id INTEGER NOT NULL,
                item_id INTEGER NOT NULL,
                answer TEXT NULL,
                is_correct INTEGER NOT NULL,
                response_time_ms INTEGER NULL,
                PRIMARY KEY (attempt_id, item_id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS user_errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                origin TEXT NOT NULL,
                topic_id INTEGER NULL,
                rule_id TEXT NOT NULL,
                original TEXT NOT NULL,
                corrected TEXT NULL,
                created_at DATETIME NOT NULL
            )
            """,
        )
        with connection.cursor() as cursor:
            for statement in statements:
                cursor.execute(statement)

    @staticmethod
    def _create_demo_user():
        user, created = User.objects.get_or_create(
            email="demo@linguabot.local",
            defaults={
                "password": make_password("LinguabotDemo2026!"),
                "current_lvl": "A1",
                "created_at": timezone.now(),
            },
        )
        if not created:
            user.password = make_password("LinguabotDemo2026!")
            user.save(update_fields=("password",))
