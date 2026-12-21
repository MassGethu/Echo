from django.urls import include, path

urlpatterns = [
    path("ghost/", include("ghost.urls")),  # before explorer, whose first segment is a dataset id
    path("", include("explorer.urls")),
]
