from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .catalog import LANGUAGES


class LanguageListView(APIView):
    permission_classes = (AllowAny,)

    def get(self, _request):
        return Response(LANGUAGES)


class UserLanguageView(APIView):
    def get(self, _request):
        return Response({"language": "en"})

    def put(self, request):
        language_code = request.data.get("language")
        if language_code != "en":
            raise serializers.ValidationError(
                {"language": "Only English is currently supported."}
            )
        return Response({"language": "en"})
