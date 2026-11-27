from django.db import models


class DataSource(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.TextField()
    url = models.TextField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "data_sources"


class LevelTestItem(models.Model):
    id = models.BigAutoField(primary_key=True)
    level = models.CharField(max_length=2)
    skill = models.TextField()
    question_type = models.TextField()
    context = models.TextField(null=True, blank=True)
    prompt = models.TextField()
    options = models.JSONField()
    correct_answer = models.JSONField()
    source_id = models.BigIntegerField(null=True, blank=True)
    origin = models.TextField()
    human_reviewed = models.BooleanField(default=False)

    class Meta:
        managed = False
        db_table = "level_test_items"


class LevelTestAttempt(models.Model):
    id = models.BigAutoField(primary_key=True)
    user_id = models.BigIntegerField()
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True, blank=True)
    result_level = models.CharField(max_length=2, null=True, blank=True)
    score = models.IntegerField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "level_test_attempts"


class LevelTestAnswer(models.Model):
    pk = models.CompositePrimaryKey("attempt_id", "item_id")
    attempt_id = models.BigIntegerField()
    item_id = models.BigIntegerField()
    answer = models.JSONField(null=True, blank=True)
    is_correct = models.BooleanField()
    response_time_ms = models.IntegerField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "level_test_answers"
