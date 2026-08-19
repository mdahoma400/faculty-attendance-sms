"""Models describing the institution's biometric attendance hardware."""
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel


class DeviceStatus(models.TextChoices):
    ONLINE = "ONLINE", "Online"
    OFFLINE = "OFFLINE", "Offline"
    UNKNOWN = "UNKNOWN", "Unknown"


class BiometricDevice(TimeStampedModel):
    """A physical ZKTeco-family biometric terminal reachable over the LAN.

    The system communicates with each device over TCP/IP (default port 4370)
    using the ``pyzk`` SDK wrapper. Health, reachability and last-sync state
    are tracked here so the dashboard can surface device availability.
    """

    name = models.CharField(max_length=120, help_text="Friendly label, e.g. 'Main Block Entrance'.")
    ip_address = models.GenericIPAddressField(protocol="IPv4",
                                              help_text="LAN IP of the device, e.g. 192.168.1.201.")
    port = models.PositiveIntegerField(default=4370, help_text="TCP/IP service port (ZKTeco default 4370).")
    comm_password = models.PositiveIntegerField(
        default=0, help_text="Device communication key (0 if not configured)."
    )
    serial_number = models.CharField(max_length=120, blank=True)
    location = models.CharField(max_length=150, blank=True)
    is_active = models.BooleanField(default=True, help_text="Inactive devices are skipped by the scheduler.")

    # --- Runtime / health state (updated by the device service) -----------
    last_status = models.CharField(max_length=10, choices=DeviceStatus.choices,
                                   default=DeviceStatus.UNKNOWN)
    last_status_message = models.CharField(max_length=255, blank=True)
    last_status_checked_at = models.DateTimeField(null=True, blank=True)
    last_sync_at = models.DateTimeField(null=True, blank=True)
    firmware_version = models.CharField(max_length=60, blank=True)
    device_users = models.PositiveIntegerField(default=0,
                                               help_text="User count last read from the device.")

    class Meta:
        ordering = ["name"]
        verbose_name = "Biometric device"
        constraints = [
            models.UniqueConstraint(fields=["ip_address", "port"], name="unique_device_endpoint"),
        ]

    def __str__(self):
        return f"{self.name} ({self.endpoint})"

    @property
    def endpoint(self):
        """``ip:port`` string used for connection and display."""
        return f"{self.ip_address}:{self.port}"

    @property
    def is_online(self):
        return self.last_status == DeviceStatus.ONLINE

    def mark_status(self, status, message="", *, firmware="", users=None, save=True):
        """Record the outcome of a connection / health check."""
        self.last_status = status
        self.last_status_message = (message or "")[:255]
        self.last_status_checked_at = timezone.now()
        if firmware:
            self.firmware_version = firmware
        if users is not None:
            self.device_users = users
        if save:
            self.save(update_fields=[
                "last_status", "last_status_message", "last_status_checked_at",
                "firmware_version", "device_users", "updated_at",
            ])

    def mark_synced(self, save=True):
        """Stamp the device with the time of a successful attendance pull."""
        self.last_sync_at = timezone.now()
        if save:
            self.save(update_fields=["last_sync_at", "updated_at"])
