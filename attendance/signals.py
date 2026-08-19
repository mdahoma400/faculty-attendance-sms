"""Signal handlers that guarantee audit coverage of attendance changes.

Application views write explicit, richly-described audit entries. This module
is the safety net: it captures *any other* modification to an
:class:`~attendance.models.Attendance` row - for example a direct edit made
through the Django admin - so the audit trail can never be silently bypassed.
"""
import threading
from contextlib import contextmanager

from django.db.models.signals import pre_save
from django.dispatch import receiver

from audit.utils import record_audit
from .models import Attendance

_state = threading.local()

_TRACKED_FIELDS = ("status", "check_in_time", "check_out_time", "is_corrected", "remarks")


@contextmanager
def audit_bypass():
    """Suppress the safety-net signal while code performs its own auditing."""
    _state.bypass = True
    try:
        yield
    finally:
        _state.bypass = False


@receiver(pre_save, sender=Attendance)
def audit_attendance_changes(sender, instance, **kwargs):
    """Log out-of-band updates to an existing attendance record."""
    if getattr(_state, "bypass", False) or instance.pk is None:
        return
    try:
        previous = Attendance.objects.get(pk=instance.pk)
    except Attendance.DoesNotExist:
        return

    old, new = {}, {}
    for field in _TRACKED_FIELDS:
        before, after = getattr(previous, field), getattr(instance, field)
        if before != after:
            old[field] = str(before)
            new[field] = str(after)
    if old:
        record_audit(
            action=record_audit.UPDATE, instance=instance, old=old, new=new,
            description=f"Attendance record for {instance.faculty.display_name} "
                        f"on {instance.date} modified outside the correction workflow.",
        )
