"""Views for attendance monitoring and the correction-approval workflow."""
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import admin_required
from audit.utils import record_audit
from faculty.models import Faculty
from .forms import AttendanceCorrectionRequestForm, CorrectionReviewForm
from .models import (
    Attendance, AttendanceCorrectionRequest, AttendanceStatus,
    CorrectionStatus, RawBiometricLog,
)
from .signals import audit_bypass

logger = logging.getLogger("attendance")


# ===========================================================================
#  Attendance log
# ===========================================================================
@login_required
def attendance_list(request):
    """Filterable, paginated list of derived attendance records."""
    records = Attendance.objects.select_related("faculty", "source_device")

    selected_date = request.GET.get("date", "").strip()
    status = request.GET.get("status", "").strip()
    faculty_id = request.GET.get("faculty", "").strip()

    if selected_date:
        records = records.filter(date=selected_date)
    if status:
        records = records.filter(status=status)
    if faculty_id:
        records = records.filter(faculty_id=faculty_id)

    page = Paginator(records, 20).get_page(request.GET.get("page"))
    context = {
        "page_obj": page,
        "status_choices": AttendanceStatus.choices,
        "faculty_list": Faculty.objects.filter(is_active=True),
        "selected_date": selected_date,
        "selected_status": status,
        "selected_faculty": faculty_id,
        "active_nav": "attendance",
    }
    return render(request, "attendance/list.html", context)


@login_required
def raw_log_list(request):
    """Read-only view of the immutable raw biometric punch log."""
    logs = RawBiometricLog.objects.select_related("device")
    biometric_id = request.GET.get("biometric_id", "").strip()
    if biometric_id.isdigit():
        logs = logs.filter(biometric_id=int(biometric_id))
    page = Paginator(logs, 25).get_page(request.GET.get("page"))
    return render(request, "attendance/raw_log_list.html", {
        "page_obj": page, "biometric_id": biometric_id,
        "active_nav": "attendance",
    })


# ===========================================================================
#  Manual synchronisation
# ===========================================================================
@login_required
@admin_required
def manual_sync(request):
    """Trigger an on-demand synchronisation of all active devices."""
    if request.method != "POST":
        return redirect("attendance:list")

    from services.attendance_sync import sync_all_devices
    result = sync_all_devices()

    if result.devices_failed and not result.devices_processed:
        messages.error(request, f"Sync failed for all devices. {result.summary()}")
    elif result.devices_failed:
        messages.warning(
            request,
            f"Sync completed with {result.devices_failed} device error(s). "
            f"{result.summary()}",
        )
    else:
        messages.success(request, f"Sync complete. {result.summary()}")
    return redirect("attendance:list")


# ===========================================================================
#  Correction-request workflow
# ===========================================================================
@login_required
def correction_list(request):
    """List correction requests, newest first, optionally filtered by status."""
    requests_qs = AttendanceCorrectionRequest.objects.select_related(
        "faculty", "requested_by", "reviewed_by", "attendance",
    )
    status = request.GET.get("status", "").strip()
    if status:
        requests_qs = requests_qs.filter(status=status)
    page = Paginator(requests_qs, 15).get_page(request.GET.get("page"))
    return render(request, "attendance/correction_list.html", {
        "page_obj": page,
        "status_choices": CorrectionStatus.choices,
        "selected_status": status,
        "active_nav": "attendance",
    })


@login_required
def correction_create(request):
    """Raise a new attendance correction request."""
    form = AttendanceCorrectionRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        correction = form.save(commit=False)
        correction.requested_by = request.user
        # Link to an existing attendance row for that faculty/day if present.
        correction.attendance = Attendance.objects.filter(
            faculty=correction.faculty, date=correction.date,
        ).first()
        correction.save()
        record_audit(
            request, action=record_audit.CREATE, instance=correction,
            new={
                "faculty": correction.faculty.display_name,
                "date": str(correction.date),
                "requested_status": correction.requested_status,
            },
            description=(
                f"Correction request raised for "
                f"{correction.faculty.display_name} on {correction.date}."
            ),
        )
        messages.success(request, "Correction request submitted for review.")
        return redirect("attendance:correction_list")
    return render(request, "attendance/correction_form.html", {
        "form": form, "title": "Raise Correction Request",
        "active_nav": "attendance",
    })


@login_required
@admin_required
def correction_review(request, pk):
    """Approve or reject a pending correction request.

    On approval the derived :class:`Attendance` record is created or updated
    inside ``audit_bypass()`` (so the change is logged once, with full
    context, rather than twice). The raw punch evidence is never modified.
    """
    correction = get_object_or_404(
        AttendanceCorrectionRequest.objects.select_related("faculty", "attendance"),
        pk=pk,
    )
    if not correction.is_pending:
        messages.info(request, "This request has already been reviewed.")
        return redirect("attendance:correction_list")

    form = CorrectionReviewForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        decision = form.cleaned_data["decision"]
        notes = form.cleaned_data["review_notes"]

        if decision == CorrectionStatus.APPROVED:
            _apply_correction(request, correction, notes)
        else:
            _reject_correction(request, correction, notes)
        return redirect("attendance:correction_list")

    return render(request, "attendance/correction_review.html", {
        "form": form, "correction": correction, "active_nav": "attendance",
    })


@transaction.atomic
def _apply_correction(request, correction, notes):
    """Apply an approved correction to the derived attendance record."""
    with audit_bypass():
        attendance = correction.attendance
        check_in = correction.requested_check_in

        if attendance is None:
            # No record existed for the day -- create one from the request.
            check_in_dt = _combine(correction.date, check_in)
            attendance = Attendance.objects.create(
                faculty=correction.faculty,
                date=correction.date,
                check_in_time=check_in_dt,
                status=correction.requested_status,
                is_corrected=True,
                remarks=f"Created via approved correction #{correction.pk}.",
            )
        else:
            old = {"status": attendance.status,
                   "check_in_time": str(attendance.check_in_time)}
            attendance.status = correction.requested_status
            if check_in:
                attendance.check_in_time = _combine(correction.date, check_in)
            attendance.is_corrected = True
            attendance.remarks = f"Amended via approved correction #{correction.pk}."
            attendance.save(update_fields=[
                "status", "check_in_time", "is_corrected", "remarks", "updated_at",
            ])

        correction.attendance = attendance
        correction.status = CorrectionStatus.APPROVED
        correction.reviewed_by = request.user
        correction.reviewed_at = timezone.now()
        correction.review_notes = notes
        correction.save(update_fields=[
            "attendance", "status", "reviewed_by", "reviewed_at", "review_notes",
        ])

    record_audit(
        request, action=record_audit.APPROVE, instance=correction,
        new={"status": attendance.status,
             "check_in_time": str(attendance.check_in_time)},
        description=(
            f"Correction #{correction.pk} approved: "
            f"{correction.faculty.display_name} on {correction.date} set to "
            f"{attendance.get_status_display()}."
        ),
    )
    messages.success(request, "Correction approved and attendance updated.")


def _reject_correction(request, correction, notes):
    """Mark a correction request as rejected."""
    correction.status = CorrectionStatus.REJECTED
    correction.reviewed_by = request.user
    correction.reviewed_at = timezone.now()
    correction.review_notes = notes
    correction.save(update_fields=[
        "status", "reviewed_by", "reviewed_at", "review_notes",
    ])
    record_audit(
        request, action=record_audit.REJECT, instance=correction,
        description=(
            f"Correction #{correction.pk} rejected for "
            f"{correction.faculty.display_name} on {correction.date}."
        ),
    )
    messages.info(request, "Correction request rejected.")


def _combine(day, time_value):
    """Combine a date and an optional time into an aware datetime."""
    from datetime import datetime, time as time_cls
    naive = datetime.combine(day, time_value or time_cls(9, 0))
    return timezone.make_aware(naive, timezone.get_current_timezone())
