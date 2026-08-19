"""Dashboard view -- the institution's at-a-glance attendance snapshot."""
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import render
from django.utils import timezone

from attendance.models import (
    Attendance, AttendanceCorrectionRequest, AttendanceStatus, CorrectionStatus,
)
from devices.models import BiometricDevice, DeviceStatus
from faculty.models import Faculty
from services.attendance_sync import compute_absentees


@login_required
def home(request):
    """Render today's headline metrics, device health and recent activity."""
    today = timezone.localdate()

    total_faculty = Faculty.objects.filter(is_active=True).count()

    today_qs = Attendance.objects.filter(date=today)
    status_counts = {
        row["status"]: row["count"]
        for row in today_qs.values("status").annotate(count=Count("id"))
    }
    present = status_counts.get(AttendanceStatus.PRESENT, 0)
    late = status_counts.get(AttendanceStatus.LATE, 0)
    on_leave = status_counts.get(AttendanceStatus.ON_LEAVE, 0)
    marked = present + late + on_leave
    absent = max(compute_absentees(today).count(), 0)

    attendance_rate = round((marked / total_faculty) * 100, 1) if total_faculty else 0.0

    devices = BiometricDevice.objects.all()
    device_summary = {
        "total": devices.count(),
        "online": devices.filter(last_status=DeviceStatus.ONLINE).count(),
        "offline": devices.filter(last_status=DeviceStatus.OFFLINE).count(),
        "unknown": devices.filter(last_status=DeviceStatus.UNKNOWN).count(),
    }

    context = {
        "active_nav": "dashboard",
        "today": today,
        "metrics": {
            "total_faculty": total_faculty,
            "present": present,
            "late": late,
            "absent": absent,
            "on_leave": on_leave,
            "marked": marked,
            "attendance_rate": attendance_rate,
        },
        "device_summary": device_summary,
        "devices": devices[:6],
        "recent_attendance": (
            today_qs.select_related("faculty", "source_device")
            .order_by("-check_in_time")[:8]
        ),
        "pending_corrections": AttendanceCorrectionRequest.objects.filter(
            status=CorrectionStatus.PENDING,
        ).count(),
        # Simple status distribution feeding the dashboard chart.
        "status_distribution": {
            "Present": present,
            "Late": late,
            "Absent": absent,
            "On Leave": on_leave,
        },
    }
    return render(request, "dashboard/dashboard.html", context)
