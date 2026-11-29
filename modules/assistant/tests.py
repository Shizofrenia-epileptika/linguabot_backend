import json
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from .rule_catalog import select_explanations
from .services import AIServiceError, OllamaTutor


class CorrectionPolicyTests(SimpleTestCase):
    def test_selects_one_level_appropriate_explanation_and_keeps_other_errors(self):
        corrections = [
            {"original": "I has", "correct": "I have", "rule_id": "present_simple_s"},
            {
                "original": "made a photo",
                "correct": "took a photo",
                "rule_id": "word_choice",
            },
            {
                "original": "go to school yesterday",
                "correct": "went to school yesterday",
                "rule_id": "past_tense_needed",
            },
        ]

        result = select_explanations(
            corrections,
            learner_level="A1",
            user_message="I has made a photo and go to school yesterday",
        )

        self.assertEqual(len(result), 3)
        self.assertTrue(result[0]["explained"])
        self.assertIn("Present Simple", result[0]["explanation"])
        self.assertFalse(result[1]["explained"])
        self.assertEqual(result[1]["explanation"], None)
        self.assertFalse(result[2]["explained"])

    def test_repeated_explained_rule_does_not_consume_limit(self):
        result = select_explanations(
            [
                {"original": "I has", "correct": "I have", "rule_id": "present_simple_s"},
                {
                    "original": "went yesterday",
                    "correct": "went yesterday",
                    "rule_id": "past_tense_needed",
                },
            ],
            learner_level="A1",
            previously_explained={"present_simple_s"},
            user_message="I has went yesterday",
        )

        self.assertFalse(result[0]["explained"])
        self.assertTrue(result[1]["explained"])

    def test_b1_explains_at_most_two_grammar_errors(self):
        corrections = [
            {"original": f"error {index}", "correct": f"fix {index}", "rule_id": rule_id}
            for index, rule_id in enumerate(
                ("past_tense_needed", "present_simple_s", "word_order")
            )
        ]

        result = select_explanations(
            corrections,
            learner_level="B1",
            user_message="error 0; error 1; error 2",
        )

        self.assertEqual(sum(item["explained"] for item in result), 2)

    def test_excludes_non_explanatory_and_above_level_rules(self):
        result = select_explanations(
            [
                {"original": "make a photo", "correct": "take a photo", "rule_id": "word_choice"},
                {
                    "original": "If I would have",
                    "correct": "If I had",
                    "rule_id": "third_conditional",
                },
                {
                    "original": "good in maths",
                    "correct": "good at maths",
                    "rule_id": "dependent_preposition",
                },
            ],
            learner_level="A1",
            user_message="I make a photo. If I would have time, I am good in maths.",
        )

        self.assertTrue(all(not item["explained"] for item in result))

    @override_settings(
        LOCAL_AI_BASE_URL="http://127.0.0.1:11434",
        LOCAL_AI_MODEL="test-model",
    )
    @patch("modules.assistant.services.urlopen")
    def test_ollama_contract_returns_corrected_reply_and_backend_explanations(
        self, urlopen
    ):
        history = [
            {"role": "user", "content": "I work in a bakery."},
            {"role": "assistant", "content": "What do you enjoy making there?"},
        ]
        model_result = {
            "corrected": "Yesterday I went to the museum.",
            "corrections": [
                {
                    "original": "I go",
                    "correct": "I went",
                    "rule_id": "past_tense_needed",
                }
            ],
            "reply": "What did you enjoy most?",
        }
        response_body = json.dumps(
            {"message": {"content": json.dumps(model_result)}}
        ).encode("utf-8")
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = response_body

        result = OllamaTutor().reply(
            language_code="en",
            user_message="Yesterday I go to the museum.",
            history=history,
            scenario=None,
            learner_level="A2",
            previously_explained=set(),
        )

        self.assertEqual(result["corrected"], model_result["corrected"])
        self.assertEqual(result["reply"], model_result["reply"])
        self.assertTrue(result["corrections"][0]["explained"])
        sent_payload = json.loads(urlopen.call_args.args[0].data.decode("utf-8"))
        self.assertGreaterEqual(sent_payload["options"]["num_ctx"], 16384)
        self.assertIn("corrected", sent_payload["messages"][0]["content"])
        self.assertIn("rule_id", sent_payload["messages"][0]["content"])
        self.assertIn("text_en", sent_payload["messages"][0]["content"])
        self.assertIn("She work and have a car.", sent_payload["messages"][0]["content"])
        self.assertIn("I has a book", sent_payload["messages"][0]["content"])
        self.assertIn(
            "answer the learner's latest message in context",
            sent_payload["messages"][0]["content"],
        )
        self.assertEqual(
            sent_payload["messages"][-3:],
            [
                {"role": "user", "content": "I work in a bakery."},
                {"role": "assistant", "content": "What do you enjoy making there?"},
                {"role": "user", "content": "Yesterday I go to the museum."},
            ],
        )

    @override_settings(
        LOCAL_AI_BASE_URL="http://127.0.0.1:11434",
        LOCAL_AI_MODEL="test-model",
    )
    @patch("modules.assistant.services.urlopen")
    def test_scenario_prompt_uses_topics_role_targets_and_turn_position(self, urlopen):
        response_body = json.dumps(
            {
                "message": {
                    "content": json.dumps(
                        {
                            "corrected": "I go fishing.",
                            "corrections": [],
                            "reply": "What did you catch?",
                        }
                    )
                }
            }
        ).encode("utf-8")
        urlopen.return_value.__enter__.return_value.read.return_value = response_body
        scenario = SimpleNamespace(
            title="Weekend plans",
            bot_role="a friendly fishing guide",
            goal="Talk about weekend activities.",
            conversation_topics=["weekend plans", "fishing"],
            target_vocabulary=["fishing rod", "lake"],
            target_grammar_ru="Past Simple",
            target_rules=["past_tense_needed"],
        )
        history = [
            {"role": "user", "content": f"Turn {index}"}
            for index in range(4)
        ]

        OllamaTutor().reply(
            language_code="en",
            user_message="I go fishing.",
            history=history,
            scenario=scenario,
            learner_level="A2",
            previously_explained=set(),
        )

        system_prompt = json.loads(
            urlopen.call_args.args[0].data
        )["messages"][0]["content"]
        self.assertIn("a friendly fishing guide", system_prompt)
        self.assertIn("Talk about weekend activities.", system_prompt)
        self.assertIn("Current topic: fishing", system_prompt)
        self.assertIn("fishing rod; lake", system_prompt)
        self.assertIn("Past Simple", system_prompt)
        self.assertIn("past_tense_needed", system_prompt)

    @override_settings(
        LOCAL_AI_BASE_URL="http://127.0.0.1:11434",
        LOCAL_AI_MODEL="test-model",
    )
    @patch("modules.assistant.services.urlopen")
    def test_ollama_formatting_only_change_preserves_original_message(self, urlopen):
        response_body = json.dumps(
            {
                "message": {
                    "content": json.dumps(
                        {
                            "corrected": "Yes.",
                            "corrections": [],
                            "reply": "What do you like about it?",
                        }
                    )
                }
            }
        ).encode("utf-8")
        urlopen.return_value.__enter__.return_value.read.return_value = response_body

        result = OllamaTutor().reply(
            language_code="en",
            user_message="yes",
            history=[],
            scenario=None,
            learner_level="A1",
            previously_explained=set(),
        )

        self.assertEqual(result["corrected"], "yes")
        self.assertEqual(result["corrections"], [])
        self.assertEqual(result["reply"], "What do you like about it?")

    @override_settings(
        LOCAL_AI_BASE_URL="http://127.0.0.1:11434",
        LOCAL_AI_MODEL="test-model",
    )
    @patch("modules.assistant.services.urlopen")
    def test_ollama_rejects_old_response_contract(self, urlopen):
        response_body = json.dumps(
            {"message": {"content": json.dumps({"message": "Hello", "corrections": []})}}
        ).encode("utf-8")
        urlopen.return_value.__enter__.return_value.read.return_value = response_body

        with self.assertRaises(AIServiceError):
            OllamaTutor().reply(
                language_code="en",
                user_message="Hello.",
                history=[],
                scenario=None,
                learner_level="A1",
                previously_explained=set(),
            )

    @override_settings(
        LOCAL_AI_BASE_URL="http://127.0.0.1:11434",
        LOCAL_AI_MODEL="test-model",
    )
    @patch("modules.assistant.services.urlopen")
    def test_ollama_reports_empty_corrected_field(self, urlopen):
        response_body = json.dumps(
            {
                "message": {
                    "content": json.dumps(
                        {
                            "corrected": "",
                            "corrections": [],
                            "reply": "What happened next?",
                        }
                    )
                }
            }
        ).encode("utf-8")
        urlopen.return_value.__enter__.return_value.read.return_value = response_body

        with self.assertRaisesRegex(AIServiceError, "empty or invalid 'corrected'"):
            OllamaTutor().reply(
                language_code="en",
                user_message="I went shopping.",
                history=[],
                scenario=None,
                learner_level="A1",
                previously_explained=set(),
            )
