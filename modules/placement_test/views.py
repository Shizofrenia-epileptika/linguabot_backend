import json

from django.db import connection, transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import LevelTestItem
from .serializers import TestSubmissionSerializer
from .services import answers_match, calculate_result


class PlacementQuestionsView(APIView):
    def get(self, request):
        items = LevelTestItem.objects.order_by("level", "id")
        return Response(
            [
                {
                    "id": item.pk,
                    "level": item.level,
                    "skill": item.skill,
                    "question_type": item.question_type,
                    "prompt": item.prompt,
                    "options": item.options,
                }
                for item in items
            ]
        )


class SubmitPlacementTestView(APIView):
    def post(self, request):
        serializer = TestSubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        answers = serializer.validated_data["answers"]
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
                answers_match(answer["answer"], by_id[answer["item_id"]].correct_answer),
                answer["response_time_ms"],
            )
            for answer in answers
        ]
        result = calculate_result(
            (item.level, is_correct) for item, _, is_correct, _ in evaluated
        )
        finished_at = timezone.now()
        stored_timestamp = timezone.make_naive(finished_at)

        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO public.level_test_attempts
                        (user_id, started_at, finished_at, result_level)
                    VALUES (%s, %s, %s, %s::cefr_level)
                    RETURNING id
                    """,
                    [
                        request.user.pk,
                        stored_timestamp,
                        stored_timestamp,
                        result["result_level"],
                    ],
                )
                attempt_id = cursor.fetchone()[0]
                cursor.executemany(
                    """
                    INSERT INTO public.level_test_answers
                        (attempt_id, item_id, answer, is_correct, response_time_ms)
                    VALUES (%s, %s, %s::jsonb, %s, %s)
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
                    'UPDATE public."Users" SET current_lvl = %s::cefr_level WHERE id = %s',
                    [result["result_level"], request.user.pk],
                )

        return Response(
            {
                "attempt_id": attempt_id,
                **result,
            },
            status=status.HTTP_201_CREATED,
        )
