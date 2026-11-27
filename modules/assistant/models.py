from django.db import models
from django.utils import timezone


class ChatSession(models.Model):
    user_id = models.BigIntegerField()
    language_code = models.CharField(max_length=5)
    scenario = models.ForeignKey(
        "learning.Scenario",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-updated_at", "-id")


class ChatMessage(models.Model):
    ROLE_CHOICES = (("user", "User"), ("assistant", "Assistant"))

    session = models.ForeignKey(
        ChatSession,
        related_name="messages",
        on_delete=models.CASCADE,
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    content = models.TextField()
    corrections = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("created_at", "id")
