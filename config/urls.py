from django.conf import settings
from django.urls import include, path
from django.views.generic import TemplateView

from .views import HealthView

urlpatterns = [
    path("api/auth/", include("modules.users.urls")),
    path("api/users/", include("modules.users.profile_urls")),
    path("api/placement-test/", include("modules.placement_test.urls")),
    path("api/v1/auth/", include("modules.users.urls")),
    path("api/v1/users/", include("modules.users.profile_urls")),
    path("api/v1/placement-test/", include("modules.placement_test.urls")),
    path("api/v1/languages/", include("modules.languages.urls")),
    path("api/v1/learning/", include("modules.learning.urls")),
    path("api/v1/", include("modules.learning.urls")),
    path("api/v1/chat/", include("modules.assistant.urls")),
    path("api/v1/progress/", include("modules.progress.urls")),
    path("api/v1/health/", HealthView.as_view(), name="health"),
]

if settings.DEMO_MODE:
    urlpatterns.append(
        path("", TemplateView.as_view(template_name="demo/index.html"), name="demo")
    )
