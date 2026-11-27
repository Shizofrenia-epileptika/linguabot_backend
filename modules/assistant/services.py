import json
import re
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.conf import settings


class AIServiceError(Exception):
    pass


class DemoTutor:
    def reply(self, *, language_code, user_message, history, scenario):
        corrections = []
        match = (
            re.search(r"\bi has\b", user_message, flags=re.IGNORECASE)
            if language_code == "en"
            else None
        )
        if match:
            original = match.group(0)
            corrections.append(
                {
                    "original": original,
                    "corrected": "I have",
                    "explanation": "Use 'have' with 'I'.",
                }
            )

        if corrections:
            response = (
                "Good effort! In English, say "
                f"'{corrections[0]['corrected']}'. "
                "Can you try another sentence using the same structure?"
            )
        else:
            responses = {
                "ru": (
                    "Хорошее начало! Давайте потренируем русский. "
                    "Напишите ещё одно предложение о своём дне."
                ),
                "en": (
                    "Thanks for your message! Let's practise English. "
                    "Could you add one more sentence about your day?"
                ),
                "it": (
                    "Ottimo! Continuiamo a praticare l'italiano. "
                    "Scrivi un'altra frase sulla tua giornata."
                ),
            }
            response = responses[language_code]
        return {"message": response, "corrections": corrections}


class OllamaTutor:
    def reply(self, *, language_code, user_message, history, scenario):
        language_names = {"ru": "Russian", "en": "English", "it": "Italian"}
        scenario_context = (
            f" Practice scenario: {scenario.title}. "
            f"{getattr(scenario, 'description', None) or getattr(scenario, 'goal', '')}"
            if scenario
            else ""
        )
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a supportive language tutor. Reply in "
                    f"{language_names[language_code]}. Briefly correct important "
                    "learner errors. Return only JSON with keys 'message' and "
                    "'corrections'. The corrections key must be an array of objects "
                    "with original, corrected, and explanation fields."
                    + scenario_context
                ),
            }
        ]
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
                "format": "json",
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
        message = result.get("message")
        corrections = result.get("corrections", [])
        if not isinstance(message, str) or not message.strip():
            raise AIServiceError("The local AI response is missing its message.")
        if not isinstance(corrections, list):
            raise AIServiceError("The local AI response has invalid corrections.")
        if any(
            not isinstance(item, dict)
            or any(
                not isinstance(item.get(field), str)
                for field in ("original", "corrected", "explanation")
            )
            for item in corrections
        ):
            raise AIServiceError("The local AI response has invalid correction details.")
        return {"message": message.strip(), "corrections": corrections}


def get_tutor():
    if settings.LOCAL_AI_PROVIDER == "demo":
        return DemoTutor()
    if settings.LOCAL_AI_PROVIDER == "ollama":
        return OllamaTutor()
    raise AIServiceError("LOCAL_AI_PROVIDER must be 'demo' or 'ollama'.")
