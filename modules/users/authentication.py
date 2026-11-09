from django.contrib.auth.hashers import check_password, make_password
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.settings import api_settings

from .models import User

DUMMY_PASSWORD_HASH = make_password("not-a-real-password")


class EmailBackend:
    def authenticate(self, request, username=None, password=None, email=None):
        identifier = email or username
        if not identifier or not password:
            return None

        try:
            user = User.objects.get(email__iexact=identifier.strip())
        except User.DoesNotExist:
            check_password(password, DUMMY_PASSWORD_HASH)
            return None

        if check_password(password, user.password):
            return user
        return None

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None


class LegacyJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user_id = validated_token.get(api_settings.USER_ID_CLAIM)
        if user_id is None:
            raise AuthenticationFailed("Token does not contain a user identifier.")

        try:
            return User.objects.get(**{api_settings.USER_ID_FIELD: user_id})
        except User.DoesNotExist as exc:
            raise AuthenticationFailed("User no longer exists.") from exc
