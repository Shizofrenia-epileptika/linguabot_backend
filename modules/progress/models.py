from django.db import models
from django.utils import timezone


class ProgressEvent(models.Model):
    user_id = models.BigIntegerField()
    language_code = models.CharField(max_length=5)
    event_type = models.CharField(max_length=30)
    reference_id = models.BigIntegerField(null=True, blank=True)
    score = models.PositiveIntegerField(default=0)
    max_score = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-created_at", "-id")

