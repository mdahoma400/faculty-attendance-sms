"""Forms for the attendance correction workflow."""
from django import forms
from django.utils import timezone

from faculty.models import Faculty
from .models import AttendanceCorrectionRequest, AttendanceStatus

_TEXT = "form-control"
_SELECT = "form-select"


class AttendanceCorrectionRequestForm(forms.ModelForm):
    """Raise a request to amend a derived attendance record.

    The raw biometric punch is never touched -- an approved request only
    updates the human-meaningful :class:`Attendance` row.
    """

    class Meta:
        model = AttendanceCorrectionRequest
        fields = ["faculty", "date", "requested_status",
                  "requested_check_in", "reason"]
        widgets = {
            "faculty": forms.Select(attrs={"class": _SELECT}),
            "date": forms.DateInput(attrs={"class": _TEXT, "type": "date"}),
            "requested_status": forms.Select(attrs={"class": _SELECT}),
            "requested_check_in": forms.TimeInput(
                attrs={"class": _TEXT, "type": "time"}),
            "reason": forms.Textarea(attrs={
                "class": _TEXT, "rows": 3,
                "placeholder": "Explain why this record needs correcting "
                               "(e.g. device offline, on official duty).",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["faculty"].queryset = Faculty.objects.filter(is_active=True)
        self.fields["requested_status"].choices = AttendanceStatus.choices

    def clean_date(self):
        value = self.cleaned_data["date"]
        if value > timezone.localdate():
            raise forms.ValidationError("Correction date cannot be in the future.")
        return value


class CorrectionReviewForm(forms.Form):
    """Approve or reject a pending correction request."""

    DECISION_CHOICES = [("APPROVED", "Approve"), ("REJECTED", "Reject")]

    decision = forms.ChoiceField(
        choices=DECISION_CHOICES,
        widget=forms.Select(attrs={"class": _SELECT}),
    )
    review_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            "class": _TEXT, "rows": 2,
            "placeholder": "Optional notes recorded against this decision.",
        }),
    )
