"""Unit tests - VVP Level 1.

Each test exercises a single function, model method or business rule in
isolation, with no dependency on the biometric device or the SMS gateway.
"""
import datetime as dt
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from attendance.models import (
    Attendance, AttendanceStatus, RawBiometricLog,
)
from audit.models import AuditAction, AuditLog
from audit.utils import build_changes
from devices.models import BiometricDevice, DeviceStatus
from faculty.models import Faculty
from services.sms_service import SMSService


def make_device(**kw):
    defaults = dict(name="Main Block", ip_address="192.168.1.201", port=4370)
    defaults.update(kw)
    return BiometricDevice.objects.create(**defaults)


def make_faculty(**kw):
    defaults = dict(faculty_id="FAC-9001", title="Dr.", name="Test Faculty",
                    department="Computer Applications", phone_number="9000000001",
                    biometric_id=9001)
    defaults.update(kw)
    return Faculty.objects.create(**defaults)


class TCU01DedupHashTests(TestCase):
    """TC-U-01 : SHA-256 dedup key is deterministic and collision-free."""

    def test_same_inputs_produce_same_hash(self):
        ts = timezone.now()
        first = RawBiometricLog.make_hash(1, 1001, ts, 0)
        second = RawBiometricLog.make_hash(1, 1001, ts, 0)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 64)

    def test_different_inputs_produce_different_hash(self):
        ts = timezone.now()
        base = RawBiometricLog.make_hash(1, 1001, ts, 0)
        self.assertNotEqual(base, RawBiometricLog.make_hash(2, 1001, ts, 0))
        self.assertNotEqual(base, RawBiometricLog.make_hash(1, 1002, ts, 0))
        self.assertNotEqual(base, RawBiometricLog.make_hash(1, 1001, ts, 1))
        self.assertNotEqual(
            base,
            RawBiometricLog.make_hash(1, 1001, ts + dt.timedelta(seconds=1), 0),
        )


class TCU02ImmutabilityTests(TestCase):
    """TC-U-02 / TC-U-03 : raw logs are write-once; audit rows undeletable."""

    def setUp(self):
        self.device = make_device()
        self.log = RawBiometricLog.objects.create(
            device=self.device, biometric_id=9001,
            raw_timestamp=timezone.now(), punch_type=0, status_code=0,
        )

    def test_update_of_raw_log_is_blocked(self):
        self.log.biometric_id = 9999
        with self.assertRaises(PermissionError):
            self.log.save()

    def test_delete_of_raw_log_is_blocked(self):
        with self.assertRaises(PermissionError):
            self.log.delete()

    def test_raw_log_survives_the_blocked_operations(self):
        self.assertEqual(RawBiometricLog.objects.count(), 1)
        self.assertEqual(RawBiometricLog.objects.first().biometric_id, 9001)

    def test_audit_entry_delete_is_blocked(self):
        entry = AuditLog.objects.create(action=AuditAction.LOGIN,
                                        actor_username="tester")
        with self.assertRaises(PermissionError):
            entry.delete()


class TCU04ClassificationTests(TestCase):
    """TC-U-04 : check-in classified PRESENT / LATE against the threshold."""

    @override_settings(LATE_THRESHOLD=dt.time(9, 15))
    def test_before_threshold_is_present(self):
        moment = timezone.make_aware(dt.datetime(2026, 8, 19, 9, 0))
        self.assertEqual(Attendance.classify(moment), AttendanceStatus.PRESENT)

    @override_settings(LATE_THRESHOLD=dt.time(9, 15))
    def test_exactly_on_threshold_is_present(self):
        moment = timezone.make_aware(dt.datetime(2026, 8, 19, 9, 15))
        self.assertEqual(Attendance.classify(moment), AttendanceStatus.PRESENT)

    @override_settings(LATE_THRESHOLD=dt.time(9, 15))
    def test_after_threshold_is_late(self):
        moment = timezone.make_aware(dt.datetime(2026, 8, 19, 9, 16))
        self.assertEqual(Attendance.classify(moment), AttendanceStatus.LATE)


class TCU05UniqueDayTests(TestCase):
    """TC-U-05 : one attendance row per faculty per calendar day."""

    def test_duplicate_faculty_day_is_rejected(self):
        from django.db import IntegrityError
        faculty = make_faculty()
        today = timezone.localdate()
        Attendance.objects.create(faculty=faculty, date=today,
                                  check_in_time=timezone.now())
        with self.assertRaises(IntegrityError):
            Attendance.objects.create(faculty=faculty, date=today,
                                      check_in_time=timezone.now())


class TCU06PhoneNormalisationTests(TestCase):
    """TC-U-06 : MSISDN normalised to E.164 before dispatch."""

    def setUp(self):
        with patch("services.sms_service.Client"):
            self.service = SMSService()

    def test_ten_digit_number_gains_country_code(self):
        self.assertEqual(self.service._normalise_msisdn("9876543210"),
                         "+919876543210")

    def test_already_prefixed_number_is_preserved(self):
        self.assertEqual(self.service._normalise_msisdn("+919876543210"),
                         "+919876543210")

    def test_formatting_characters_are_stripped(self):
        self.assertEqual(self.service._normalise_msisdn("98765-43210"),
                         "+919876543210")


class TCU07MessageBuilderTests(TestCase):
    """TC-U-07 : SMS body carries name, status, time and institution tag."""

    @override_settings(INSTITUTION_SHORT="TJC")
    def test_message_contains_required_fields(self):
        faculty = make_faculty()
        attendance = Attendance.objects.create(
            faculty=faculty, date=timezone.localdate(),
            check_in_time=timezone.make_aware(dt.datetime(2026, 8, 19, 9, 2)),
            status=AttendanceStatus.PRESENT,
        )
        with patch("services.sms_service.Client"):
            body = SMSService().build_message(faculty, attendance)
        self.assertIn("Dr. Test Faculty", body)
        self.assertIn("Present", body)
        self.assertIn("09:02 AM", body)
        self.assertIn("19-Aug-2026", body)
        self.assertIn("TJC", body)


class TCU08AuditDiffTests(TestCase):
    """TC-U-08 : field-level diff reports only changed fields."""

    def test_only_changed_fields_appear(self):
        diff = build_changes({"status": "PRESENT", "remarks": ""},
                             {"status": "LATE", "remarks": ""})
        self.assertEqual(diff, {"status": {"old": "PRESENT", "new": "LATE"}})

    def test_identical_dicts_produce_empty_diff(self):
        self.assertEqual(build_changes({"a": 1}, {"a": 1}), {})


class TCU09DeviceStateTests(TestCase):
    """TC-U-09 : device health state transitions are persisted."""

    def test_mark_status_records_outcome(self):
        device = make_device()
        self.assertEqual(device.last_status, DeviceStatus.UNKNOWN)
        device.mark_status(DeviceStatus.ONLINE, "Reachable.",
                           firmware="Ver 6.60", users=12)
        device.refresh_from_db()
        self.assertEqual(device.last_status, DeviceStatus.ONLINE)
        self.assertEqual(device.firmware_version, "Ver 6.60")
        self.assertEqual(device.device_users, 12)
        self.assertIsNotNone(device.last_status_checked_at)
        self.assertTrue(device.is_online)

    def test_endpoint_property(self):
        self.assertEqual(make_device().endpoint, "192.168.1.201:4370")


class TCU10RoleTests(TestCase):
    """TC-U-10 : role predicates on the custom user model."""

    def test_admin_and_operator_predicates(self):
        from django.contrib.auth import get_user_model
        user_model = get_user_model()
        admin = user_model.objects.create_user("a1", password="Admin@12345",
                                               role="ADMIN")
        operator = user_model.objects.create_user("o1", password="Oper@12345",
                                                  role="OPERATOR")
        self.assertTrue(admin.is_admin)
        self.assertFalse(admin.is_operator)
        self.assertTrue(operator.is_operator)
        self.assertFalse(operator.is_admin)
