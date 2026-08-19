from django.contrib import admin

from .models import Faculty


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ("faculty_id", "display_name", "department", "biometric_id",
                    "device", "is_active")
    list_filter = ("department", "is_active", "device")
    search_fields = ("faculty_id", "name", "email", "biometric_id")
    readonly_fields = ("created_at", "updated_at")
