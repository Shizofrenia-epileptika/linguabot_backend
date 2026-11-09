from django.urls import path

from .views import PlacementQuestionsView, SubmitPlacementTestView

urlpatterns = [
    path("questions/", PlacementQuestionsView.as_view(), name="placement-questions"),
    path("submit/", SubmitPlacementTestView.as_view(), name="placement-submit"),
]
