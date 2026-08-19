"""Serializers for the read-only dashboard API."""
from rest_framework import serializers

from attendance.models import Attendance
from devices.models import BiometricDevice


class DeviceStatusSerializer(serializers.ModelSerializer):
    """Compact device-health representation for the live dashboard."""

    endpoint = serializers.CharField(read_only=True)
    is_online = serializers.BooleanField(read_only=True)

    class Meta:
        model = BiometricDevice
        fields = [
            "id", "name", "endpoint", "location", "last_status",
            "is_online", "last_status_message", "last_status_checked_at",
            "last_sync_at", "firmware_version", "device_users",
        ]


class RecentAttendanceSerializer(serializers.ModelSerializer):
    """Recent check-in feed item."""

    faculty_name = serializers.CharField(source="faculty.display_name",
                                         read_only=True)
    faculty_id = serializers.CharField(source="faculty.faculty_id",
                                       read_only=True)
    department = serializers.CharField(source="faculty.department",
                                       read_only=True)
    status_display = serializers.CharField(source="get_status_display",
                                           read_only=True)
    device = serializers.CharField(source="source_device.name",
                                   read_only=True, default=None)

    class Meta:
        model = Attendance
        fields = [
            "id", "faculty_id", "faculty_name", "department", "date",
            "status", "status_display", "check_in_time", "check_out_time",
            "is_corrected", "device",
        ]
