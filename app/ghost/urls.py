from django.urls import path

from . import views

app_name = "ghost"
urlpatterns = [path("", views.index, name="index")]
