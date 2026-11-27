from rest_framework import serializers

from .models import Exercise, Scenario


class ExerciseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Exercise
        fields = ("id", "skill", "prompt", "options")


class ScenarioSerializer(serializers.ModelSerializer):
    exercises = ExerciseSerializer(many=True, read_only=True)

    class Meta:
        model = Scenario
        fields = ("id", "language_code", "level", "title", "description", "exercises")
