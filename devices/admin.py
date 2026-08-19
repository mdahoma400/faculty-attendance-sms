from django.contrib import admin

from .models import BiometricDevice


@admin.register(BiometricDevice)
class BiometricDeviceAdmin(admin.ModelAdmin):
    list_display = ("name", "endpoint", "location", "is_active", "last_status", "last_sync_at")
    list_filter = ("is_active", "last_status")
    search_fields = ("name", "ip_address", "serial_number")
    readonly_fields = ("last_status", "last_status_message", "last_status_checked_at",
                       "last_sync_at", "firmware_version", "device_users",
                       "created_at", "updated_at")
