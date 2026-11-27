from django.db.models import Count, Sum
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.languages.models import UserLanguage
from modules.users.models import User

from .models import ProgressEvent


class ProgressView(APIView):
    def get(self, request):
        events = ProgressEvent.objects.filter(user_id=request.user.pk)
        totals = events.aggregate(
            completed=Count("id"),
            score=Sum("score"),
            max_score=Sum("max_score"),
        )
        by_language = list(
            events.values("language_code")
            .annotate(
                completed=Count("id"),
                score=Sum("score"),
                max_score=Sum("max_score"),
            )
            .order_by("language_code")
        )
        preference = UserLanguage.objects.filter(user_id=request.user.pk).first()
        user = User.objects.only("current_lvl").get(pk=request.user.pk)
        return Response(
            {
                "current_level": user.current_lvl,
                "selected_language": preference.language_code if preference else None,
                "completed_activities": totals["completed"] or 0,
                "score": totals["score"] or 0,
                "max_score": totals["max_score"] or 0,
                "by_language": by_language,
            }
        )
