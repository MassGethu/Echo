from django.urls import path

from . import views

app_name = "ghost"
urlpatterns = [
    path("", views.index, name="index"),
    path("species/", views.species, name="species"),
    path("sites/<str:site_id>/", views.site, name="site"),
    path("plan/", views.plan, name="plan"),
    path("quality/", views.quality, name="quality"),
]
