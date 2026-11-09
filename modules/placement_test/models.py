from django.db import models


class DataSource(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.TextField()
    license_name = models.TextField(null=True, blank=True)
    retrieved_date = models.DateField()

    class Meta:
        managed = False
        db_table = "data_sources"


class LevelTestItem(models.Model):
    id = models.BigAutoField(primary_key=True)
    level = models.CharField(max_length=2)
    skill = models.TextField()
    question_type = models.TextField()
    prompt = models.TextField()
    options = models.JSONField()
    correct_answer = models.JSONField()
    source_id = models.BigIntegerField()
    origin = models.TextField()

    class Meta:
        managed = False
        db_table = "level_test_items"


class LevelTestAttempt(models.Model):
    id = models.BigAutoField(primary_key=True)
    user_id = models.BigIntegerField()
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField()
    result_level = models.CharField(max_length=2)

    class Meta:
        managed = False
        db_table = "level_test_attempts"


class LevelTestAnswer(models.Model):
    pk = models.CompositePrimaryKey("attempt_id", "item_id")
    attempt_id = models.BigIntegerField()
    item_id = models.BigIntegerField()
    answer = models.JSONField()
    is_correct = models.BooleanField()
    response_time_ms = models.IntegerField()

    class Meta:
        managed = False
        db_table = "level_test_answers"
