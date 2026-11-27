from django.urls import path

from .views import ExerciseListView, ExerciseSubmitView, ScenarioListView

urlpatterns = [
    path("scenarios/", ScenarioListView.as_view(), name="scenario-list"),
    path("exercises/", ExerciseListView.as_view(), name="exercise-list"),
    path(
        "exercises/<int:exercise_id>/submit/",
        ExerciseSubmitView.as_view(),
        name="exercise-submit",
    ),
]
