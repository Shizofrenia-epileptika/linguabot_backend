import json
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.conf import settings

from .rule_catalog import RuleCatalogError, get_rule_catalog, select_explanations


class AIServiceError(Exception):
    pass


PROMPT_STYLE = {
    "A1-A2": (
        "Use simple, frequent words and short sentences. Write 2-3 short sentences, "
        "usually no more than 8 words each. React to the learner and add a relevant "
        "follow-up question when it feels natural."
    ),
    "B1-B2": (
        "Use varied, natural vocabulary. Write 2-4 sentences, react to the learner, "
        "and add a relevant follow-up question when it feels natural."
    ),
}

PROMPT_EXAMPLES = {
    "A1-A2": """
Examples:
Student: "My sister like music." -> {"corrected":"My sister likes music.","corrections":[{"original":"sister like","correct":"sister likes","rule_id":"present_simple_s"}],"reply":"Nice! I like music too. What music does your sister like?"}
Student: "I live in a small town." -> {"corrected":"I live in a small town.","corrections":[],"reply":"That sounds nice. What do you like about your town?"}""",
    "B1-B2": """
Examples:
Student: "I am wanting to visit Paris because I have been there in 2019." -> {"corrected":"I want to visit Paris because I was there in 2019.","corrections":[{"original":"I am wanting","correct":"I want","rule_id":"stative_continuous"},{"original":"I have been there in 2019","correct":"I was there in 2019","rule_id":"present_perfect_vs_past"}],"reply":"Paris is beautiful in spring. What would you like to see first?"}
Student: "He must to leave early." -> {"corrected":"He must leave early.","corrections":[{"original":"must to leave","correct":"must leave","rule_id":"modal_base_verb"}],"reply":"That is a pity. Why does he have to go?"}""",
}

OUTPUT_INSTRUCTIONS = """Reply only with one JSON object. Do not include markdown or extra text.
Use exactly these keys: "corrected", "corrections", "reply".
"corrected" is the entire learner message with all genuine language errors corrected using only minimal changes. If there are no errors, copy the input exactly, including its capitalization and punctuation.
"corrections" lists every genuine grammar, vocabulary, and spelling error in order. Use an empty list if there are none. Each item must have exactly "original", "correct", and "rule_id". Use the smallest exact wrong fragment in "original", its correction in "correct", and one rule ID from the supplied catalog. Use "other" only when no listed rule fits.
"reply" continues the conversation naturally. Use earlier turns to understand references, remember facts and questions, and answer the learner's latest message in context. Do not restart with a generic greeting. Do not mention or explain corrections in "reply".
Do not correct facts, opinions, or the learner's choice of meaning. Do not mark capitalization, final punctuation, missing apostrophes, or informal chat expressions such as idk, tbh, nah, gonna, or wanna as errors by themselves. Preserve the learner's meaning and informal tone.
Correct short or one-word answers only when they contain a genuine language error.
Use a "to_be_*" rule only for am/is/are errors, never for have/has. For example, "I has a book" -> "I have a book" is a Present Simple subject-verb error and uses "present_simple_s".
"""


def _prompt_text(value):
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return "; ".join(str(item) for item in value)
    return str(value)


def _format_rule_catalog(catalog, learner_level):
    return [
        {
            key: rule[key]
            for key in ("rule_id", "name", "category", "text_en", "wrong", "right")
            if key in rule
        }
        for rule in catalog.values()
        if learner_level in rule.get("levels", [])
    ]


def _build_system_prompt(scenario, learner_level, catalog, history):
    band = "A1-A2" if learner_level in {"A1", "A2"} else "B1-B2"
    style = PROMPT_STYLE[band]
    rules = json.dumps(
        _format_rule_catalog(catalog, learner_level),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    if scenario:
        topics = getattr(scenario, "conversation_topics", None) or getattr(
            scenario, "topics", ()
        )
        if isinstance(topics, str):
            topics = [topics]
        if not isinstance(topics, (list, tuple)):
            topics = []
        learner_turns = sum(item.get("role") == "user" for item in history)
        current_topic = (
            topics[min(learner_turns // 4, len(topics) - 1)] if topics else ""
        )
        target_rule_ids = getattr(scenario, "target_rules", ()) or ()
        if isinstance(target_rule_ids, str):
            target_rule_ids = [target_rule_ids]
        target_rule_ids = [
            rule_id
            for rule_id in target_rule_ids
            if rule_id in catalog and learner_level in catalog[rule_id].get("levels", [])
        ]
        target_vocabulary = _prompt_text(
            getattr(scenario, "target_vocabulary", None)
        )
        target_grammar = _prompt_text(
            getattr(scenario, "target_grammar", None)
            or getattr(scenario, "target_grammar_ru", None)
        )
        prompt = (
            "You are playing a role in an English practice dialogue with a "
            "Russian-speaking learner. Stay in character as "
            f"{getattr(scenario, 'bot_role', '') or 'a friendly conversation partner'}. "
            f"The learner's CEFR level is {learner_level or 'unknown'}. "
            f"The scenario is {getattr(scenario, 'title', '')}. "
            f"Goal: {getattr(scenario, 'goal', '') or getattr(scenario, 'description', '')}. "
            f"Conversation topics in order: {_prompt_text(topics)}. "
            f"Current topic: {current_topic or 'continue naturally from the conversation'}. "
            f"Target vocabulary: {target_vocabulary or 'use suitable scenario vocabulary'}. "
            f"Target grammar: {target_grammar or 'encourage the learner to use the target structures'}. "
            "Encourage the target vocabulary and grammar naturally without forcing them. "
            "If the learner goes off-topic, respond briefly and return to the current "
            "topic. Usually ask one relevant open follow-up question; do not repeat "
            "questions already asked. A question is not required in every reply. "
            "If the learner writes in Russian, answer in English. "
        )
        if target_rule_ids:
            prompt += (
                "Prioritize these scenario rule IDs when identifying corrections: "
                + ", ".join(target_rule_ids)
                + ". "
            )
    else:
        prompt = (
            "You are a friendly English tutor chatting freely with a Russian-speaking "
            f"learner. The learner's CEFR level is {learner_level or 'unknown'}. "
            "The learner chooses the topic and may change it at any time. If asked "
            "to suggest a topic, offer three suitable topics. If the topic is "
            "inappropriate, politely decline and suggest a safe alternative. "
            "Usually ask one relevant open follow-up question, but do not repeat "
            "questions and do not force a question in every reply. "
            "If the learner writes in Russian, answer in English. "
        )
    return (
        prompt
        + style
        + " Do not use emojis or markdown. "
        + OUTPUT_INSTRUCTIONS
        + "Applicable rule catalog (JSON): "
        + rules
        + PROMPT_EXAMPLES[band]
    )


def _format_assistant_history(content):
    try:
        parsed = json.loads(content)
    except (TypeError, json.JSONDecodeError):
        parsed = None
    if isinstance(parsed, dict) and "reply" in parsed:
        return json.dumps(parsed, ensure_ascii=False)
    return json.dumps(
        {"corrected": "", "corrections": [], "reply": content},
        ensure_ascii=False,
    )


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
        except RuleCatalogError as exc:
            raise AIServiceError(str(exc)) from exc

        target_rule_ids = getattr(scenario, "target_rules", ()) if scenario else ()
        system_prompt = _build_system_prompt(
            scenario,
            learner_level,
            catalog,
            history,
        )
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(
            {
                "role": item["role"],
                "content": (
                    _format_assistant_history(item["content"])
                    if item["role"] == "assistant"
                    else item["content"]
                ),
            }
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
