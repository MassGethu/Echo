from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("<str:dataset_id>/", views.overview, name="overview"),
    path("<str:dataset_id>/inspector/", views.inspector, name="inspector"),
    path("<str:dataset_id>/inspector/<str:unit_id>/", views.inspector, name="unit"),
    path("<str:dataset_id>/map/", views.discovery_map, name="map"),
    path("<str:dataset_id>/cases/<str:case_id>/<str:kind>/", views.decide_case, name="decide_case"),
    path("<str:dataset_id>/evaluation/", views.evaluation, name="evaluation"),
    path("<str:dataset_id>/upload/", views.upload, name="upload"),
    path("<str:dataset_id>/upload/<str:upload_id>/", views.upload_result, name="upload_result"),
    path("<str:dataset_id>/media/strip/<str:unit_id>.png", views.strip, name="strip"),
    path("<str:dataset_id>/media/clip/<str:unit_id>.wav", views.clip, name="clip"),
    path("<str:dataset_id>/media/photo/<str:unit_id>.jpg", views.photo, name="photo"),
    path("<str:dataset_id>/media/thumb/<str:unit_id>", views.thumb, name="thumb"),
]
