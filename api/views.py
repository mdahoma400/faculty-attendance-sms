"""REST API endpoints powering the live dashboard.

All endpoints require an authenticated session (configured globally in
``REST_FRAMEWORK``). They are intentionally read-only except for the sync
trigger, which is restricted to administrators and writes a ``SYNC`` audit
entry through the underlying service layer.
"""
from django.db.models import Count
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status as http_status

from attendance.models import (
    Attendance, AttendanceCorrectionRequest, AttendanceStatus, CorrectionStatus,
)
from devices.models import BiometricDevice, DeviceStatus
from faculty.models import Faculty
from services.attendance_sync import compute_absentees, sync_all_devices
from .serializers import DeviceStatusSerializer, RecentAttendanceSerializer


@api_view(["GET"])
def dashboard_stats(request):
    """Return today's headline attendance metrics as JSON."""
    today = timezone.localdate()
    total_faculty = Faculty.objects.filter(is_active=True).count()

    counts = {
        row["status"]: row["count"]
        for row in Attendance.objects.filter(date=today)
        .values("status").annotate(count=Count("id"))
    }
    present = counts.get(AttendanceStatus.PRESENT, 0)
    late = counts.get(AttendanceStatus.LATE, 0)
    on_leave = counts.get(AttendanceStatus.ON_LEAVE, 0)
    marked = present + late + on_leave
    absent = compute_absentees(today).count()

    return Response({
        "date": today,
        "total_faculty": total_faculty,
        "present": present,
        "late": late,
        "absent": absent,
        "on_leave": on_leave,
        "marked": marked,
        "attendance_rate": (
            round((marked / total_faculty) * 100, 1) if total_faculty else 0.0
        ),
        "pending_corrections": AttendanceCorrectionRequest.objects.filter(
            status=CorrectionStatus.PENDING,
        ).count(),
    })


@api_view(["GET"])
def device_status(request):
    """Return the health state of every registered device."""
    devices = BiometricDevice.objects.all()
    summary = {
        "total": devices.count(),
        "online": devices.filter(last_status=DeviceStatus.ONLINE).count(),
        "offline": devices.filter(last_status=DeviceStatus.OFFLINE).count(),
        "unknown": devices.filter(last_status=DeviceStatus.UNKNOWN).count(),
    }
    return Response({
        "summary": summary,
        "devices": DeviceStatusSerializer(devices, many=True).data,
    })


@api_view(["GET"])
def recent_attendance(request):
    """Return the most recent attendance check-ins."""
    try:
        limit = min(int(request.GET.get("limit", 10)), 50)
    except (TypeError, ValueError):
        limit = 10
    records = (
        Attendance.objects.select_related("faculty", "source_device")
        .order_by("-check_in_time")[:limit]
    )
    return Response(RecentAttendanceSerializer(records, many=True).data)


@api_view(["POST"])
def trigger_sync(request):
    """Run an on-demand synchronisation of all active devices.

    Administrator-only. Delegates to :func:`sync_all_devices`, which writes
    the ``SYNC`` audit entry and dispatches SMS confirmations.
    """
    user = request.user
    if not (user.is_superuser or getattr(user, "is_admin", False)):
        return Response(
            {"detail": "Administrator privileges are required to trigger a sync."},
            status=http_status.HTTP_403_FORBIDDEN,
        )

    result = sync_all_devices()
    return Response({
        "detail": result.summary(),
        "result": result.as_dict(),
    })
