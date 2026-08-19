"""Helpers for writing audit-trail entries from anywhere in the codebase."""
import logging

from .middleware import get_current_ip, get_current_user
from .models import AuditAction, AuditLog

logger = logging.getLogger("services")


def build_changes(old: dict, new: dict) -> dict:
    """Return a field-level diff between two flat dictionaries."""
    diff = {}
    for key in set(old or {}) | set(new or {}):
        before, after = (old or {}).get(key), (new or {}).get(key)
        if before != after:
            diff[key] = {"old": before, "new": after}
    return diff


def record_audit(request=None, *, action, instance=None, description="",
                  old=None, new=None, changes=None,
                  model_name=None, object_id=None, object_repr=None):
    """Persist an :class:`~audit.models.AuditLog` row.

    The acting user / IP are resolved from ``request`` when supplied, otherwise
    from thread-local context populated by :class:`AuditContextMiddleware`.
    Background jobs (scheduler, management commands) therefore log cleanly
    with ``actor=None`` and ``actor_username='system'``.
    """
    user = getattr(request, "user", None) if request is not None else get_current_user()
    if user is not None and not getattr(user, "is_authenticated", False):
        user = None
    ip = (request.META.get("REMOTE_ADDR") if request is not None else get_current_ip())

    if instance is not None:
        model_name = model_name or instance.__class__.__name__
        object_id = object_id or str(getattr(instance, "pk", ""))
        object_repr = object_repr or str(instance)[:255]

    if changes is None and (old is not None or new is not None):
        changes = build_changes(old or {}, new or {})

    try:
        return AuditLog.objects.create(
            actor=user,
            actor_username=(user.get_username() if user else "system"),
            action=action,
            model_name=model_name or "",
            object_id=object_id or "",
            object_repr=object_repr or "",
            old_value=old,
            new_value=new,
            changes=changes,
            description=description,
            ip_address=ip,
        )
    except Exception:  # pragma: no cover - auditing must never break a request
        logger.exception("Failed to write audit log entry (action=%s).", action)
        return None


# Convenience action constants exposed on the function object so callers can
# write ``record_audit(..., action=record_audit.LOGIN)`` without an extra import.
record_audit.CREATE = AuditAction.CREATE
record_audit.UPDATE = AuditAction.UPDATE
record_audit.DELETE = AuditAction.DELETE
record_audit.LOGIN = AuditAction.LOGIN
record_audit.LOGOUT = AuditAction.LOGOUT
record_audit.SYNC = AuditAction.SYNC
record_audit.SMS = AuditAction.SMS
record_audit.APPROVE = AuditAction.APPROVE
record_audit.REJECT = AuditAction.REJECT
record_audit.EXPORT = AuditAction.EXPORT
record_audit.DEVICE = AuditAction.DEVICE
