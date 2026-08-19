"""
SMS notification service (Twilio version).

Delivers attendance-confirmation messages to faculty members through
Twilio SMS API. Every dispatch attempt -- successful or failed -- is
persisted as an :class:`~attendance.models.SMSNotification` row so the
institution keeps a complete, auditable delivery record.

Design notes
------------
* Twilio REST API is used instead of MSG91.
* Failures are never allowed to break attendance flow.
* When ``TWILIO_ENABLED`` is False, system runs in dry-run mode.
* All attempts are logged + audited for traceability.
"""

import logging
import os

from django.conf import settings
from django.utils import timezone
from twilio.rest import Client

from attendance.models import SMSNotification, SMSStatus
from audit.utils import record_audit
from .exceptions import SMSDeliveryError

logger = logging.getLogger("services")


class SMSService:
    """Sends attendance confirmation SMS messages via Twilio."""

    def __init__(self):
        # Feature toggle (same behavior as MSG91_ENABLED)
        self.enabled = getattr(settings, "TWILIO_ENABLED", True)

        # Twilio credentials (settings → env fallback)
        self.account_sid = getattr(
            settings, "TWILIO_ACCOUNT_SID", os.getenv("TWILIO_ACCOUNT_SID")
        )
        self.auth_token = getattr(
            settings, "TWILIO_AUTH_TOKEN", os.getenv("TWILIO_AUTH_TOKEN")
        )
        self.from_number = getattr(
            settings, "TWILIO_PHONE_NUMBER", os.getenv("TWILIO_PHONE_NUMBER")
        )

        # Country code fallback (India default)
        self.country_code = str(
            getattr(settings, "SMS_DEFAULT_COUNTRY_CODE", "+91")
        ).lstrip("+")

        # Initialize Twilio client if credentials exist
        self.client = None
        if self.account_sid and self.auth_token:
            self.client = Client(self.account_sid, self.auth_token)

    # ---------------------------------------------------------------------
    # PUBLIC API
    # ---------------------------------------------------------------------
    def send_attendance_confirmation(self, faculty, attendance):
        """
        Build and dispatch attendance confirmation SMS.

        Always returns SMSNotification object.
        Never breaks attendance processing.
        """

        phone = self._normalise_msisdn(faculty.phone_number)
        message = self.build_message(faculty, attendance)

        notification = SMSNotification.objects.create(
            attendance=attendance,
            faculty=faculty,
            phone_number=phone,
            message=message,
            status=SMSStatus.PENDING,
        )

        # Dry-run mode (safe for dev/demo)
        if not self.enabled:
            return self._mark_dry_run(notification)

        # Misconfiguration guard
        if not self.client or not self.from_number:
            self._mark_failed(notification, "Twilio not configured properly.")
            raise SMSDeliveryError("SMS gateway not configured.")

        # Dispatch SMS
        try:
            self._dispatch(notification)
        except SMSDeliveryError as exc:
            self._mark_failed(notification, str(exc))

        return notification

    # ---------------------------------------------------------------------
    # MESSAGE BUILDER
    # ---------------------------------------------------------------------
    def build_message(self, faculty, attendance):
        """Compose attendance confirmation SMS text."""
        local_in = timezone.localtime(attendance.check_in_time)
        status_label = attendance.get_status_display()

        return (
            f"Attendance confirmed. {faculty.display_name} marked "
            f"{status_label} at {local_in:%I:%M %p} on {local_in:%d-%b-%Y}. "
            f"- {getattr(settings, 'INSTITUTION_SHORT', 'INSTITUTION')}"
        )

    # ---------------------------------------------------------------------
    # TWILIO DISPATCH
    # ---------------------------------------------------------------------
    def _dispatch(self, notification):
        """Send SMS using Twilio REST API."""

        try:
            msg = self.client.messages.create(
                body=notification.message,
                from_=self.from_number,
                to=notification.phone_number,
            )

        except Exception as exc:
            raise SMSDeliveryError(f"Twilio request failed: {exc}") from exc

        self._mark_sent(
            notification,
            provider_message_id=msg.sid,
            provider_response={
                "status": msg.status,
                "direction": msg.direction,
            },
        )

    # ---------------------------------------------------------------------
    # STATE HANDLERS
    # ---------------------------------------------------------------------
    def _mark_sent(self, notification, *, provider_message_id, provider_response):
        notification.status = SMSStatus.SENT
        notification.provider_message_id = provider_message_id
        notification.provider_response = provider_response
        notification.sent_at = timezone.now()

        notification.save(update_fields=[
            "status",
            "provider_message_id",
            "provider_response",
            "sent_at",
        ])

        record_audit(
            action=record_audit.SMS,
            instance=notification,
            description=f"SMS sent to {notification.phone_number}.",
        )

        logger.info(
            "SMS sent to %s (SID=%s).",
            notification.phone_number,
            provider_message_id,
        )

    def _mark_dry_run(self, notification):
        """Simulate successful send when gateway is disabled."""
        notification.status = SMSStatus.SENT
        notification.provider_message_id = "TWILIO-DRY-RUN"
        notification.provider_response = {
            "mode": "dry-run",
            "note": "TWILIO_ENABLED is False",
        }
        notification.sent_at = timezone.now()

        notification.save(update_fields=[
            "status",
            "provider_message_id",
            "provider_response",
            "sent_at",
        ])

        record_audit(
            action=record_audit.SMS,
            instance=notification,
            description=f"SMS dry-run for {notification.phone_number}.",
        )

        logger.info("SMS dry-run for %s.", notification.phone_number)
        return notification

    def _mark_failed(self, notification, error_message):
        notification.status = SMSStatus.FAILED
        notification.error_message = (error_message or "")[:255]
        notification.save(update_fields=["status", "error_message"])

        logger.error(
            "SMS failed to %s: %s",
            notification.phone_number,
            error_message,
        )

    # ---------------------------------------------------------------------
    # HELPERS
    # ---------------------------------------------------------------------
    def _normalise_msisdn(self, phone_number):
        """
        Convert number into E.164 format.
        Example: 9876543210 → +919876543210
        """
        digits = "".join(ch for ch in str(phone_number) if ch.isdigit())

        if len(digits) == 10:
            digits = f"{self.country_code}{digits}"

        return f"+{digits}" if not digits.startswith("+") else digits