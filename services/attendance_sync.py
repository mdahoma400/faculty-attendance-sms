"""Attendance synchronisation engine.

This module is the heart of the system. It pulls raw punches from each
biometric device, stores them as immutable :class:`RawBiometricLog` rows and
derives the human-meaningful :class:`Attendance` records, dispatching an SMS
confirmation the moment a faculty member's check-in is first recorded.

Pipeline (per device)
---------------------
1. ``BiometricService.fetch_attendance()`` -> normalised punch dicts.
2. For each punch, ``get_or_create`` a ``RawBiometricLog`` keyed on its
   SHA-256 ``dedup_hash``. Re-syncing the same device is therefore fully
   idempotent -- a punch is never counted twice.
3. *Newly stored* raw logs are translated into attendance:
   * the first punch of a faculty member's day opens an ``Attendance`` row
     with ``check_in_time`` + a PRESENT / LATE classification, and triggers
     an SMS confirmation;
   * later punches the same day extend ``check_out_time``.
4. A single ``SYNC`` audit entry summarises the run.

Every derived write happens inside ``audit_bypass()`` so the safety-net
signal does not double-log alongside our explicit, descriptive audit entry,
and inside ``transaction.atomic()`` so a mid-run failure cannot leave a
half-written record.
"""
import logging

from django.db import transaction
from django.utils import timezone

from attendance.models import (
    Attendance, AttendanceStatus, RawBiometricLog,
)
from attendance.signals import audit_bypass
from audit.utils import record_audit
from devices.models import BiometricDevice
from faculty.models import Faculty
from .biometric_service import BiometricService
from .exceptions import DeviceConnectionError, DeviceSyncError
from .sms_service import SMSService

logger = logging.getLogger("attendance")


class SyncResult:
    """Mutable tally describing the outcome of a synchronisation run."""

    def __init__(self):
        self.devices_processed = 0
        self.devices_failed = 0
        self.raw_punches_seen = 0
        self.new_raw_logs = 0
        self.attendance_created = 0
        self.attendance_updated = 0
        self.sms_sent = 0
        self.sms_failed = 0
        self.unmatched_biometric_ids = set()
        self.errors = []

    def as_dict(self):
        data = dict(self.__dict__)
        data["unmatched_biometric_ids"] = sorted(self.unmatched_biometric_ids)
        return data

    def summary(self):
        return (
            f"{self.devices_processed} device(s) synced, "
            f"{self.new_raw_logs} new punch(es), "
            f"{self.attendance_created} check-in(s), "
            f"{self.attendance_updated} check-out update(s), "
            f"{self.sms_sent} SMS sent."
        )


def sync_device(device, result, sms_service):
    """Synchronise a single device into the supplied :class:`SyncResult`."""
    service = BiometricService(device)
    punches = service.fetch_attendance()
    result.raw_punches_seen += len(punches)

    # Order punches chronologically so the earliest one of a day opens the
    # attendance record and later ones correctly extend the checkout time.
    for punch in sorted(punches, key=lambda p: p["timestamp"]):
        _ingest_punch(device, punch, result, sms_service)

    device.mark_synced()


def _ingest_punch(device, punch, result, sms_service):
    """Persist one raw punch and fold it into the derived attendance record."""
    dedup_hash = RawBiometricLog.make_hash(
        device.id, punch["biometric_id"], punch["timestamp"], punch["punch_type"],
    )

    with transaction.atomic():
        raw_log, created = _get_or_create_raw_log(device, punch, dedup_hash)
        if not created:
            return  # already processed in an earlier sync -- idempotent

        result.new_raw_logs += 1

        faculty = Faculty.objects.filter(
            biometric_id=punch["biometric_id"], is_active=True,
        ).first()
        if faculty is None:
            # Punch belongs to an unknown / inactive enrolment. The raw log is
            # still kept (tamper-evident record) but no attendance is derived.
            result.unmatched_biometric_ids.add(punch["biometric_id"])
            logger.warning("No active faculty for biometric id %s (raw log #%s kept).",
                           punch["biometric_id"], raw_log.pk)
            return

        outcome = _apply_to_attendance(faculty, device, raw_log, punch)

    # SMS is dispatched *after* the transaction commits so a slow gateway
    # never holds a database transaction open.
    if outcome == "created":
        result.attendance_created += 1
        _send_confirmation(faculty, outcome_attendance(faculty, punch),
                           result, sms_service)
    elif outcome == "updated":
        result.attendance_updated += 1


def _get_or_create_raw_log(device, punch, dedup_hash):
    """Idempotently store the immutable raw punch."""
    existing = RawBiometricLog.objects.filter(dedup_hash=dedup_hash).first()
    if existing is not None:
        return existing, False
    raw_log = RawBiometricLog(
        device=device,
        biometric_id=punch["biometric_id"],
        raw_timestamp=punch["timestamp"],
        punch_type=punch["punch_type"],
        status_code=punch["status_code"],
        raw_payload=punch.get("raw", {}),
        dedup_hash=dedup_hash,
    )
    raw_log.save()
    return raw_log, True


def _apply_to_attendance(faculty, device, raw_log, punch):
    """Create or extend the faculty member's attendance for the punch day.

    Returns ``"created"``, ``"updated"`` or ``"noop"``.
    """
    punch_dt = punch["timestamp"]
    punch_date = timezone.localtime(punch_dt).date()

    with audit_bypass():
        attendance = Attendance.objects.filter(
            faculty=faculty, date=punch_date,
        ).first()

        if attendance is None:
            status = Attendance.classify(punch_dt)
            attendance = Attendance.objects.create(
                faculty=faculty,
                date=punch_date,
                check_in_time=punch_dt,
                status=status,
                source_device=device,
                raw_log=raw_log,
            )
            record_audit(
                action=record_audit.CREATE, instance=attendance,
                new={"status": status, "check_in_time": str(punch_dt)},
                description=(
                    f"Check-in recorded for {faculty.display_name} on "
                    f"{punch_date} ({attendance.get_status_display()}) "
                    f"via device '{device.name}'."
                ),
            )
            return "created"

        # An attendance row already exists. Earliest punch wins for check-in;
        # any later punch advances the check-out time.
        changed = False
        if punch_dt < attendance.check_in_time:
            attendance.check_in_time = punch_dt
            attendance.status = Attendance.classify(punch_dt)
            changed = True
        elif (attendance.check_out_time is None
              or punch_dt > attendance.check_out_time):
            attendance.check_out_time = punch_dt
            changed = True

        if changed:
            attendance.save(update_fields=[
                "check_in_time", "check_out_time", "status", "updated_at",
            ])
            record_audit(
                action=record_audit.UPDATE, instance=attendance,
                description=(
                    f"Check-out time updated for {faculty.display_name} "
                    f"on {punch_date} via device '{device.name}'."
                ),
            )
            return "updated"
        return "noop"


def outcome_attendance(faculty, punch):
    """Re-fetch the attendance row for a punch (used for the SMS payload)."""
    punch_date = timezone.localtime(punch["timestamp"]).date()
    return Attendance.objects.filter(faculty=faculty, date=punch_date).first()


def _send_confirmation(faculty, attendance, result, sms_service):
    """Dispatch an SMS confirmation, tallying success / failure."""
    if attendance is None:
        return
    try:
        notification = sms_service.send_attendance_confirmation(faculty, attendance)
        if notification and notification.status == "SENT":
            result.sms_sent += 1
        else:
            result.sms_failed += 1
    except Exception as exc:  # an SMS failure must never abort the sync
        result.sms_failed += 1
        result.errors.append(f"SMS to {faculty.display_name}: {exc}")
        logger.exception("SMS confirmation failed for %s.", faculty.display_name)


def sync_all_devices():
    """Synchronise every active device. Entry point for scheduler & CLI.

    Returns a :class:`SyncResult`. Individual device failures are captured on
    the result; the run continues so one offline terminal cannot block the
    rest of the institution.
    """
    result = SyncResult()
    sms_service = SMSService()
    devices = BiometricDevice.objects.filter(is_active=True)

    if not devices.exists():
        logger.info("Attendance sync skipped: no active devices configured.")
        return result

    for device in devices:
        try:
            sync_device(device, result, sms_service)
            result.devices_processed += 1
        except DeviceConnectionError as exc:
            result.devices_failed += 1
            result.errors.append(f"{device.name}: {exc}")
            logger.warning("Device '%s' unreachable during sync: %s", device.name, exc)
        except Exception as exc:
            result.devices_failed += 1
            result.errors.append(f"{device.name}: {exc}")
            logger.exception("Unexpected error syncing device '%s'.", device.name)

    record_audit(
        action=record_audit.SYNC,
        model_name="Attendance",
        description=f"Attendance synchronisation run complete - {result.summary()}",
        new=result.as_dict(),
    )
    logger.info("Attendance sync finished: %s", result.summary())
    return result


def compute_absentees(target_date):
    """Return active faculty with no attendance record on ``target_date``.

    Absence is intentionally *derived on demand* rather than stored: a
    faculty member is absent precisely when no punch produced an attendance
    row for the day, so this stays correct even as late syncs arrive.
    """
    present_ids = Attendance.objects.filter(
        date=target_date,
    ).exclude(
        status=AttendanceStatus.ABSENT,
    ).values_list("faculty_id", flat=True)
    return Faculty.objects.filter(is_active=True).exclude(id__in=present_ids)


def run_sync():
    """Thin wrapper used by the scheduler so it can be referenced by name."""
    try:
        return sync_all_devices()
    except Exception as exc:  # pragma: no cover - defensive guard for the job
        logger.exception("Scheduled attendance sync crashed.")
        raise DeviceSyncError(str(exc)) from exc
