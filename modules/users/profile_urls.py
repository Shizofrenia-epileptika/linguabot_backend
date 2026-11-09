from django.urls import path

from .views import MeView, UserTestHistoryView

urlpatterns = [
    path("me/", MeView.as_view(), name="me"),
    path("me/placement-test-attempts/", UserTestHistoryView.as_view(), name="user-test-history"),
]
