"""Django admin configuration for attendance models.

The raw biometric log is registered **read-only**: the admin must surface
the tamper-evident evidence trail without ever allowing it to be edited or
deleted, mirroring the model-level immutability guarantees.
"""
from django.contrib import admin

from .models import (
    Attendance, AttendanceCorrectionRequest, RawBiometricLog, SMSNotification,
)


@admin.register(RawBiometricLog)
class RawBiometricLogAdmin(admin.ModelAdmin):
    """Immutable, read-only view of raw device punches."""

    list_display = ("biometric_id", "device", "raw_timestamp",
                    "punch_type", "status_code", "synced_at")
    list_filter = ("device", "punch_type", "synced_at")
    search_fields = ("biometric_id", "dedup_hash")
    date_hierarchy = "raw_timestamp"
    ordering = ("-raw_timestamp",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    """Derived attendance records. Edits here are caught by the audit signal."""

    list_display = ("faculty", "date", "status", "check_in_time",
                    "check_out_time", "is_corrected", "source_device")
    list_filter = ("status", "is_corrected", "date", "source_device")
    search_fields = ("faculty__name", "faculty__faculty_id")
    date_hierarchy = "date"
    autocomplete_fields = ("faculty",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(AttendanceCorrectionRequest)
class AttendanceCorrectionRequestAdmin(admin.ModelAdmin):
    """Correction-request workflow records."""

    list_display = ("id", "faculty", "date", "requested_status",
                    "status", "requested_by", "reviewed_by", "reviewed_at")
    list_filter = ("status", "requested_status", "date")
    search_fields = ("faculty__name", "faculty__faculty_id", "reason")
    readonly_fields = ("created_at", "updated_at", "reviewed_at")


@admin.register(SMSNotification)
class SMSNotificationAdmin(admin.ModelAdmin):
    """Delivery log for attendance-confirmation messages."""

    list_display = ("phone_number", "faculty", "status",
                    "provider_message_id", "created_at", "sent_at")
    list_filter = ("status", "created_at")
    search_fields = ("phone_number", "faculty__name", "provider_message_id")
    readonly_fields = ("created_at", "sent_at", "provider_response")

    def has_add_permission(self, request):
        return False
