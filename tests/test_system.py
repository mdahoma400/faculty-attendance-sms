"""System tests - VVP Level 3.

End-to-end tests driven through the HTTP layer exactly as a browser would:
authentication, role-based access control, the dashboard, the REST API and
the report export pipeline.
"""
import datetime as dt

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from attendance.models import Attendance, AttendanceStatus
from audit.models import AuditAction, AuditLog
from devices.models import BiometricDevice
from faculty.models import Faculty

User = get_user_model()


class BaseSystemTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            "admin", password="Admin@12345", role="ADMIN")
        self.operator = User.objects.create_user(
            "operator", password="Operator@12345", role="OPERATOR")
        self.device = BiometricDevice.objects.create(
            name="Main Block", ip_address="192.168.1.201", port=4370)
        self.faculty = Faculty.objects.create(
            faculty_id="FAC-1001", title="Dr.", name="Anjali Sharma",
            department="Computer Applications", phone_number="9000000001",
            biometric_id=1001, device=self.device)
        self.today = timezone.localdate()


class TCS01AuthenticationTests(BaseSystemTest):
    """TC-S-01 : login, logout and session protection."""

    def test_valid_login_succeeds_and_is_audited(self):
        response = self.client.post("/accounts/login/",
                                    {"username": "admin", "password": "Admin@12345"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(AuditLog.objects.filter(action=AuditAction.LOGIN).exists())

    def test_invalid_password_is_rejected(self):
        response = self.client.post("/accounts/login/",
                                    {"username": "admin", "password": "WrongPass1"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(AuditLog.objects.filter(action=AuditAction.LOGIN).exists())

    def test_logout_is_audited(self):
        self.client.force_login(self.admin)
        self.client.get("/accounts/logout/")
        self.assertTrue(AuditLog.objects.filter(action=AuditAction.LOGOUT).exists())

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class TCS02AccessControlTests(BaseSystemTest):
    """TC-S-02 : role-based access control on privileged routes."""

    ADMIN_ONLY = [
        "/faculty/add/",
        "/devices/add/",
        "/audit/",
    ]

    def test_admin_reaches_privileged_pages(self):
        self.client.force_login(self.admin)
        for url in self.ADMIN_ONLY:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_operator_is_denied_privileged_pages(self):
        self.client.force_login(self.operator)
        for url in self.ADMIN_ONLY:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_operator_reaches_shared_pages(self):
        self.client.force_login(self.operator)
        for url in ["/", "/faculty/", "/devices/", "/attendance/",
                    "/attendance/raw-logs/", "/reports/",
                    "/attendance/corrections/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_operator_cannot_trigger_sync(self):
        self.client.force_login(self.operator)
        self.assertEqual(self.client.post("/attendance/sync/").status_code, 403)


class TCS03DashboardTests(BaseSystemTest):
    """TC-S-03 : dashboard renders correct headline metrics."""

    def test_metrics_reflect_stored_attendance(self):
        Attendance.objects.create(faculty=self.faculty, date=self.today,
                                  check_in_time=timezone.now(),
                                  status=AttendanceStatus.PRESENT)
        self.client.force_login(self.admin)
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        metrics = response.context["metrics"]
        self.assertEqual(metrics["total_faculty"], 1)
        self.assertEqual(metrics["present"], 1)
        self.assertEqual(metrics["absent"], 0)
        self.assertEqual(metrics["attendance_rate"], 100.0)

    def test_absent_faculty_counted_when_no_punch(self):
        self.client.force_login(self.admin)
        metrics = self.client.get("/").context["metrics"]
        self.assertEqual(metrics["present"], 0)
        self.assertEqual(metrics["absent"], 1)


class TCS04ApiTests(BaseSystemTest):
    """TC-S-04 : REST API contract and authorisation."""

    def test_unauthenticated_access_is_denied(self):
        for url in ["/api/v1/dashboard/stats/", "/api/v1/devices/status/",
                    "/api/v1/attendance/recent/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_dashboard_stats_payload(self):
        Attendance.objects.create(faculty=self.faculty, date=self.today,
                                  check_in_time=timezone.now(),
                                  status=AttendanceStatus.PRESENT)
        self.client.force_login(self.operator)
        response = self.client.get("/api/v1/dashboard/stats/")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        for key in ("date", "total_faculty", "present", "late", "absent",
                    "on_leave", "marked", "attendance_rate",
                    "pending_corrections"):
            self.assertIn(key, payload)
        self.assertEqual(payload["present"], 1)
        self.assertEqual(payload["attendance_rate"], 100.0)

    def test_device_status_payload(self):
        self.client.force_login(self.operator)
        payload = self.client.get("/api/v1/devices/status/").json()
        self.assertEqual(payload["summary"]["total"], 1)
        self.assertEqual(payload["devices"][0]["endpoint"], "192.168.1.201:4370")

    def test_recent_attendance_feed(self):
        Attendance.objects.create(faculty=self.faculty, date=self.today,
                                  check_in_time=timezone.now(),
                                  status=AttendanceStatus.PRESENT)
        self.client.force_login(self.operator)
        payload = self.client.get("/api/v1/attendance/recent/").json()
        self.assertEqual(len(payload), 1)
        self.assertEqual(payload[0]["faculty_name"], "Dr. Anjali Sharma")
        self.assertEqual(payload[0]["status"], "PRESENT")

    def test_operator_cannot_trigger_sync_via_api(self):
        self.client.force_login(self.operator)
        response = self.client.post("/api/v1/sync/")
        self.assertEqual(response.status_code, 403)


@override_settings(TWILIO_ENABLED=False)
class TCS05ReportExportTests(BaseSystemTest):
    """TC-S-05 : PDF and Excel report generation and download."""

    def setUp(self):
        super().setUp()
        Attendance.objects.create(
            faculty=self.faculty, date=self.today,
            check_in_time=timezone.make_aware(
                dt.datetime.combine(self.today, dt.time(9, 40))),
            status=AttendanceStatus.LATE)
        self.client.force_login(self.admin)

    def export(self, report_type, output_format):
        return self.client.post("/reports/", {
            "report_type": report_type,
            "report_date": self.today.isoformat(),
            "output_format": output_format,
        })

    def test_daily_pdf_export(self):
        response = self.export("daily", "pdf")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_daily_excel_export(self):
        response = self.export("daily", "excel")
        self.assertEqual(response.status_code, 200)
        self.assertIn("spreadsheetml", response["Content-Type"])
        self.assertTrue(response.content.startswith(b"PK"))

    def test_late_report_export(self):
        self.assertEqual(self.export("late", "pdf").status_code, 200)

    def test_absentee_report_export(self):
        self.assertEqual(self.export("absentee", "excel").status_code, 200)

    def test_export_is_audited(self):
        self.export("daily", "pdf")
        self.assertTrue(AuditLog.objects.filter(action=AuditAction.EXPORT).exists())


class TCS06AuditTrailTests(BaseSystemTest):
    """TC-S-06 : audit trail captures and displays privileged actions."""

    def test_master_data_changes_are_audited(self):
        self.client.force_login(self.admin)
        self.client.post("/faculty/add/", {
            "faculty_id": "FAC-2001", "title": "Mr.", "name": "New Person",
            "department": "MCA", "designation": "Assistant Professor",
            "email": "new@example.edu", "phone_number": "9000000009",
            "biometric_id": 2001, "is_active": "on",
        })
        entry = AuditLog.objects.filter(action=AuditAction.CREATE,
                                        model_name="Faculty").first()
        self.assertIsNotNone(entry)
        self.assertEqual(entry.actor_username, "admin")

    def test_audit_page_filters_by_action(self):
        self.client.force_login(self.admin)
        AuditLog.objects.create(action=AuditAction.SYNC, actor_username="system")
        response = self.client.get("/audit/", {"action": "SYNC"})
        self.assertEqual(response.status_code, 200)
        rows = response.context["page_obj"].object_list
        self.assertTrue(all(row.action == AuditAction.SYNC for row in rows))


class TCS07ValidationTests(BaseSystemTest):
    """TC-S-07 : input validation on master-data forms."""

    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def test_duplicate_biometric_id_is_rejected(self):
        response = self.client.post("/faculty/add/", {
            "faculty_id": "FAC-2002", "title": "Mr.", "name": "Clash",
            "department": "MCA", "phone_number": "9000000008",
            "biometric_id": 1001, "is_active": "on",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Faculty.objects.filter(faculty_id="FAC-2002").exists())

    def test_invalid_phone_number_is_rejected(self):
        response = self.client.post("/faculty/add/", {
            "faculty_id": "FAC-2003", "title": "Mr.", "name": "Bad Phone",
            "department": "MCA", "phone_number": "abc", "biometric_id": 2003,
            "is_active": "on",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Faculty.objects.filter(faculty_id="FAC-2003").exists())

    def test_duplicate_device_endpoint_is_rejected(self):
        response = self.client.post("/devices/add/", {
            "name": "Duplicate", "ip_address": "192.168.1.201", "port": 4370,
            "comm_password": 0, "location": "Block B", "is_active": "on",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(BiometricDevice.objects.count(), 1)
