"""Management command: synchronise attendance from all biometric devices.

Intended for manual runs and for cron-based deployments where the in-process
APScheduler is disabled (``ENABLE_SCHEDULER=False``)::

    python manage.py sync_attendance
"""
from django.core.management.base import BaseCommand

from services.attendance_sync import sync_all_devices


class Command(BaseCommand):
    help = "Pull attendance punches from every active biometric device."

    def handle(self, *args, **options):
        self.stdout.write("Starting attendance synchronisation...")
        result = sync_all_devices()

        self.stdout.write(self.style.SUCCESS(result.summary()))
        self.stdout.write(
            f"  devices processed : {result.devices_processed}\n"
            f"  devices failed    : {result.devices_failed}\n"
            f"  raw punches seen  : {result.raw_punches_seen}\n"
            f"  new raw logs      : {result.new_raw_logs}\n"
            f"  check-ins created : {result.attendance_created}\n"
            f"  check-outs updated: {result.attendance_updated}\n"
            f"  SMS sent / failed : {result.sms_sent} / {result.sms_failed}"
        )
        if result.unmatched_biometric_ids:
            self.stdout.write(self.style.WARNING(
                "  unmatched biometric ids: "
                + ", ".join(str(x) for x in sorted(result.unmatched_biometric_ids))
            ))
        for error in result.errors:
            self.stdout.write(self.style.ERROR(f"  ! {error}"))
