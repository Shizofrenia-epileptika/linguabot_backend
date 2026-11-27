import json

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection, transaction

from modules.placement_test.models import DataSource

QUESTIONS = (
    ("A1", "grammar", "Choose the correct sentence.", ["She is a student.", "She are a student.", "She be a student."], "She is a student."),
    ("A1", "vocabulary", "Choose the opposite of 'hot'.", ["cold", "warm", "high"], "cold"),
    ("A1", "grammar", "Complete: They ___ from Spain.", ["is", "are", "am"], "are"),
    ("A2", "grammar", "Complete: I ___ to the cinema yesterday.", ["go", "went", "gone"], "went"),
    ("A2", "vocabulary", "A person who teaches students is a ___.", ["teacher", "pilot", "farmer"], "teacher"),
    ("A2", "grammar", "Choose the correct sentence about apples.", ["There is some apples.", "There are some apples.", "There be some apples."], "There are some apples."),
    ("B1", "grammar", "Complete: If it rains, we ___ at home.", ["stay", "will stay", "stayed"], "will stay"),
    ("B1", "vocabulary", "Choose the closest meaning of 'to avoid'.", ["to stay away from", "to look forward to", "to take care of"], "to stay away from"),
    ("B1", "grammar", "Complete: She has lived here ___ 2020.", ["for", "since", "during"], "since"),
    ("B2", "grammar", "Complete: I wish I ___ more time to finish the report.", ["have", "had", "will have"], "had"),
    ("B2", "vocabulary", "Choose the closest meaning of 'to undermine'.", ["to weaken", "to announce", "to imitate"], "to weaken"),
    ("B2", "grammar", "Complete: The proposal, ___ was approved yesterday, starts next month.", ["which", "who", "where"], "which"),
    ("C1", "grammar", "Complete: Rarely ___ such a convincing argument.", ["I have heard", "have I heard", "I heard"], "have I heard"),
    ("C1", "vocabulary", "Choose the closest meaning of 'candid'.", ["frank and honest", "carefully hidden", "overly formal"], "frank and honest"),
    ("C1", "grammar", "Complete: Had they informed us earlier, we ___ a different plan.", ["would choose", "would have chosen", "will have chosen"], "would have chosen"),
    ("C2", "vocabulary", "Choose the closest meaning of 'obfuscate'.", ["to make unclear", "to verify publicly", "to simplify greatly"], "to make unclear"),
    ("C2", "grammar", "Choose the best completion: Not until the data were rechecked ___ the error.", ["they noticed", "did they notice", "they had noticed"], "did they notice"),
    ("C2", "vocabulary", "Choose the closest meaning of 'equivocal'.", ["open to more than one interpretation", "completely reliable", "unusually brief"], "open to more than one interpretation"),
)


class Command(BaseCommand):
    help = "Add original sample questions to the isolated SQLite demo database."

    def handle(self, *args, **options):
        if not settings.DEMO_MODE or connection.vendor != "sqlite":
            raise RuntimeError(
                "seed_placement_test is restricted to the isolated SQLite demo database. "
                "The restored PostgreSQL database already has its own test questions."
            )

        source = DataSource.objects.filter(
            name="Linguabot original placement questions"
        ).first()
        if source is None:
            source = DataSource.objects.create(
                name="Linguabot original placement questions",
                url="urn:linguabot:original-placement-questions",
            )

        created = 0
        with transaction.atomic():
            with connection.cursor() as cursor:
                level_placeholder = "%s::cefr_level" if connection.vendor == "postgresql" else "%s"
                json_placeholder = "%s::jsonb" if connection.vendor == "postgresql" else "%s"
                schema_prefix = "public." if connection.vendor == "postgresql" else ""
                for level, skill, prompt, options_list, correct_answer in QUESTIONS:
                    cursor.execute(
                        f"SELECT id FROM {schema_prefix}level_test_items WHERE prompt = %s",
                        [prompt],
                    )
                    if cursor.fetchone() is not None:
                        continue

                    cursor.execute(
                        f"""
                        INSERT INTO {schema_prefix}level_test_items
                            (level, skill, question_type, context, prompt, options,
                             correct_answer, source_id, origin)
                        VALUES ({level_placeholder}, %s, %s, NULL, %s, {json_placeholder},
                                {json_placeholder}, %s, %s)
                        """,
                        [
                            level,
                            skill,
                            "multiple_choice",
                            prompt,
                            json.dumps(options_list),
                            json.dumps(correct_answer),
                            source.pk,
                            "built_in",
                        ],
                    )
                    created += 1

        self.stdout.write(
            self.style.SUCCESS(f"Created {created} placement questions; {len(QUESTIONS)} total.")
        )
