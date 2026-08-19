"""URL routes for the REST API (version 1)."""
from django.urls import path

from . import views

app_name = "api"

urlpatterns = [
    path("dashboard/stats/", views.dashboard_stats, name="dashboard_stats"),
    path("devices/status/", views.device_status, name="device_status"),
    path("attendance/recent/", views.recent_attendance, name="recent_attendance"),
    path("sync/", views.trigger_sync, name="trigger_sync"),
]
