from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .serializers import (
    EmailTokenObtainPairSerializer,
    LegacyTokenRefreshSerializer,
    ProfileSerializer,
    RegistrationSerializer,
)


class RegisterView(generics.CreateAPIView):
    permission_classes = (AllowAny,)
    serializer_class = RegistrationSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = EmailTokenObtainPairSerializer.get_token(user)
        return Response(
            {
                "user": {
                    "id": user.pk,
                    "email": user.email,
                    "current_lvl": user.current_lvl,
                },
                "refresh": str(refresh),
                "access": str(refresh.access_token),
            },
            status=status.HTTP_201_CREATED,
        )


class EmailTokenObtainPairView(TokenObtainPairView):
    permission_classes = (AllowAny,)
    serializer_class = EmailTokenObtainPairSerializer


class PublicTokenRefreshView(TokenRefreshView):
    permission_classes = (AllowAny,)
    serializer_class = LegacyTokenRefreshSerializer


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer

    def get_object(self):
        return self.request.user


class UserTestHistoryView(APIView):
    def get(self, request):
        from modules.placement_test.models import LevelTestAttempt

        attempts = LevelTestAttempt.objects.filter(user_id=request.user.pk).order_by(
            "-finished_at", "-id"
        )
        return Response(
            [
                {
                    "id": attempt.pk,
                    "started_at": attempt.started_at,
                    "finished_at": attempt.finished_at,
                    "result_level": attempt.result_level,
                }
                for attempt in attempts
            ]
        )
