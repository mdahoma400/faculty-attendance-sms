"""Forms for faculty master-data management."""
from django import forms

from .models import Faculty

_TEXT = "form-control"
_SELECT = "form-select"
_CHECK = "form-check-input"


class FacultyForm(forms.ModelForm):
    """Create / edit form for a faculty member."""

    class Meta:
        model = Faculty
        fields = ["faculty_id", "title", "name", "department", "designation",
                  "email", "phone_number", "biometric_id", "device", "is_active"]
        widgets = {
            "faculty_id": forms.TextInput(attrs={"class": _TEXT, "placeholder": "FAC-1042"}),
            "title": forms.Select(attrs={"class": _SELECT}),
            "name": forms.TextInput(attrs={"class": _TEXT, "placeholder": "Anjali Sharma"}),
            "department": forms.TextInput(attrs={"class": _TEXT, "placeholder": "Computer Applications"}),
            "designation": forms.TextInput(attrs={"class": _TEXT, "placeholder": "Assistant Professor"}),
            "email": forms.EmailInput(attrs={"class": _TEXT, "placeholder": "name@institute.edu"}),
            "phone_number": forms.TextInput(attrs={"class": _TEXT, "placeholder": "9876543210"}),
            "biometric_id": forms.NumberInput(attrs={"class": _TEXT, "placeholder": "1042"}),
            "device": forms.Select(attrs={"class": _SELECT}),
            "is_active": forms.CheckboxInput(attrs={"class": _CHECK}),
        }

    def clean_biometric_id(self):
        bid = self.cleaned_data["biometric_id"]
        qs = Faculty.objects.filter(biometric_id=bid)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("This biometric id is already mapped to another faculty member.")
        return bid
