from django.test import SimpleTestCase

from .services import answers_match, calculate_result


class PlacementScoringTests(SimpleTestCase):
    def make_answers(self, passed_levels):
        return [
            (level, index < (2 if level in passed_levels else 1))
            for level in ("A1", "A2", "B1", "B2", "C1", "C2")
            for index in range(3)
        ]

    def test_result_is_highest_sequential_level_that_passes(self):
        result = calculate_result(self.make_answers({"A1", "A2", "B1"}))

        self.assertEqual(result["result_level"], "B1")
        self.assertEqual(result["total"], 18)
        self.assertEqual(result["by_level"]["B1"], {"correct": 2, "total": 3})

    def test_a1_is_floor_when_no_level_is_passed(self):
        result = calculate_result(self.make_answers(set()))

        self.assertEqual(result["result_level"], "A1")

    def test_requires_questions_for_every_cefr_level(self):
        with self.assertRaises(ValueError):
            calculate_result([("A1", True)])

    def test_string_answers_are_compared_without_case_or_outer_spaces(self):
        self.assertTrue(answers_match("  HELLO ", "hello"))
