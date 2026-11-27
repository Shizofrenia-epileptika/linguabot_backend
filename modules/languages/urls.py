from django.urls import path

from .views import LanguageListView, UserLanguageView

urlpatterns = [
    path("", LanguageListView.as_view(), name="language-list"),
    path("me/", UserLanguageView.as_view(), name="user-language"),
]
