from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.learning.legacy_models import LegacyScenario
from modules.learning.models import Scenario
from modules.progress.models import ProgressEvent
from modules.users.models import User

from .legacy_models import LegacyChatMessage, LegacyChatSession, LegacyUserError
from .models import ChatMessage, ChatSession, ChatUserErrorMetadata
from .rule_catalog import NON_EXPLAINABLE_RULE_IDS, RuleCatalogError, get_rule_catalog
from .services import AIServiceError, get_tutor


class ChatSessionListCreateView(APIView):
    def get(self, request):
        if connection.vendor == "postgresql":
            sessions = LegacyChatSession.objects.filter(user_id=request.user.pk)
            return Response(
                [
                    {
                        "id": session.pk,
                        "language": "en",
                        "scenario_id": session.scenario_id,
                        "updated_at": session.ended_at or session.started_at,
                        "messages": LegacyChatMessage.objects.filter(
                            session_id=session.pk
                        ).count(),
                    }
                    for session in sessions
                ]
            )

        sessions = ChatSession.objects.filter(user_id=request.user.pk).prefetch_related(
            "messages"
        )
        return Response(
            [
                {
                    "id": session.pk,
                    "language": session.language_code,
                    "scenario_id": session.scenario_id,
                    "updated_at": session.updated_at,
                    "messages": session.messages.count(),
                }
                for session in sessions
            ]
        )

    def post(self, request):
        language = request.data.get("language", "en")
        if language != "en":
            raise serializers.ValidationError(
                {"language": "Only English is currently supported."}
            )
        opening_line = request.data.get("opening_line", "")
        if not isinstance(opening_line, str) or len(opening_line) > 1000:
            raise serializers.ValidationError(
                {"opening_line": "Opening lines must be 1000 characters or fewer."}
            )

        scenario = None
        scenario_id = request.data.get("scenario_id")
        if scenario_id is not None:
            try:
                scenario_model = (
                    LegacyScenario
                    if connection.vendor == "postgresql"
                    else Scenario
                )
                scenario = scenario_model.objects.get(pk=scenario_id)
                if connection.vendor != "postgresql" and scenario.language_code != "en":
                    raise scenario_model.DoesNotExist
            except (LegacyScenario.DoesNotExist, Scenario.DoesNotExist, ValueError, TypeError) as exc:
                raise serializers.ValidationError(
                    {"scenario_id": "Choose a scenario for the selected language."}
                ) from exc

        if connection.vendor == "postgresql":
            with transaction.atomic():
                session = LegacyChatSession.objects.create(
                    user_id=request.user.pk,
                    scenario_id=scenario.pk if scenario else None,
                )
                if opening_line.strip():
                    LegacyChatMessage.objects.create(
                        session_id=session.pk,
                        role="assistant",
                        content=opening_line.strip(),
                        corrections=[],
                    )
            return Response(
                {
                    "id": session.pk,
                    "language": session.language_code,
                    "scenario_id": session.scenario_id,
                },
                status=status.HTTP_201_CREATED,
            )

        with transaction.atomic():
            session = ChatSession.objects.create(
                user_id=request.user.pk,
                language_code=language,
                scenario=scenario,
            )
            if opening_line.strip():
                ChatMessage.objects.create(
                    session=session,
                    role="assistant",
                    content=opening_line.strip(),
                )
        return Response(
            {
                "id": session.pk,
                "language": session.language_code,
                "scenario_id": session.scenario_id,
            },
            status=status.HTTP_201_CREATED,
        )


class ChatMessageListCreateView(APIView):
    def get(self, request, session_id):
        session = self._get_session(request, session_id)
        if connection.vendor == "postgresql":
            messages = LegacyChatMessage.objects.filter(session_id=session.pk)
        else:
            messages = session.messages.all()
        return Response(
            [
                {
                    "id": message.pk,
                    "role": message.role,
                    "content": message.content,
                    "corrected": _stored_corrected(message.corrections),
                    "corrections": _stored_correction_items(message.corrections),
                    "created_at": message.created_at,
                }
                for message in messages
            ]
        )

    def post(self, request, session_id):
        session = self._get_session(request, session_id)
        content = request.data.get("content")
        if not isinstance(content, str) or not content.strip():
            raise serializers.ValidationError({"content": "A message is required."})
        if len(content) > 4000:
            raise serializers.ValidationError(
                {"content": "Messages must be 4000 characters or fewer."}
            )

        if connection.vendor == "postgresql":
            stored_history = list(
                LegacyChatMessage.objects.filter(session_id=session.pk)
                .values("role", "content", "corrections")
                .order_by("created_at", "id")
            )
            scenario = session.scenario
        else:
            stored_history = list(
                session.messages.values("role", "content", "corrections").order_by(
                    "created_at", "id"
                )
            )
            scenario = session.scenario
        history = [
            {"role": item["role"], "content": item["content"]}
            for item in stored_history
        ]
        previously_explained = {
            correction["rule_id"]
            for message in stored_history
            if message["role"] == "assistant"
            for correction in _stored_correction_items(message["corrections"])
            if correction.get("explained") and correction.get("rule_id")
        }
        learner_level = User.objects.only("current_lvl").get(
            pk=request.user.pk
        ).current_lvl
        try:
            tutor = get_tutor()
            result = tutor.reply(
                language_code=session.language_code,
                user_message=content.strip(),
                history=history,
                scenario=scenario,
                learner_level=learner_level,
                previously_explained=previously_explained,
            )
        except AIServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        now = timezone.now()
        turn_number = sum(item["role"] == "user" for item in stored_history) + 1
        stored_corrections = {
            "corrected": result["corrected"],
            "items": result["corrections"],
        }
        with transaction.atomic():
            if connection.vendor == "postgresql":
                user_message = LegacyChatMessage.objects.create(
                    session_id=session.pk,
                    role="user",
                    content=content.strip(),
                    corrections=[],
                )
                assistant_message = LegacyChatMessage.objects.create(
                    session_id=session.pk,
                    role="assistant",
                    content=result["reply"],
                    corrections=stored_corrections,
                )
            else:
                user_message = ChatMessage.objects.create(
                    session=session,
                    role="user",
                    content=content.strip(),
                )
                assistant_message = ChatMessage.objects.create(
                    session=session,
                    role="assistant",
                    content=result["reply"],
                    corrections=stored_corrections,
                )
                session.updated_at = now
                session.save(update_fields=("updated_at",))
            for correction in result["corrections"]:
                error = LegacyUserError.objects.create(
                    user_id=request.user.pk,
                    origin="chat",
                    topic_id=getattr(scenario, "topic_id", None),
                    rule_id=correction["rule_id"],
                    original=correction["original"],
                    corrected=correction["correct"],
                    created_at=now,
                )
                ChatUserErrorMetadata.objects.create(
                    user_error_id=error.pk,
                    session_id=session.pk,
                    turn_number=turn_number,
                    explained_in_chat=correction["explained"],
                    created_at=now,
                )
            ProgressEvent.objects.create(
                user_id=request.user.pk,
                language_code=session.language_code,
                event_type="chat",
            )
        return Response(
            {
                "user_message": {
                    "id": user_message.pk,
                    "role": user_message.role,
                    "content": user_message.content,
                    "corrected": None,
                    "corrections": [],
                },
                "assistant_message": {
                    "id": assistant_message.pk,
                    "role": assistant_message.role,
                    "content": assistant_message.content,
                    "corrected": result["corrected"],
                    "corrections": result["corrections"],
                },
                "provider": "local-demo" if settings.LOCAL_AI_PROVIDER == "demo" else "ollama",
            },
            status=status.HTTP_201_CREATED,
        )

    @staticmethod
    def _get_session(request, session_id):
        if connection.vendor == "postgresql":
            try:
                return LegacyChatSession.objects.select_related("scenario").get(
                    pk=session_id,
                    user_id=request.user.pk,
                )
            except LegacyChatSession.DoesNotExist as exc:
                raise serializers.ValidationError(
                    {"session_id": "Chat session not found."}
                ) from exc
        try:
            return ChatSession.objects.get(pk=session_id, user_id=request.user.pk)
        except ChatSession.DoesNotExist as exc:
            raise serializers.ValidationError(
                {"session_id": "Chat session not found."}
            ) from exc


class ChatSessionSummaryView(APIView):
    def get(self, request, session_id):
        session = ChatMessageListCreateView._get_session(request, session_id)
        try:
            catalog = get_rule_catalog()
        except RuleCatalogError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        metadata = list(
            ChatUserErrorMetadata.objects.filter(session_id=session.pk).order_by(
                "turn_number", "id"
            )
        )
        errors_by_id = {
            error.pk: error
            for error in LegacyUserError.objects.filter(
                user_id=request.user.pk,
                pk__in=[item.user_error_id for item in metadata],
            )
        }
        learner_level = User.objects.only("current_lvl").get(
            pk=request.user.pk
        ).current_lvl
        explanation_language = (
            "text_ru" if learner_level in {"A1", "A2"} else "text_en"
        )
        grouped = {}
        error_turns = set()
        for item in metadata:
            error = errors_by_id.get(item.user_error_id)
            if error is None:
                continue
            error_turns.add(item.turn_number)
            group = grouped.setdefault(
                error.rule_id,
                {
                    "rule_id": error.rule_id,
                    "rule_name": catalog.get(error.rule_id, {}).get("name"),
                    "category": catalog.get(error.rule_id, {}).get("category", "other"),
                    "display_group": (
                        "words_and_spelling"
                        if error.rule_id in NON_EXPLAINABLE_RULE_IDS
                        else "grammar"
                    ),
                    "above_level": bool(
                        error.rule_id in catalog
                        and error.rule_id not in NON_EXPLAINABLE_RULE_IDS
                        and learner_level not in catalog[error.rule_id]["levels"]
                    ),
                    "explanation_text": (
                        catalog[error.rule_id].get(explanation_language)
                        if error.rule_id in catalog
                        and error.rule_id not in NON_EXPLAINABLE_RULE_IDS
                        and catalog[error.rule_id]["human_reviewed"]
                        and learner_level in catalog[error.rule_id]["levels"]
                        else None
                    ),
                    "count": 0,
                    "explained_in_chat": False,
                    "examples": [],
                },
            )
            group["count"] += 1
            group["explained_in_chat"] = (
                group["explained_in_chat"] or item.explained_in_chat
            )
            group["examples"].append(
                {
                    "turn_number": item.turn_number,
                    "original": error.original,
                    "correct": error.corrected,
                }
            )

        if connection.vendor == "postgresql":
            total_turns = LegacyChatMessage.objects.filter(
                session_id=session.pk, role="user"
            ).count()
        else:
            total_turns = session.messages.filter(role="user").count()
        return Response(
            {
                "session_id": session.pk,
                "total_turns": total_turns,
                "error_free_turns": max(total_turns - len(error_turns), 0),
                "errors": sorted(
                    grouped.values(),
                    key=lambda group: (-group["count"], group["rule_id"]),
                ),
            }
        )


def _stored_corrected(corrections):
    if isinstance(corrections, dict):
        corrected = corrections.get("corrected")
        return corrected if isinstance(corrected, str) else None
    return None


def _stored_correction_items(corrections):
    if isinstance(corrections, dict):
        items = corrections.get("items", [])
        return items if isinstance(items, list) else []
    return corrections if isinstance(corrections, list) else []
