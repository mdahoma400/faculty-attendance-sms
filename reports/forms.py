"""Form driving the attendance report generator."""
from django import forms
from django.utils import timezone

from faculty.models import Faculty
from services.report_service import REPORT_TYPES

_SELECT = "form-select"
_TEXT = "form-control"

_REPORT_TYPE_CHOICES = [
    ("daily", "Daily Attendance"),
    ("late", "Late Arrivals"),
    ("absentee", "Absentees"),
]
_FORMAT_CHOICES = [("pdf", "PDF Document"), ("excel", "Excel Workbook")]


class ReportRequestForm(forms.Form):
    """Collect the date, report type and output format for an export."""

    report_type = forms.ChoiceField(
        choices=_REPORT_TYPE_CHOICES,
        widget=forms.Select(attrs={"class": _SELECT}),
    )
    report_date = forms.DateField(
        widget=forms.DateInput(attrs={"class": _TEXT, "type": "date"}),
        help_text="The day the report covers.",
    )
    output_format = forms.ChoiceField(
        choices=_FORMAT_CHOICES,
        widget=forms.Select(attrs={"class": _SELECT}),
    )
    faculty = forms.ModelChoiceField(
        queryset=Faculty.objects.filter(is_active=True),
        required=False,
        empty_label="All Faculty",
        widget=forms.Select(attrs={"class": _SELECT}),
        help_text="Leave as 'All Faculty' to include everyone.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["report_date"].initial = timezone.localdate()

    def clean_report_type(self):
        value = self.cleaned_data["report_type"]
        if value not in REPORT_TYPES:
            raise forms.ValidationError("Unsupported report type.")
        return value

    def clean_report_date(self):
        value = self.cleaned_data["report_date"]
        if value > timezone.localdate():
            raise forms.ValidationError("Cannot generate a report for a future date.")
        return value
