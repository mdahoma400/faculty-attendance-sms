"""Forms for biometric device management."""
from django import forms

from .models import BiometricDevice

_TEXT = "form-control"
_CHECK = "form-check-input"


class BiometricDeviceForm(forms.ModelForm):
    """Create / edit form for a biometric device."""

    class Meta:
        model = BiometricDevice
        fields = ["name", "ip_address", "port", "comm_password",
                  "serial_number", "location", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": _TEXT, "placeholder": "Main Block Entrance"}),
            "ip_address": forms.TextInput(attrs={"class": _TEXT, "placeholder": "192.168.1.201"}),
            "port": forms.NumberInput(attrs={"class": _TEXT}),
            "comm_password": forms.NumberInput(attrs={"class": _TEXT}),
            "serial_number": forms.TextInput(attrs={"class": _TEXT}),
            "location": forms.TextInput(attrs={"class": _TEXT, "placeholder": "Block A, Ground Floor"}),
            "is_active": forms.CheckboxInput(attrs={"class": _CHECK}),
        }

    def clean_port(self):
        port = self.cleaned_data["port"]
        if not (1 <= port <= 65535):
            raise forms.ValidationError("Port must be between 1 and 65535.")
        return port
