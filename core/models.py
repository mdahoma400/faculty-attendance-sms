"""Shared abstract models used across the project."""
from django.db import models


class TimeStampedModel(models.Model):
    """Abstract base model adding self-managed ``created_at`` / ``updated_at``."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        get_latest_by = "created_at"
        ordering = ["-created_at"]
