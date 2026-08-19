"""Faculty (staff) master data."""
from django.core.validators import RegexValidator
from django.db import models

from core.models import TimeStampedModel
from devices.models import BiometricDevice

phone_validator = RegexValidator(
    regex=r"^\+?\d{7,15}$",
    message="Enter a valid phone number (7-15 digits, optional leading '+').",
)


class Faculty(TimeStampedModel):
    """A faculty member tracked by the attendance system.

    ``biometric_id`` is the numeric user id enrolled on the physical device;
    it is the join key between raw biometric punches and a faculty record.
    """

    class Title(models.TextChoices):
        DR = "Dr.", "Dr."
        PROF = "Prof.", "Prof."
        MR = "Mr.", "Mr."
        MS = "Ms.", "Ms."
        MRS = "Mrs.", "Mrs."

    faculty_id = models.CharField(
        max_length=30, unique=True,
        help_text="Institutional employee code, e.g. FAC-1042.",
    )
    title = models.CharField(max_length=6, choices=Title.choices, default=Title.MR)
    name = models.CharField(max_length=120)
    department = models.CharField(max_length=100)
    designation = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=16, validators=[phone_validator])
    biometric_id = models.PositiveIntegerField(
        unique=True,
        help_text="Numeric user id enrolled on the biometric device.",
    )
    device = models.ForeignKey(
        BiometricDevice, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="faculty_members",
        help_text="Primary device this faculty member punches on.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Faculty"
        indexes = [models.Index(fields=["biometric_id"])]

    def __str__(self):
        return f"{self.display_name} [{self.faculty_id}]"

    @property
    def display_name(self):
        return f"{self.title} {self.name}".strip()
