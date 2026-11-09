from django.urls import include, path

urlpatterns = [
    path("api/auth/", include("modules.users.urls")),
    path("api/users/", include("modules.users.profile_urls")),
    path("api/placement-test/", include("modules.placement_test.urls")),
]
