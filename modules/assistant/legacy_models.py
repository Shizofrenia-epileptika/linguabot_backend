from django.db import models
from django.utils import timezone


class LegacyChatSession(models.Model):
    id = models.BigAutoField(primary_key=True)
    user_id = models.BigIntegerField()
    scenario_id = models.BigIntegerField(null=True, blank=True)
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "chat_sessions"
        ordering = ("-started_at", "-id")


class LegacyChatMessage(models.Model):
    id = models.BigAutoField(primary_key=True)
    session_id = models.BigIntegerField()
    role = models.TextField()
    content = models.TextField(db_column="text")
    corrections = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        managed = False
        db_table = "chat_messages"
        ordering = ("created_at", "id")
