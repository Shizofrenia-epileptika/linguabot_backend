from django.db import connection, transaction
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.progress.models import ProgressEvent

from .legacy_models import LegacyExercise, LegacyExerciseAttempt, LegacyScenario
from .models import Exercise, ExerciseAttempt, Scenario
from .serializers import ExerciseSerializer, ScenarioSerializer
from modules.placement_test.services import answers_match


def _legacy_exercise_options(exercise):
    payload = exercise.payload or {}
    if not isinstance(payload, dict):
        return []
    options = payload.get("options", payload.get("words", []))
    return options if isinstance(options, list) else []


def _exercise_representation(exercise, *, legacy):
    result = {
        "id": exercise.pk,
        "skill": exercise.task_type if legacy else exercise.skill,
        "task_type": exercise.task_type if legacy else exercise.skill,
        "prompt": exercise.prompt,
        "options": (
            _legacy_exercise_options(exercise)
            if legacy
            else exercise.options
        ),
    }
    if legacy:
        result.update(
            {
                "topic_id": exercise.topic_id,
                "level": exercise.level,
                "purpose": exercise.purpose,
            }
        )
    else:
        result.update(
            {
                "scenario_id": exercise.scenario_id,
                "level": exercise.scenario.level,
                "purpose": "practice",
            }
        )
    return result


class ScenarioListView(APIView):
    def get(self, request):
        if connection.vendor == "postgresql":
            language = request.query_params.get("language")
            if language and language != "en":
                raise serializers.ValidationError(
                    {"language": "Only English is currently supported."}
                )
            scenarios = LegacyScenario.objects.all()
            return Response(
                [
                    {
                        "id": scenario.pk,
                        "slug": scenario.slug,
                        "topic_id": scenario.topic_id,
                        "language_code": "en",
                        "level": scenario.level,
                        "title": scenario.title,
                        "description": scenario.goal,
                        "goal": scenario.goal,
                        "bot_role": scenario.bot_role,
                        "opening_line": scenario.opening_line,
                        "target_grammar": scenario.target_grammar_ru,
                        "conversation_topics": scenario.conversation_topics,
                        "exercises": [
                            _exercise_representation(exercise, legacy=True)
                            for exercise in LegacyExercise.objects.filter(
                                topic_id=scenario.topic_id
                            )
                        ],
                    }
                    for scenario in scenarios
                ]
            )

        scenarios = Scenario.objects.prefetch_related("exercises").filter(
            language_code="en"
        )
        language = request.query_params.get("language")
        if language and language != "en":
            raise serializers.ValidationError(
                {"language": "Only English is currently supported."}
            )
        return Response(ScenarioSerializer(scenarios, many=True).data)


class ExerciseListView(APIView):
    def get(self, request):
        if connection.vendor == "postgresql":
            exercises = LegacyExercise.objects.all()
            scenario_id = request.query_params.get("scenario")
            if scenario_id:
                if not scenario_id.isdecimal():
                    raise serializers.ValidationError(
                        {"scenario": "Scenario must be a positive integer."}
                    )
                try:
                    scenario = LegacyScenario.objects.get(pk=int(scenario_id))
                except LegacyScenario.DoesNotExist as exc:
                    raise serializers.ValidationError(
                        {"scenario": "Scenario not found."}
                    ) from exc
                exercises = exercises.filter(topic_id=scenario.topic_id)
            return Response(
                [
                    _exercise_representation(exercise, legacy=True)
                    for exercise in exercises
                ]
            )

        exercises = Exercise.objects.select_related("scenario").all()
        exercises = exercises.filter(scenario__language_code="en")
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
        if connection.vendor == "postgresql":
            try:
                exercise = LegacyExercise.objects.get(pk=exercise_id)
            except LegacyExercise.DoesNotExist as exc:
                raise serializers.ValidationError(
                    {"exercise_id": "Exercise not found."}
                ) from exc
            answer = request.data.get("answer")
            if answer is None:
                raise serializers.ValidationError({"answer": "An answer is required."})
            options = _legacy_exercise_options(exercise)
            is_correct = answers_match(answer, exercise.correct_answer, options)
            with transaction.atomic():
                attempt = LegacyExerciseAttempt.objects.create(
                    user_id=request.user.pk,
                    exercise_id=exercise.pk,
                    answer=answer,
                    is_correct=is_correct,
                )
                ProgressEvent.objects.create(
                    user_id=request.user.pk,
                    language_code="en",
                    event_type="exercise",
                    reference_id=attempt.pk,
                    score=1 if is_correct else 0,
                    max_score=1,
                )
            correct_answer = exercise.correct_answer
            if isinstance(correct_answer, int) and not isinstance(correct_answer, bool):
                correct_answer = (
                    options[correct_answer]
                    if 0 <= correct_answer < len(options)
                    else correct_answer
                )
            elif isinstance(correct_answer, list):
                correct_answer = ", ".join(str(item) for item in correct_answer)
            return Response(
                {
                    "attempt_id": attempt.pk,
                    "is_correct": is_correct,
                    "correct_answer": correct_answer,
                    "explanation": exercise.answer_description,
                }
            )

        try:
            exercise = Exercise.objects.select_related("scenario").get(pk=exercise_id)
        except Exercise.DoesNotExist as exc:
            raise serializers.ValidationError({"exercise_id": "Exercise not found."}) from exc

        answer = request.data.get("answer")
        if answer is None or (isinstance(answer, str) and not answer.strip()):
            raise serializers.ValidationError({"answer": "A non-empty answer is required."})
        is_correct = answers_match(answer, exercise.correct_answer, exercise.options)
        with transaction.atomic():
            attempt = ExerciseAttempt.objects.create(
                user_id=request.user.pk,
                exercise=exercise,
                answer=str(answer).strip() if isinstance(answer, str) else answer,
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
