from django.urls import path

from .views import (
    AgentActionApproveView,
    AgentActionCreateView,
    AgentActionRejectView,
    AgentChatView,
    AgentStreamView,
)

urlpatterns = [
    path("chat/", AgentChatView.as_view(), name="assistant-chat"),
    path("stream/", AgentStreamView.as_view(), name="assistant-stream"),
    path("actions/", AgentActionCreateView.as_view(), name="assistant-action-create"),
    path(
        "actions/<int:pk>/approve/",
        AgentActionApproveView.as_view(),
        name="assistant-action-approve",
    ),
    path(
        "actions/<int:pk>/reject/",
        AgentActionRejectView.as_view(),
        name="assistant-action-reject",
    ),
]
