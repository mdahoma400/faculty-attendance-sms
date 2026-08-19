"""Immutable audit trail for every privileged action in the system."""
from django.conf import settings
from django.db import models


class AuditAction(models.TextChoices):
    """Catalogue of auditable action types."""
    CREATE = "CREATE", "Record created"
    UPDATE = "UPDATE", "Record updated"
    DELETE = "DELETE", "Record deleted"
    LOGIN = "LOGIN", "User signed in"
    LOGOUT = "LOGOUT", "User signed out"
    SYNC = "SYNC", "Device synchronisation"
    SMS = "SMS", "SMS notification"
    APPROVE = "APPROVE", "Correction approved"
    REJECT = "REJECT", "Correction rejected"
    EXPORT = "EXPORT", "Report exported"
    DEVICE = "DEVICE", "Device connection event"


class AuditLog(models.Model):
    """A single, append-only audit entry.

    Audit rows are never edited or deleted by application code; this model
    deliberately exposes no update path and overrides ``delete`` to block
    removal, preserving institutional transparency.
    """

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="audit_entries",
    )
    actor_username = models.CharField(
        max_length=150, default="system",
        help_text="Denormalised actor name, retained even if the user is removed.",
    )
    action = models.CharField(max_length=20, choices=AuditAction.choices, db_index=True)
    model_name = models.CharField(max_length=100, blank=True, db_index=True)
    object_id = models.CharField(max_length=64, blank=True)
    object_repr = models.CharField(max_length=255, blank=True)
    old_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    changes = models.JSONField(
        null=True, blank=True,
        help_text="Field-level diff: {field: {'old': ..., 'new': ...}}.",
    )
    description = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-timestamp"]
        verbose_name = "Audit log entry"
        verbose_name_plural = "Audit log"
        indexes = [models.Index(fields=["action", "timestamp"])]

    def __str__(self):
        return f"[{self.timestamp:%Y-%m-%d %H:%M}] {self.actor_username} - {self.get_action_display()}"

    def delete(self, *args, **kwargs):
        raise PermissionError("Audit log entries are immutable and cannot be deleted.")
