from django.db import transaction
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.languages.catalog import LANGUAGE_CODES
from modules.progress.models import ProgressEvent

from .models import Exercise, ExerciseAttempt, Scenario
from .serializers import ExerciseSerializer, ScenarioSerializer


class ScenarioListView(APIView):
    def get(self, request):
        scenarios = Scenario.objects.prefetch_related("exercises").all()
        language = request.query_params.get("language")
        if language:
            if language not in LANGUAGE_CODES:
                raise serializers.ValidationError(
                    {"language": "Choose one of: ru, en, it."}
                )
            scenarios = scenarios.filter(language_code=language)
        return Response(ScenarioSerializer(scenarios, many=True).data)


class ExerciseListView(APIView):
    def get(self, request):
        exercises = Exercise.objects.select_related("scenario").all()
        scenario_id = request.query_params.get("scenario")
        if scenario_id:
            if not scenario_id.isdecimal():
                raise serializers.ValidationError(
                    {"scenario": "Scenario must be a positive integer."}
                )
            exercises = exercises.filter(scenario_id=scenario_id)
        return Response(ExerciseSerializer(exercises, many=True).data)


class ExerciseSubmitView(APIView):
    def post(self, request, exercise_id):
        try:
            exercise = Exercise.objects.select_related("scenario").get(pk=exercise_id)
        except Exercise.DoesNotExist as exc:
            raise serializers.ValidationError({"exercise_id": "Exercise not found."}) from exc

        answer = request.data.get("answer")
        if not isinstance(answer, str) or not answer.strip():
            raise serializers.ValidationError({"answer": "A non-empty answer is required."})
        is_correct = answer.strip().casefold() == exercise.correct_answer.strip().casefold()
        with transaction.atomic():
            attempt = ExerciseAttempt.objects.create(
                user_id=request.user.pk,
                exercise=exercise,
                answer=answer.strip(),
                is_correct=is_correct,
            )
            ProgressEvent.objects.create(
                user_id=request.user.pk,
                language_code=exercise.scenario.language_code,
                event_type="exercise",
                reference_id=attempt.pk,
                score=1 if is_correct else 0,
                max_score=1,
            )
        return Response(
            {
                "attempt_id": attempt.pk,
                "is_correct": is_correct,
                "correct_answer": exercise.correct_answer,
            }
        )
