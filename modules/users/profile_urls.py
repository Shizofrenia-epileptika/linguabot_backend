from django.urls import path

from modules.languages.views import UserLanguageView

from .views import MeView, UserTestHistoryView

urlpatterns = [
    path("me/", MeView.as_view(), name="me"),
    path("me/placement-test-attempts/", UserTestHistoryView.as_view(), name="user-test-history"),
    path("me/language/", UserLanguageView.as_view(), name="user-language"),
]
