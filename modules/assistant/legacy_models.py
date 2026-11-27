from django.db import models
from django.utils import timezone

from modules.learning.legacy_models import LegacyScenario


class LegacyChatSession(models.Model):
    id = models.BigAutoField(primary_key=True)
    user_id = models.BigIntegerField()
    scenario = models.ForeignKey(
        LegacyScenario,
        db_column="scenario_id",
        null=True,
        blank=True,
        on_delete=models.DO_NOTHING,
        related_name="+",
    )
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "chat_sessions"
        ordering = ("-started_at", "-id")

    @property
    def language_code(self):
        return "en"


class LegacyChatMessage(models.Model):
    id = models.BigAutoField(primary_key=True)
    session = models.ForeignKey(
        LegacyChatSession,
        db_column="session_id",
        on_delete=models.DO_NOTHING,
        related_name="messages",
    )
    role = models.TextField()
    content = models.TextField(db_column="text")
    corrections = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        managed = False
        db_table = "chat_messages"
        ordering = ("created_at", "id")


class LegacyUserError(models.Model):
    id = models.BigAutoField(primary_key=True)
    user_id = models.BigIntegerField()
    origin = models.TextField()
    topic_id = models.BigIntegerField(null=True, blank=True)
    rule_id = models.TextField()
    original = models.TextField()
    corrected = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        managed = False
        db_table = "user_errors"
        ordering = ("created_at", "id")
