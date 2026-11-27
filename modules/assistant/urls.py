from django.urls import path

from .views import (
    ChatMessageListCreateView,
    ChatSessionListCreateView,
    ChatSessionSummaryView,
)

urlpatterns = [
    path("sessions/", ChatSessionListCreateView.as_view(), name="chat-sessions"),
    path(
        "sessions/<int:session_id>/messages/",
        ChatMessageListCreateView.as_view(),
        name="chat-messages",
    ),
    path(
        "sessions/<int:session_id>/summary/",
        ChatSessionSummaryView.as_view(),
        name="chat-session-summary",
    ),
]
