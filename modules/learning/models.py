from django.db import models
from django.utils import timezone


class Scenario(models.Model):
    language_code = models.CharField(max_length=5)
    level = models.CharField(max_length=2)
    title = models.CharField(max_length=160)
    description = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("language_code", "level", "id")


class Exercise(models.Model):
    scenario = models.ForeignKey(
        Scenario,
        related_name="exercises",
        on_delete=models.CASCADE,
    )
    skill = models.CharField(max_length=40)
    prompt = models.TextField()
    options = models.JSONField(default=list)
    correct_answer = models.TextField()


class ExerciseAttempt(models.Model):
    user_id = models.BigIntegerField()
    exercise = models.ForeignKey(
        Exercise,
        related_name="attempts",
        on_delete=models.CASCADE,
    )
    answer = models.TextField()
    is_correct = models.BooleanField()
    created_at = models.DateTimeField(default=timezone.now)
