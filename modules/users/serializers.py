from django.contrib.auth.hashers import make_password
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User


class RegistrationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(min_length=10, max_length=128, write_only=True)

    def validate_email(self, value):
        normalized_email = value.strip().lower()
        validate_email(normalized_email)
        if User.objects.filter(email__iexact=normalized_email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return normalized_email

    def create(self, validated_data):
        try:
            with transaction.atomic():
                if User.objects.filter(email__iexact=validated_data["email"]).exists():
                    raise serializers.ValidationError(
                        {"email": "An account with this email already exists."}
                    )
                user = User(
                    email=validated_data["email"],
                    password=make_password(validated_data["password"]),
                )
                user.save(force_insert=True)
        except IntegrityError as exc:
            raise serializers.ValidationError(
                {"email": "An account with this email already exists."}
            ) from exc
        return user


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    username_field = "email"

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = {
            "id": self.user.pk,
            "email": self.user.email,
            "current_lvl": self.user.current_lvl,
        }
        return data

    @classmethod
    def get_token(cls, user):
        token = RefreshToken.for_user(user)
        token["email"] = user.email
        return token


class ProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField()

    class Meta:
        model = User
        fields = ("id", "email", "current_lvl", "created_at")
        read_only_fields = ("id", "current_lvl", "created_at")

    def validate_email(self, value):
        normalized_email = value.strip().lower()
        if User.objects.filter(email__iexact=normalized_email).exclude(
            pk=self.instance.pk
        ).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return normalized_email
