"""Biometric device integration service.

Wraps the ``pyzk`` SDK to communicate with ZKTeco-family terminals
(validated against the **ZKTeco K40**) over LAN / TCP-IP, default port 4370.

Responsibilities
----------------
* Establish and tear down device connections with retry + back-off.
* Read device metadata (firmware, enrolled user count) for health checks.
* Pull raw attendance punches and normalise them for the sync layer.

The SDK import is performed lazily and defensively so the Django project
still boots on a workstation where ``pyzk`` (or libpcap) is unavailable;
in that situation device operations raise :class:`DeviceConnectionError`.
"""
import logging
import time
from contextlib import contextmanager

from django.conf import settings
from django.utils import timezone

from devices.models import DeviceStatus
from .exceptions import DeviceConnectionError

logger = logging.getLogger("services")

# --- Lazy / defensive SDK import ------------------------------------------
try:
    from zk import ZK

    PYZK_AVAILABLE = True
except Exception as _import_error:  # pragma: no cover - environment dependent
    ZK = None
    PYZK_AVAILABLE = False
    logger.warning("pyzk SDK not importable: %s", _import_error)


class BiometricService:
    """High-level client for a single :class:`~devices.models.BiometricDevice`.

    Example
    -------
    >>> service = BiometricService(device)
    >>> punches = service.fetch_attendance()
    """

    def __init__(self, device):
        self.device = device
        self.max_retries = max(1, settings.DEVICE_MAX_RETRIES)
        self.timeout = settings.DEVICE_CONNECT_TIMEOUT
        self.backoff = settings.DEVICE_RETRY_BACKOFF_SECONDS

    # -- low level ---------------------------------------------------------
    def _build_sdk(self):
        """Instantiate a configured ``ZK`` SDK object for this device."""
        if not PYZK_AVAILABLE:
            raise DeviceConnectionError(
                "The pyzk SDK is not available in this environment. "
                "Install it with 'pip install pyzk'."
            )
        return ZK(
            self.device.ip_address,
            port=self.device.port,
            timeout=self.timeout,
            password=self.device.comm_password or 0,
            force_udp=False,
            ommit_ping=True,#### ping
        )

    def _establish(self):
        """Open a device connection, retrying with linear back-off."""
        last_error = None
        for attempt in range(1, self.max_retries + 1):
            try:
                conn = self._build_sdk().connect()
                logger.info("Connected to device '%s' (%s) on attempt %s.",
                            self.device.name, self.device.endpoint, attempt)
                return conn
            except Exception as exc:  # pyzk raises several network error types
                last_error = exc
                logger.warning("Connection attempt %s/%s to %s failed: %s",
                                attempt, self.max_retries, self.device.endpoint, exc)
                if attempt < self.max_retries:
                    time.sleep(self.backoff * attempt)
        raise DeviceConnectionError(
            f"Unable to connect to {self.device.endpoint} "
            f"after {self.max_retries} attempt(s): {last_error}"
        )

    @contextmanager
    def connection(self):
        """Context manager yielding a live, ready-to-use device connection.

        The device is disabled for the duration of the session (so no punch
        is missed mid-read) and always re-enabled and disconnected on exit.
        """
        conn = self._establish()
        try:
            try:
                conn.disable_device()
            except Exception:  # not fatal - continue with the read
                logger.debug("disable_device() not supported on %s", self.device.endpoint)
            yield conn
        finally:
            for closer in ("enable_device", "disconnect"):
                try:
                    getattr(conn, closer)()
                except Exception:
                    logger.debug("%s() failed during teardown of %s",
                                 closer, self.device.endpoint)

    # -- public operations -------------------------------------------------
    def test_connection(self):
        """Probe the device and persist the resulting health state.

        Returns a dict with ``firmware`` and ``users`` on success.
        Raises :class:`DeviceConnectionError` on failure.
        """
        try:
            with self.connection() as conn:
                firmware = self._safe(conn.get_firmware_version, default="")
                users = self._safe(lambda: len(conn.get_users() or []), default=0)
            self.device.mark_status(
                DeviceStatus.ONLINE, "Connection test successful.",
                firmware=str(firmware), users=users,
            )
            return {"firmware": firmware, "users": users,
                    "checked_at": timezone.now()}
        except DeviceConnectionError as exc:
            self.device.mark_status(DeviceStatus.OFFLINE, str(exc))
            raise

    def health_check(self):
        """Lightweight reachability check used by the background scheduler."""
        try:
            with self.connection() as conn:
                firmware = self._safe(conn.get_firmware_version, default="")
            self.device.mark_status(DeviceStatus.ONLINE, "Reachable.",
                                    firmware=str(firmware))
            return True
        except DeviceConnectionError as exc:
            self.device.mark_status(DeviceStatus.OFFLINE, str(exc))
            return False

    def fetch_attendance(self):
        """Return raw punches from the device as a list of normalised dicts.

        Each dict has: ``biometric_id``, ``timestamp`` (tz-aware),
        ``punch_type``, ``status_code`` and ``raw`` (string repr).
        """
        records = []
        with self.connection() as conn:
            try:
                raw_logs = conn.get_attendance() or []
            except Exception as exc:
                self.device.mark_status(DeviceStatus.OFFLINE, f"Read failed: {exc}")
                raise DeviceConnectionError(
                    f"Failed reading attendance from {self.device.endpoint}: {exc}"
                )
            for entry in raw_logs:
                normalised = self._normalise(entry)
                if normalised:
                    records.append(normalised)
        self.device.mark_status(DeviceStatus.ONLINE,
                                f"Read {len(records)} punch record(s).")
        logger.info("Fetched %s raw punch record(s) from '%s'.",
                    len(records), self.device.name)
        return records

    def clear_device_attendance(self, conn):
        """Optionally clear on-device logs after a verified sync (admin action)."""
        try:
            conn.clear_attendance()
            logger.info("Cleared on-device attendance buffer for '%s'.", self.device.name)
        except Exception as exc:
            logger.warning("Could not clear device buffer for '%s': %s",
                            self.device.name, exc)

    # -- helpers -----------------------------------------------------------
    @staticmethod
    def _normalise(entry):
        """Convert a pyzk ``Attendance`` object into a plain, tz-aware dict."""
        try:
            ts = entry.timestamp
            if timezone.is_naive(ts):
                ts = timezone.make_aware(ts, timezone.get_current_timezone())
            return {
                "biometric_id": int(entry.user_id),
                "timestamp": ts,
                "punch_type": int(getattr(entry, "punch", 0) or 0),
                "status_code": int(getattr(entry, "status", 0) or 0),
                "raw": {
                    "uid": getattr(entry, "uid", None),
                    "user_id": str(entry.user_id),
                    "timestamp": ts.isoformat(),
                    "status": getattr(entry, "status", None),
                    "punch": getattr(entry, "punch", None),
                },
            }
        except Exception as exc:  # skip a single malformed record, keep the rest
            logger.error("Skipping malformed device record: %s", exc)
            return None

    @staticmethod
    def _safe(func, default=None):
        """Call an SDK accessor, returning ``default`` if it is unsupported."""
        try:
            return func()
        except Exception:
            return default
