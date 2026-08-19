"""Integration tests - VVP Level 2.

These exercise the collaboration between modules: the sync engine, the
biometric service, the SMS service, the audit trail and the correction
workflow. The physical device is replaced by a stub so the pipeline can be
driven deterministically; every other component is the real one.
"""
import datetime as dt
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from attendance.models import (
    Attendance, AttendanceCorrectionRequest, AttendanceStatus,
    CorrectionStatus, RawBiometricLog, SMSNotification, SMSStatus,
)
from audit.models import AuditAction, AuditLog
from devices.models import BiometricDevice
from faculty.models import Faculty
from services.attendance_sync import compute_absentees, sync_all_devices
from services.exceptions import DeviceConnectionError


def punch(biometric_id, hour, minute, punch_type=0):
    """Build one normalised punch dict as the biometric service would."""
    return {
        "biometric_id": biometric_id,
        "timestamp": timezone.make_aware(dt.datetime(2026, 8, 19, hour, minute)),
        "punch_type": punch_type,
        "status_code": 1,
        "raw": {"uid": biometric_id, "user_id": str(biometric_id)},
    }


@override_settings(TWILIO_ENABLED=False, LATE_THRESHOLD=dt.time(9, 15))
class SyncPipelineTests(TestCase):
    """TC-I-01 .. TC-I-06 : the punch -> attendance -> SMS pipeline."""

    def setUp(self):
        self.device = BiometricDevice.objects.create(
            name="Main Block", ip_address="192.168.1.201", port=4370)
        self.faculty = Faculty.objects.create(
            faculty_id="FAC-1001", title="Dr.", name="Anjali Sharma",
            department="Computer Applications", phone_number="9000000001",
            biometric_id=1001, device=self.device)

    def run_sync_with(self, punches):
        with patch("services.attendance_sync.BiometricService") as mock_service:
            mock_service.return_value.fetch_attendance.return_value = punches
            return sync_all_devices()

    def test_tc_i_01_single_punch_creates_raw_log_and_attendance(self):
        result = self.run_sync_with([punch(1001, 9, 2)])
        self.assertEqual(result.new_raw_logs, 1)
        self.assertEqual(result.attendance_created, 1)
        self.assertEqual(RawBiometricLog.objects.count(), 1)

        record = Attendance.objects.get(faculty=self.faculty)
        self.assertEqual(record.status, AttendanceStatus.PRESENT)
        self.assertEqual(timezone.localtime(record.check_in_time).hour, 9)
        self.assertEqual(record.source_device, self.device)
        self.assertIsNotNone(record.raw_log)

    def test_tc_i_02_resync_is_idempotent(self):
        payload = [punch(1001, 9, 2)]
        self.run_sync_with(payload)
        second = self.run_sync_with(payload)
        self.assertEqual(second.new_raw_logs, 0)
        self.assertEqual(second.attendance_created, 0)
        self.assertEqual(RawBiometricLog.objects.count(), 1)
        self.assertEqual(Attendance.objects.count(), 1)

    def test_tc_i_03_late_punch_is_classified_late(self):
        self.run_sync_with([punch(1001, 9, 40)])
        self.assertEqual(Attendance.objects.get().status, AttendanceStatus.LATE)

    def test_tc_i_04_second_punch_sets_check_out(self):
        result = self.run_sync_with([punch(1001, 9, 2), punch(1001, 17, 5)])
        self.assertEqual(result.attendance_created, 1)
        self.assertEqual(result.attendance_updated, 1)
        record = Attendance.objects.get()
        self.assertEqual(timezone.localtime(record.check_in_time).hour, 9)
        self.assertEqual(timezone.localtime(record.check_out_time).hour, 17)

    def test_tc_i_05_out_of_order_punches_keep_earliest_check_in(self):
        self.run_sync_with([punch(1001, 17, 5), punch(1001, 9, 2)])
        record = Attendance.objects.get()
        self.assertEqual(timezone.localtime(record.check_in_time).hour, 9)
        self.assertEqual(timezone.localtime(record.check_out_time).hour, 17)

    def test_tc_i_06_unknown_biometric_id_keeps_raw_log_only(self):
        result = self.run_sync_with([punch(7777, 9, 2)])
        self.assertEqual(result.new_raw_logs, 1)
        self.assertEqual(result.attendance_created, 0)
        self.assertIn(7777, result.unmatched_biometric_ids)
        self.assertEqual(RawBiometricLog.objects.count(), 1)
        self.assertEqual(Attendance.objects.count(), 0)

    def test_tc_i_07_sms_dispatched_on_first_check_in_only(self):
        self.run_sync_with([punch(1001, 9, 2), punch(1001, 17, 5)])
        self.assertEqual(SMSNotification.objects.count(), 1)
        notification = SMSNotification.objects.get()
        self.assertEqual(notification.status, SMSStatus.SENT)
        self.assertEqual(notification.phone_number, "+919000000001")
        self.assertIn("Anjali Sharma", notification.message)

    def test_tc_i_08_sync_writes_audit_entries(self):
        self.run_sync_with([punch(1001, 9, 2)])
        self.assertTrue(AuditLog.objects.filter(action=AuditAction.SYNC).exists())
        self.assertTrue(AuditLog.objects.filter(action=AuditAction.CREATE,
                                                model_name="Attendance").exists())
        self.assertTrue(AuditLog.objects.filter(action=AuditAction.SMS).exists())

    def test_tc_i_09_offline_device_is_reported_not_fatal(self):
        with patch("services.attendance_sync.BiometricService") as mock_service:
            mock_service.return_value.fetch_attendance.side_effect = \
                DeviceConnectionError("Unable to connect to 192.168.1.201:4370")
            result = sync_all_devices()
        self.assertEqual(result.devices_failed, 1)
        self.assertEqual(result.devices_processed, 0)
        self.assertEqual(len(result.errors), 1)
        self.assertEqual(Attendance.objects.count(), 0)

    def test_tc_i_10_sms_failure_does_not_abort_sync(self):
        with patch("services.attendance_sync.SMSService") as mock_sms:
            mock_sms.return_value.send_attendance_confirmation.side_effect = \
                RuntimeError("gateway timeout")
            with patch("services.attendance_sync.BiometricService") as mock_device:
                mock_device.return_value.fetch_attendance.return_value = \
                    [punch(1001, 9, 2)]
                result = sync_all_devices()
        self.assertEqual(result.attendance_created, 1)
        self.assertEqual(result.sms_failed, 1)
        self.assertEqual(Attendance.objects.count(), 1)


@override_settings(TWILIO_ENABLED=False)
class AbsenteeDerivationTests(TestCase):
    """TC-I-11 : absence is derived on demand, never stored."""

    def setUp(self):
        self.present = Faculty.objects.create(
            faculty_id="FAC-1001", name="Present Person", department="MCA",
            phone_number="9000000001", biometric_id=1001)
        self.absent = Faculty.objects.create(
            faculty_id="FAC-1002", name="Absent Person", department="MCA",
            phone_number="9000000002", biometric_id=1002)
        self.inactive = Faculty.objects.create(
            faculty_id="FAC-1003", name="Retired Person", department="MCA",
            phone_number="9000000003", biometric_id=1003, is_active=False)

    def test_absentees_exclude_present_and_inactive_faculty(self):
        today = timezone.localdate()
        Attendance.objects.create(faculty=self.present, date=today,
                                  check_in_time=timezone.now())
        absentees = list(compute_absentees(today))
        self.assertIn(self.absent, absentees)
        self.assertNotIn(self.present, absentees)
        self.assertNotIn(self.inactive, absentees)


@override_settings(TWILIO_ENABLED=False)
class CorrectionWorkflowTests(TestCase):
    """TC-I-12 .. TC-I-15 : the correction approval workflow."""

    def setUp(self):
        from django.contrib.auth import get_user_model
        user_model = get_user_model()
        self.admin = user_model.objects.create_user(
            "admin1", password="Admin@12345", role="ADMIN")
        self.operator = user_model.objects.create_user(
            "oper1", password="Oper@12345", role="OPERATOR")
        self.faculty = Faculty.objects.create(
            faculty_id="FAC-1001", name="Anjali Sharma", department="MCA",
            phone_number="9000000001", biometric_id=1001)
        self.date = timezone.localdate()

    def raise_request(self, **kw):
        defaults = dict(faculty=self.faculty, date=self.date,
                        requested_status=AttendanceStatus.PRESENT,
                        reason="Device was offline during the morning session.",
                        requested_by=self.operator)
        defaults.update(kw)
        return AttendanceCorrectionRequest.objects.create(**defaults)

    def test_tc_i_12_new_request_starts_pending(self):
        self.assertTrue(self.raise_request().is_pending)

    def test_tc_i_13_approval_creates_missing_attendance(self):
        correction = self.raise_request(requested_check_in=dt.time(9, 5))
        self.client.force_login(self.admin)
        response = self.client.post(
            f"/attendance/corrections/{correction.pk}/review/",
            {"decision": CorrectionStatus.APPROVED, "review_notes": "Verified."})
        self.assertEqual(response.status_code, 302)

        correction.refresh_from_db()
        self.assertEqual(correction.status, CorrectionStatus.APPROVED)
        self.assertEqual(correction.reviewed_by, self.admin)
        self.assertIsNotNone(correction.reviewed_at)

        record = Attendance.objects.get(faculty=self.faculty, date=self.date)
        self.assertTrue(record.is_corrected)
        self.assertEqual(timezone.localtime(record.check_in_time).hour, 9)
        self.assertTrue(AuditLog.objects.filter(action=AuditAction.APPROVE).exists())

    def test_tc_i_14_rejection_leaves_attendance_untouched(self):
        correction = self.raise_request()
        self.client.force_login(self.admin)
        self.client.post(
            f"/attendance/corrections/{correction.pk}/review/",
            {"decision": CorrectionStatus.REJECTED, "review_notes": "Insufficient proof."})
        correction.refresh_from_db()
        self.assertEqual(correction.status, CorrectionStatus.REJECTED)
        self.assertEqual(Attendance.objects.count(), 0)
        self.assertTrue(AuditLog.objects.filter(action=AuditAction.REJECT).exists())

    def test_tc_i_15_correction_never_touches_raw_evidence(self):
        device = BiometricDevice.objects.create(
            name="Main Block", ip_address="192.168.1.201", port=4370)
        raw = RawBiometricLog.objects.create(
            device=device, biometric_id=1001,
            raw_timestamp=timezone.make_aware(dt.datetime(2026, 8, 19, 10, 30)),
            punch_type=0, status_code=1)
        attendance = Attendance.objects.create(
            faculty=self.faculty, date=self.date,
            check_in_time=raw.raw_timestamp, status=AttendanceStatus.LATE,
            raw_log=raw)
        correction = self.raise_request(attendance=attendance,
                                        requested_status=AttendanceStatus.PRESENT,
                                        requested_check_in=dt.time(9, 0))
        self.client.force_login(self.admin)
        self.client.post(
            f"/attendance/corrections/{correction.pk}/review/",
            {"decision": CorrectionStatus.APPROVED, "review_notes": "Approved."})

        attendance.refresh_from_db()
        raw.refresh_from_db()
        self.assertEqual(attendance.status, AttendanceStatus.PRESENT)
        self.assertTrue(attendance.is_corrected)
        # The raw punch is unchanged - 10:30 as the device reported it.
        self.assertEqual(timezone.localtime(raw.raw_timestamp).hour, 10)
        self.assertEqual(timezone.localtime(raw.raw_timestamp).minute, 30)

    def test_tc_i_16_operator_cannot_review(self):
        correction = self.raise_request()
        self.client.force_login(self.operator)
        response = self.client.post(
            f"/attendance/corrections/{correction.pk}/review/",
            {"decision": CorrectionStatus.APPROVED, "review_notes": "Self-approved."})
        self.assertEqual(response.status_code, 403)
        correction.refresh_from_db()
        self.assertEqual(correction.status, CorrectionStatus.PENDING)


class OutOfBandEditAuditTests(TestCase):
    """TC-I-17 : the pre_save safety net catches edits made outside the workflow."""

    def test_direct_edit_is_audited(self):
        faculty = Faculty.objects.create(
            faculty_id="FAC-1001", name="Anjali Sharma", department="MCA",
            phone_number="9000000001", biometric_id=1001)
        record = Attendance.objects.create(
            faculty=faculty, date=timezone.localdate(),
            check_in_time=timezone.now(), status=AttendanceStatus.PRESENT)
        before = AuditLog.objects.filter(action=AuditAction.UPDATE).count()

        record.status = AttendanceStatus.ON_LEAVE
        record.save()

        after = AuditLog.objects.filter(action=AuditAction.UPDATE).count()
        self.assertEqual(after, before + 1)
        entry = AuditLog.objects.filter(action=AuditAction.UPDATE).first()
        self.assertIn("outside the correction workflow", entry.description)
