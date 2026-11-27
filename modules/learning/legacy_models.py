from django.db import models
from django.utils import timezone


class LegacyScenario(models.Model):
    id = models.BigAutoField(primary_key=True)
    slug = models.TextField()
    title = models.TextField()
    level = models.CharField(max_length=2)
    topic_id = models.BigIntegerField(null=True, blank=True)
    bot_role = models.TextField()
    goal = models.TextField()
    opening_line = models.TextField()
    conversation_topics = models.JSONField()
    end_condition = models.TextField(null=True, blank=True)
    bot_role_ru = models.TextField(null=True, blank=True)
    goal_ru = models.TextField(null=True, blank=True)
    conversation_topics_ru = models.JSONField(null=True, blank=True)
    target_grammar_ru = models.TextField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "scenarios"
        ordering = ("level", "id")


class LegacyExercise(models.Model):
    id = models.BigAutoField(primary_key=True)
    topic_id = models.BigIntegerField()
    level = models.CharField(max_length=2)
    task_type = models.TextField()
    purpose = models.TextField()
    prompt = models.TextField()
    payload = models.JSONField(null=True, blank=True)
    correct_answer = models.JSONField()
    answer_description = models.TextField(null=True, blank=True)
    source_id = models.BigIntegerField(null=True, blank=True)
    origin = models.TextField()
    human_reviewed = models.BooleanField(default=False)

    class Meta:
        managed = False
        db_table = "exercises"
        ordering = ("id",)


class LegacyExerciseAttempt(models.Model):
    id = models.BigAutoField(primary_key=True)
    user_id = models.BigIntegerField()
    exercise_id = models.BigIntegerField()
    answer = models.JSONField(null=True, blank=True)
    is_correct = models.BooleanField()
    response_time_ms = models.IntegerField(null=True, blank=True)
    hints_used = models.IntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        managed = False
        db_table = "exercise_attempts"
