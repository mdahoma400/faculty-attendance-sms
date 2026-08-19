"""Custom user model providing role-based access control."""
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Application user.

    Two institutional roles are supported:

    * ``ADMIN``    - full control: faculty/device management, audit review and
      approval of attendance correction requests.
    * ``OPERATOR`` - day-to-day staff: may view dashboards, trigger device
      synchronisation, raise correction requests and export reports, but may
      not delete master data or approve corrections.
    """

    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrator"
        OPERATOR = "OPERATOR", "Operator"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.OPERATOR,
        help_text="Determines which areas of the system the user can access.",
    )
    phone_number = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["username"]

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    @property
    def is_admin(self):
        """True for administrators (or Django superusers)."""
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def is_operator(self):
        return self.role == self.Role.OPERATOR
