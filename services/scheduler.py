"""Background job scheduler.

Uses APScheduler's BackgroundScheduler to run two recurring jobs inside the
Django process:

* attendance-sync     -- pulls punches from every active device every
  DEVICE_SYNC_INTERVAL_SECONDS seconds (near real-time);
* device-healthcheck  -- probes device reachability every
  DEVICE_HEALTHCHECK_INTERVAL_MINUTES minutes.
"""
import logging
import os

from django.conf import settings

logger = logging.getLogger("services")

_scheduler = None
_started = False


def _job_sync_attendance():
    """Scheduled wrapper around the attendance synchronisation engine."""
    from .attendance_sync import run_sync
    try:
        run_sync()
    except Exception:  # pragma: no cover - logged, never propagated to APS
        logger.exception("Scheduled attendance sync failed.")


def _job_healthcheck_devices():
    """Probe every active device and persist its reachability state."""
    from devices.models import BiometricDevice
    from .biometric_service import BiometricService
    for device in BiometricDevice.objects.filter(is_active=True):
        try:
            BiometricService(device).health_check()
        except Exception:  # pragma: no cover - per-device guard
            logger.exception("Health check failed for device '%s'.", device.name)


def _resolve_sync_seconds():
    """Sync interval in SECONDS. Reads settings first, then .env, default 10.

    A hard floor of 5s protects the K40: every poll opens a full TCP session,
    so sub-5s polling can stress the device into refusing connections.
    """
    value = getattr(settings, "DEVICE_SYNC_INTERVAL_SECONDS", None)
    if value is None:
        value = os.environ.get("DEVICE_SYNC_INTERVAL_SECONDS", 10)
    try:
        value = int(value)
    except (TypeError, ValueError):
        value = 10
    return max(5, value)


def start():
    """Create and start the scheduler exactly once.

    Safe to call from ``AppConfig.ready()``; repeated calls are no-ops.
    """
    global _scheduler, _started

    if _started:
        return _scheduler

    if not getattr(settings, "ENABLE_SCHEDULER", False):
        logger.info("Background scheduler disabled (ENABLE_SCHEDULER is False).")
        _started = True
        return None

    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.interval import IntervalTrigger
    except Exception as exc:  # pragma: no cover - optional dependency guard
        logger.warning("APScheduler unavailable; scheduler not started: %s", exc)
        _started = True
        return None

    sync_seconds = _resolve_sync_seconds()
    health_minutes = max(1, settings.DEVICE_HEALTHCHECK_INTERVAL_MINUTES)

    scheduler = BackgroundScheduler(timezone=str(settings.TIME_ZONE))
    scheduler.add_job(
        _job_sync_attendance,
        trigger=IntervalTrigger(seconds=sync_seconds),
        id="attendance-sync",
        name="Biometric attendance synchronisation",
        replace_existing=True,
        max_instances=1,   # never let two syncs overlap
        coalesce=True,     # collapse piled-up runs into one catch-up run
    )
    scheduler.add_job(
        _job_healthcheck_devices,
        trigger=IntervalTrigger(minutes=health_minutes),
        id="device-healthcheck",
        name="Biometric device health check",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    try:
        scheduler.start()
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Could not start background scheduler: %s", exc)
        _started = True
        return None

    _scheduler = scheduler
    _started = True
    logger.info(
        "Background scheduler started (sync every %s sec, health check every %s min).",
        sync_seconds, health_minutes,
    )
    return scheduler


def shutdown():
    """Stop the scheduler -- used by tests and graceful shutdown hooks."""
    global _scheduler, _started
    if _scheduler is not None:
        try:
            _scheduler.shutdown(wait=False)
        except Exception:  # pragma: no cover
            logger.exception("Error shutting down scheduler.")
    _scheduler = None
    _started = False