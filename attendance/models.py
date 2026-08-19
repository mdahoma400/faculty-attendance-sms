"""Attendance domain models.

Design notes
------------
* :class:`RawBiometricLog` is an **immutable** record of exactly what the
  device reported. It is never edited or deleted by application code.
* :class:`Attendance` is the *derived*, human-meaningful record. It is the
  only attendance object an administrator may correct, and every correction
  flows through an approval workflow and the audit trail.
"""
import hashlib

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel
from devices.models import BiometricDevice
from faculty.models import Faculty


# ===========================================================================
#  Immutable raw biometric log
# ===========================================================================
class RawBiometricLog(models.Model):
    """A single punch exactly as returned by the biometric device.

    These rows form the tamper-evident source of truth for the institution.
    Updates and deletes are blocked at the model level; corrections are made
    on the derived :class:`Attendance` record instead.
    """

    device = models.ForeignKey(
        BiometricDevice, null=True, on_delete=models.SET_NULL,
        related_name="raw_logs",
    )
    biometric_id = models.PositiveIntegerField(
        db_index=True, help_text="Raw numeric user id reported by the device.",
    )
    raw_timestamp = models.DateTimeField(help_text="Punch time as reported by the device.")
    punch_type = models.IntegerField(default=0, help_text="Raw punch code (0=in, 1=out, ...).")
    status_code = models.IntegerField(default=0, help_text="Raw verification/status code.")
    raw_payload = models.JSONField(default=dict, help_text="Full record payload from the SDK.")
    dedup_hash = models.CharField(
        max_length=64, unique=True,
        help_text="SHA-256 of device+user+timestamp+punch; guarantees idempotent sync.",
    )
    immutable_flag = models.BooleanField(default=True, editable=False)
    synced_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-raw_timestamp"]
        verbose_name = "Raw biometric log"
        indexes = [models.Index(fields=["biometric_id", "raw_timestamp"])]

    def __str__(self):
        return f"RAW uid={self.biometric_id} @ {self.raw_timestamp:%Y-%m-%d %H:%M:%S}"

    @staticmethod
    def make_hash(device_id, biometric_id, raw_timestamp, punch_type):
        """Deterministic dedup key for one punch."""
        seed = f"{device_id}|{biometric_id}|{raw_timestamp.isoformat()}|{punch_type}"
        return hashlib.sha256(seed.encode("utf-8")).hexdigest()

    def save(self, *args, **kwargs):
        # Immutability guard: a raw log may be created exactly once.
        if self.pk is not None:
            raise PermissionError(
                "Raw biometric logs are immutable and cannot be modified."
            )
        if not self.dedup_hash:
            self.dedup_hash = self.make_hash(
                self.device_id, self.biometric_id, self.raw_timestamp, self.punch_type
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Raw biometric logs are immutable and cannot be deleted.")


# ===========================================================================
#  Derived attendance record
# ===========================================================================
class AttendanceStatus(models.TextChoices):
    PRESENT = "PRESENT", "Present"
    LATE = "LATE", "Late"
    ABSENT = "ABSENT", "Absent"
    ON_LEAVE = "ON_LEAVE", "On Leave"


class Attendance(TimeStampedModel):
    """One faculty member's attendance for one calendar day."""

    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name="attendances")
    date = models.DateField(db_index=True)
    check_in_time = models.DateTimeField()
    check_out_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=AttendanceStatus.choices,
                              default=AttendanceStatus.PRESENT, db_index=True)
    source_device = models.ForeignKey(
        BiometricDevice, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="attendances",
    )
    raw_log = models.ForeignKey(
        RawBiometricLog, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="attendances",
        help_text="The raw punch that opened this attendance record.",
    )
    is_corrected = models.BooleanField(
        default=False, help_text="True if an approved correction modified this record.",
    )
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-date", "faculty__name"]
        constraints = [
            models.UniqueConstraint(fields=["faculty", "date"], name="unique_faculty_day"),
        ]
        indexes = [models.Index(fields=["date", "status"])]

    def __str__(self):
        return f"{self.faculty.display_name} - {self.date} ({self.get_status_display()})"

    @staticmethod
    def classify(check_in_dt):
        """Classify a check-in datetime as PRESENT or LATE per institution rules."""
        local_time = timezone.localtime(check_in_dt).time()
        if local_time > settings.LATE_THRESHOLD:
            return AttendanceStatus.LATE
        return AttendanceStatus.PRESENT


# ===========================================================================
#  Attendance correction request (admin approval workflow)
# ===========================================================================
class CorrectionStatus(models.TextChoices):
    PENDING = "PENDING", "Pending review"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"


class AttendanceCorrectionRequest(TimeStampedModel):
    """A request to amend a derived attendance record.

    Raw biometric logs are never altered. When a request is approved the
    derived :class:`Attendance` record is updated and an audit entry written;
    the original punch evidence remains intact.
    """

    attendance = models.ForeignKey(
        Attendance, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="correction_requests",
        help_text="Existing record to amend (blank if none exists for the day).",
    )
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE,
                                related_name="correction_requests")
    date = models.DateField()
    requested_status = models.CharField(max_length=10, choices=AttendanceStatus.choices)
    requested_check_in = models.TimeField(
        null=True, blank=True, help_text="Optional corrected check-in time.",
    )
    reason = models.TextField(help_text="Justification for the correction.")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="raised_corrections",
    )
    status = models.CharField(max_length=10, choices=CorrectionStatus.choices,
                              default=CorrectionStatus.PENDING, db_index=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="reviewed_corrections",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Attendance correction request"

    def __str__(self):
        return f"Correction #{self.pk} - {self.faculty.display_name} ({self.get_status_display()})"

    @property
    def is_pending(self):
        return self.status == CorrectionStatus.PENDING


# ===========================================================================
#  SMS notification log
# ===========================================================================
class SMSStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    SENT = "SENT", "Sent"
    FAILED = "FAILED", "Failed"


class SMSNotification(models.Model):
    """Record of every SMS confirmation dispatched to a faculty member."""

    attendance = models.ForeignKey(
        Attendance, null=True, blank=True, on_delete=models.CASCADE,
        related_name="sms_notifications",
    )
    faculty = models.ForeignKey(Faculty, null=True, on_delete=models.SET_NULL,
                                related_name="sms_notifications")
    phone_number = models.CharField(max_length=16)
    message = models.TextField()
    status = models.CharField(max_length=10, choices=SMSStatus.choices,
                              default=SMSStatus.PENDING)
    provider_message_id = models.CharField(max_length=120, blank=True)
    provider_response = models.JSONField(null=True, blank=True)
    error_message = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "SMS notification"

    def __str__(self):
        return f"SMS to {self.phone_number} ({self.get_status_display()})"
