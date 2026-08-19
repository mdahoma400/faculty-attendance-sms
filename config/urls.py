"""Root URL configuration for the Smart Faculty Attendance System."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", include("dashboard.urls")),
    path("accounts/", include("accounts.urls")),
    path("faculty/", include("faculty.urls")),
    path("devices/", include("devices.urls")),
    path("attendance/", include("attendance.urls")),
    path("audit/", include("audit.urls")),
    path("reports/", include("reports.urls")),
    path("api/v1/", include("api.urls")),
]

admin.site.site_header = "Smart Attendance Administration"
admin.site.site_title = "Smart Attendance"
admin.site.index_title = "System Administration"
