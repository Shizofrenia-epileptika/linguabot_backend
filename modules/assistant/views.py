from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.languages.catalog import LANGUAGE_CODES
from modules.languages.models import UserLanguage
from modules.learning.legacy_models import LegacyScenario
from modules.learning.models import Scenario
from modules.progress.models import ProgressEvent

from .legacy_models import LegacyChatMessage, LegacyChatSession
from .models import ChatMessage, ChatSession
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
        preference = UserLanguage.objects.filter(user_id=request.user.pk).first()
        language = request.data.get(
            "language", preference.language_code if preference else "en"
        )
        if not isinstance(language, str) or language not in LANGUAGE_CODES:
            raise serializers.ValidationError(
                {"language": "Choose one of: ru, en, it."}
            )
        if connection.vendor == "postgresql" and language != "en":
            raise serializers.ValidationError(
                {"language": "The restored chat schema stores English sessions only."}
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
                if (
                    connection.vendor != "postgresql"
                    and scenario.language_code != language
                ):
                    raise scenario_model.DoesNotExist
            except (LegacyScenario.DoesNotExist, Scenario.DoesNotExist, ValueError, TypeError) as exc:
                raise serializers.ValidationError(
                    {"scenario_id": "Choose a scenario for the selected language."}
                ) from exc

        if connection.vendor == "postgresql":
            session = LegacyChatSession.objects.create(
                user_id=request.user.pk,
                scenario_id=scenario.pk if scenario else None,
            )
            return Response(
                {
                    "id": session.pk,
                    "language": session.language_code,
                    "scenario_id": session.scenario_id,
                },
                status=status.HTTP_201_CREATED,
            )

        session = ChatSession.objects.create(
            user_id=request.user.pk,
            language_code=language,
            scenario=scenario,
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
                    "corrections": message.corrections or [],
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
            history = list(
                LegacyChatMessage.objects.filter(session_id=session.pk)
                .values("role", "content")
                .order_by("created_at", "id")
            )
            scenario = session.scenario
        else:
            history = list(
                session.messages.values("role", "content").order_by("created_at", "id")
            )
            scenario = session.scenario
        try:
            tutor = get_tutor()
            result = tutor.reply(
                language_code=session.language_code,
                user_message=content.strip(),
                history=history,
                scenario=scenario,
            )
        except AIServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        now = timezone.now()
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
                    content=result["message"],
                    corrections=result["corrections"],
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
                    content=result["message"],
                    corrections=result["corrections"],
                )
                session.updated_at = now
                session.save(update_fields=("updated_at",))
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
                },
                "assistant_message": {
                    "id": assistant_message.pk,
                    "role": assistant_message.role,
                    "content": assistant_message.content,
                    "corrections": assistant_message.corrections,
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
