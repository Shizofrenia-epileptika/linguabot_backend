import json
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.conf import settings

from .rule_catalog import RuleCatalogError, get_rule_catalog, select_explanations


class AIServiceError(Exception):
    pass


class DemoTutor:
    def reply(
        self,
        *,
        language_code,
        user_message,
        history,
        scenario,
        learner_level,
        previously_explained,
    ):
        corrected = user_message.replace("I has", "I have")
        corrections = []
        if corrected != user_message:
            corrections.append(
                {
                    "original": "I has",
                    "correct": "I have",
                    "rule_id": "present_simple_s",
                }
            )
        return {
            "corrected": corrected,
            "reply": "Thanks for your message! Let's practise English. "
            "Could you add one more sentence about your day?",
            "corrections": select_explanations(
                corrections,
                learner_level=learner_level,
                previously_explained=previously_explained,
                user_message=user_message,
                target_rule_ids=getattr(scenario, "target_rules", ()),
            ),
        }


class OllamaTutor:
    RESPONSE_SCHEMA = {
        "type": "object",
        "properties": {
            "corrected": {"type": "string"},
            "corrections": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "original": {"type": "string"},
                        "correct": {"type": "string"},
                        "rule_id": {"type": "string"},
                    },
                    "required": ["original", "correct", "rule_id"],
                    "additionalProperties": False,
                },
            },
            "reply": {"type": "string"},
        },
        "required": ["corrected", "corrections", "reply"],
        "additionalProperties": False,
    }

    def reply(
        self,
        *,
        language_code,
        user_message,
        history,
        scenario,
        learner_level,
        previously_explained,
    ):
        try:
            catalog = get_rule_catalog()
            rule_descriptions = [
                {
                    "rule_id": rule["rule_id"],
                    "name": rule["name"],
                    "category": rule["category"],
                    "levels": rule["levels"],
                    "text_en": rule.get("text_en", ""),
                    "wrong": rule.get("wrong", ""),
                    "right": rule.get("right", ""),
                }
                for rule in catalog.values()
            ]
        except RuleCatalogError as exc:
            raise AIServiceError(str(exc)) from exc

        scenario_context = ""
        if scenario:
            scenario_context = (
                f"\nPractice scenario: {scenario.title}. "
                f"{getattr(scenario, 'description', None) or getattr(scenario, 'goal', '')}"
            )
        target_rule_ids = getattr(scenario, "target_rules", ()) if scenario else ()
        if isinstance(target_rule_ids, (list, tuple, set)):
            scenario_context += (
                "\nScenario target rule IDs (prioritize these explanations): "
                + ", ".join(str(rule_id) for rule_id in target_rule_ids)
            )
        system_prompt = (
            "You are a supportive English conversation partner. Correct every "
            "grammar, vocabulary, and spelling error in the learner's latest "
            "message, making only minimal changes. Do not decide which errors to "
            "explain. Continue the existing conversation: use previous turns to "
            "understand references, answer the learner's latest message in context, "
            "and do not restart with a generic greeting or unrelated question. "
            "Remember facts and questions from earlier turns. If the latest message "
            "is a follow-up, respond to that follow-up. Return one JSON object with "
            "exactly these keys in this order: "
            "'corrected', 'corrections', 'reply'. 'corrected' is the complete "
            "corrected learner message, or an exact copy, including capitalization "
            "and punctuation, if there are no errors. "
            "'corrections' contains every detected error as objects with string "
            "fields 'original', 'correct', and 'rule_id'. Use only rule_id values "
            "from the supplied catalog; use the rule descriptions and examples "
            "to choose the most specific match, and use 'other' if none fits. "
            "'original' and 'correct' should contain only the smallest corrected "
            "phrase. A to_be rule applies only to am/is/are errors, never to "
            "have/has errors. For example, 'I has a book' -> 'I have a book' is "
            "a Present Simple subject-verb error and should use present_simple_s. "
            "'reply' is a "
            "natural continuation of the conversation and must not mention or "
            "explain corrections. The learner's CEFR level is "
            f"{learner_level or 'unknown'}. Rule catalog: "
            f"{json.dumps(rule_descriptions, ensure_ascii=False, separators=(',', ':'))}"
            + scenario_context
        )
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(
            {"role": item["role"], "content": item["content"]}
            for item in history[-12:]
        )
        messages.append({"role": "user", "content": user_message})

        payload = json.dumps(
            {
                "model": settings.LOCAL_AI_MODEL,
                "messages": messages,
                "stream": False,
                "format": self.RESPONSE_SCHEMA,
                "options": {"num_ctx": 16384},
            }
        ).encode("utf-8")
        request = Request(
            f"{settings.LOCAL_AI_BASE_URL.rstrip('/')}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=90) as response:
                body = json.loads(response.read().decode("utf-8"))
            result = json.loads(body["message"]["content"])
        except (URLError, TimeoutError, OSError, ValueError, KeyError, TypeError) as exc:
            raise AIServiceError(
                "The configured local AI service did not return a valid response."
            ) from exc

        if not isinstance(result, dict):
            raise AIServiceError("The local AI response must be a JSON object.")
        if set(result) != {"corrected", "corrections", "reply"}:
            raise AIServiceError(
                "The local AI response must contain exactly corrected, corrections, and reply."
            )
        corrected = result.get("corrected")
        reply = result.get("reply")
        raw_corrections = result.get("corrections")
        if (
            not isinstance(corrected, str)
            or not corrected.strip()
            or not isinstance(reply, str)
            or not reply.strip()
            or not isinstance(raw_corrections, list)
        ):
            raise AIServiceError(
                "The local AI response must include corrected, corrections, and reply."
            )

        known_rule_ids = set(catalog)
        corrections = []
        for item in raw_corrections:
            if (
                not isinstance(item, dict)
                or set(item) != {"original", "correct", "rule_id"}
                or not isinstance(item.get("original"), str)
                or not item["original"].strip()
                or item["original"].casefold() not in user_message.casefold()
                or not isinstance(item.get("correct"), str)
                or not item["correct"].strip()
                or not isinstance(item.get("rule_id"), str)
            ):
                raise AIServiceError("The local AI response has invalid correction details.")
            rule_id = item["rule_id"]
            corrections.append(
                {
                    "original": item["original"],
                    "correct": item["correct"],
                    "rule_id": rule_id if rule_id in known_rule_ids else "other",
                }
            )
        if not corrections and corrected != user_message:
            same_except_formatting = (
                corrected.strip().rstrip(".!?").casefold()
                == user_message.strip().rstrip(".!?").casefold()
            )
            if not same_except_formatting:
                raise AIServiceError(
                    "The local AI changed the learner message without reporting a correction."
                )
            corrected = user_message

        return {
            "corrected": corrected,
            "reply": reply.strip(),
            "corrections": select_explanations(
                corrections,
                learner_level=learner_level,
                previously_explained=previously_explained,
                user_message=user_message,
                target_rule_ids=target_rule_ids,
            ),
        }


def get_tutor():
    if settings.LOCAL_AI_PROVIDER == "demo":
        return DemoTutor()
    if settings.LOCAL_AI_PROVIDER == "ollama":
        return OllamaTutor()
    raise AIServiceError("LOCAL_AI_PROVIDER must be 'demo' or 'ollama'.")
