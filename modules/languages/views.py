from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .catalog import LANGUAGES, LANGUAGE_CODES
from .models import UserLanguage


class LanguageListView(APIView):
    permission_classes = (AllowAny,)

    def get(self, request):
        return Response(LANGUAGES)


class UserLanguageView(APIView):
    def get(self, request):
        selection = UserLanguage.objects.filter(user_id=request.user.pk).first()
        return Response(
            {"language": selection.language_code if selection else None}
        )

    def put(self, request):
        language_code = request.data.get("language")
        if not isinstance(language_code, str) or language_code not in LANGUAGE_CODES:
            raise serializers.ValidationError(
                {"language": "Choose one of: ru, en, it."}
            )
        selection, _ = UserLanguage.objects.update_or_create(
            user_id=request.user.pk,
            defaults={"language_code": language_code, "updated_at": timezone.now()},
        )
        return Response({"language": selection.language_code})
