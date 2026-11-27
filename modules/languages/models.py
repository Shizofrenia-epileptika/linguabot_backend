from django.db import models
from django.utils import timezone


class UserLanguage(models.Model):
    user_id = models.BigIntegerField()
    language_code = models.CharField(max_length=5)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("user_id",),
                name="unique_language_per_user",
            )
        ]

