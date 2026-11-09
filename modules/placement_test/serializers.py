from rest_framework import serializers


class AnswerSubmissionSerializer(serializers.Serializer):
    item_id = serializers.IntegerField(min_value=1)
    answer = serializers.JSONField()
    response_time_ms = serializers.IntegerField(
        min_value=0,
        max_value=2_147_483_647,
        required=False,
        default=0,
    )


class TestSubmissionSerializer(serializers.Serializer):
    answers = serializers.ListField(
        child=AnswerSubmissionSerializer(),
        allow_empty=False,
    )

    def validate_answers(self, answers):
        item_ids = [answer["item_id"] for answer in answers]
        if len(item_ids) != len(set(item_ids)):
            raise serializers.ValidationError("Each question may be answered only once.")
        return answers
