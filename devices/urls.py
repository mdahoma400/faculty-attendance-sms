from django.urls import path

from . import views

app_name = "devices"

urlpatterns = [
    path("", views.device_list, name="list"),
    path("add/", views.device_create, name="create"),
    path("<int:pk>/edit/", views.device_update, name="update"),
    path("<int:pk>/delete/", views.device_delete, name="delete"),
    path("<int:pk>/test/", views.device_test, name="test"),
]
