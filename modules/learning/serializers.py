from rest_framework import serializers

from .models import Exercise, Scenario


class ExerciseSerializer(serializers.ModelSerializer):
    scenario_id = serializers.IntegerField(read_only=True)
    level = serializers.CharField(source="scenario.level", read_only=True)
    task_type = serializers.SerializerMethodField()
    purpose = serializers.SerializerMethodField()

    class Meta:
        model = Exercise
        fields = (
            "id",
            "scenario_id",
            "level",
            "skill",
            "task_type",
            "purpose",
            "prompt",
            "options",
        )

    def get_task_type(self, exercise):
        return "choice" if exercise.options else "gap_fill"

    def get_purpose(self, exercise):
        return "practice"


class ScenarioSerializer(serializers.ModelSerializer):
    exercises = ExerciseSerializer(many=True, read_only=True)

    class Meta:
        model = Scenario
        fields = ("id", "language_code", "level", "title", "description", "exercises")
