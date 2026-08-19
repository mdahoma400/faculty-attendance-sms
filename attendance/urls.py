"""URL routes for the attendance app."""
from django.urls import path

from . import views

app_name = "attendance"

urlpatterns = [
    path("", views.attendance_list, name="list"),
    path("raw-logs/", views.raw_log_list, name="raw_log_list"),
    path("sync/", views.manual_sync, name="manual_sync"),
    path("corrections/", views.correction_list, name="correction_list"),
    path("corrections/new/", views.correction_create, name="correction_create"),
    path("corrections/<int:pk>/review/", views.correction_review,
         name="correction_review"),
]
