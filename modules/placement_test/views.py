import json
from typing import Any, cast

from django.db import connection, transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.progress.models import ProgressEvent

from .models import LevelTestItem
from .serializers import TestSubmissionSerializer
from .services import answers_match, calculate_result


class PlacementQuestionsView(APIView):
    def get(self, request):
        items = list(LevelTestItem.objects.order_by("level", "id"))
        return Response(
            [
                {
                    "id": item.pk,
                    "level": item.level,
                    "skill": item.skill,
                    "question_type": item.question_type,
                    "context": item.context,
                    "prompt": item.prompt,
                    "options": item.options or [],
                }
                for item in items
            ]
        )


class SubmitPlacementTestView(APIView):
    def post(self, request):
        serializer = TestSubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated_data = serializer.validated_data
        if validated_data is None:
            raise ValidationError({"answers": "This field is required."})
        answers = cast(dict[str, Any], validated_data).get("answers")
        if not isinstance(answers, list):
            raise ValidationError({"answers": "A list of answers is required."})
        item_ids = [answer["item_id"] for answer in answers]
        items = list(LevelTestItem.objects.filter(id__in=item_ids))

        if len(items) != len(item_ids):
            raise ValidationError({"answers": "One or more question IDs are invalid."})

        by_id = {item.pk: item for item in items}
        if set(by_id) != set(item_ids):
            raise ValidationError({"answers": "Each question may be answered only once."})
        if len(items) != LevelTestItem.objects.count():
            raise ValidationError({"answers": "Submit an answer for every test question."})

        evaluated = [
            (
                by_id[answer["item_id"]],
                answer["answer"],
                answers_match(
                    answer["answer"],
                    by_id[answer["item_id"]].correct_answer,
                    by_id[answer["item_id"]].options,
                ),
                answer["response_time_ms"],
            )
            for answer in answers
        ]
        result = calculate_result(
            ((item.level, is_correct) for item, _, is_correct, _ in evaluated),
            levels=tuple(
                level for level in ("A1", "A2", "B1", "B2", "C1", "C2")
                if any(item.level == level for item, _, _, _ in evaluated)
            ),
        )
        finished_at = timezone.now()

        with transaction.atomic():
            with connection.cursor() as cursor:
                level_placeholder = "%s::cefr_level" if connection.vendor == "postgresql" else "%s"
                json_placeholder = "%s::jsonb" if connection.vendor == "postgresql" else "%s"
                schema_prefix = "public." if connection.vendor == "postgresql" else ""
                cursor.execute(
                    f"""
                    INSERT INTO {schema_prefix}level_test_attempts
                        (user_id, started_at, finished_at, result_level)
                    VALUES (%s, %s, %s, {level_placeholder})
                    RETURNING id
                    """,
                    [
                        request.user.pk,
                        finished_at,
                        finished_at,
                        result["result_level"],
                    ],
                )
                attempt_id = cursor.fetchone()[0]
                cursor.execute(
                    f"UPDATE {schema_prefix}level_test_attempts SET score = %s WHERE id = %s",
                    [result["correct"], attempt_id],
                )
                cursor.executemany(
                    f"""
                    INSERT INTO {schema_prefix}level_test_answers
                        (attempt_id, item_id, answer, is_correct, response_time_ms)
                    VALUES (%s, %s, {json_placeholder}, %s, %s)
                    """,
                    [
                        (
                            attempt_id,
                            item.pk,
                            json.dumps(submitted_answer),
                            is_correct,
                            response_time_ms,
                        )
                        for item, submitted_answer, is_correct, response_time_ms in evaluated
                    ],
                )
                cursor.execute(
                    f"UPDATE {schema_prefix}users SET current_lvl = {level_placeholder} WHERE id = %s",
                    [result["result_level"], request.user.pk],
                )
            ProgressEvent.objects.create(
                user_id=request.user.pk,
                language_code="en",
                event_type="placement_test",
                reference_id=attempt_id,
                score=result["correct"],
                max_score=result["total"],
            )

        return Response(
            {
                "attempt_id": attempt_id,
                **result,
            },
            status=status.HTTP_201_CREATED,
        )
