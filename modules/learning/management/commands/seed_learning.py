from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection, transaction

from modules.learning.models import Exercise, Scenario

SCENARIOS = (
    {
        "language_code": "ru",
        "level": "A1",
        "title": "Первые фразы",
        "description": "Практика простых приветствий и вежливых выражений.",
        "exercises": (
            ("vocabulary", "Choose the Russian translation of “Hello”.", ["Привет", "Пока", "Спасибо"], "Привет"),
            ("vocabulary", "Choose the Russian translation of “Thank you”.", ["Пожалуйста", "Спасибо", "Извините"], "Спасибо"),
            ("phrases", "Choose the Russian translation of “Goodbye”.", ["Здравствуйте", "Доброе утро", "До свидания"], "До свидания"),
        ),
    },
    {
        "language_code": "en",
        "level": "A1",
        "title": "First conversations",
        "description": "Practise greetings and useful introductory phrases.",
        "exercises": (
            ("vocabulary", "Choose the English translation of “Здравствуйте”.", ["Goodbye", "Hello", "Please"], "Hello"),
            ("vocabulary", "Choose the English translation of “Спасибо”.", ["Thank you", "Good morning", "Excuse me"], "Thank you"),
            ("phrases", "Complete: My name ___ Anna.", ["are", "is", "am"], "is"),
        ),
    },
    {
        "language_code": "it",
        "level": "A1",
        "title": "Primi saluti",
        "description": "Practise simple Italian greetings and introductions.",
        "exercises": (
            ("vocabulary", "Choose the Italian translation of “Good morning”.", ["Buonasera", "Buongiorno", "Arrivederci"], "Buongiorno"),
            ("vocabulary", "Choose the Italian translation of “Thank you”.", ["Per favore", "Grazie", "Scusa"], "Grazie"),
            ("phrases", "Complete: Mi ___ Marco.", ["chiamo", "chiami", "chiamano"], "chiamo"),
        ),
    },
)


class Command(BaseCommand):
    help = "Create the original sample learning content for Russian, English and Italian."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEMO_MODE or connection.vendor != "sqlite":
            raise RuntimeError(
                "seed_learning is restricted to the isolated SQLite demo database. "
                "The restored PostgreSQL database already has learning content."
            )

        created_scenarios = 0
        created_exercises = 0
        for item in SCENARIOS:
            scenario, created = Scenario.objects.get_or_create(
                language_code=item["language_code"],
                title=item["title"],
                defaults={
                    "level": item["level"],
                    "description": item["description"],
                },
            )
            created_scenarios += int(created)
            for skill, prompt, choices, correct_answer in item["exercises"]:
                _, exercise_created = Exercise.objects.get_or_create(
                    scenario=scenario,
                    prompt=prompt,
                    defaults={
                        "skill": skill,
                        "options": choices,
                        "correct_answer": correct_answer,
                    },
                )
                created_exercises += int(exercise_created)

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {created_scenarios} scenarios and "
                f"{created_exercises} exercises."
            )
        )
