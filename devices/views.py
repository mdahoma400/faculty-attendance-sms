"""Views for managing and monitoring biometric devices."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import admin_required
from audit.utils import record_audit
from services.biometric_service import BiometricService
from services.exceptions import DeviceConnectionError
from .forms import BiometricDeviceForm
from .models import BiometricDevice


@login_required
def device_list(request):
    """List every registered device with its current health state."""
    devices = BiometricDevice.objects.all()
    return render(request, "devices/list.html",
                  {"devices": devices, "active_nav": "devices"})


@login_required
@admin_required
def device_create(request):
    """Register a new biometric device."""
    form = BiometricDeviceForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        device = form.save()
        record_audit(request, action=record_audit.CREATE, instance=device,
                     new=form.cleaned_data | {"comm_password": "***"},
                     description=f"Registered device '{device.name}'.")
        messages.success(request, f"Device '{device.name}' registered.")
        return redirect("devices:list")
    return render(request, "devices/form.html",
                  {"form": form, "title": "Register Device", "active_nav": "devices"})


@login_required
@admin_required
def device_update(request, pk):
    """Edit an existing device's configuration."""
    device = get_object_or_404(BiometricDevice, pk=pk)
    before = {f: getattr(device, f) for f in
              ["name", "ip_address", "port", "location", "is_active"]}
    form = BiometricDeviceForm(request.POST or None, instance=device)
    if request.method == "POST" and form.is_valid():
        device = form.save()
        after = {f: getattr(device, f) for f in
                 ["name", "ip_address", "port", "location", "is_active"]}
        record_audit(request, action=record_audit.UPDATE, instance=device,
                     old=before, new=after,
                     description=f"Updated device '{device.name}'.")
        messages.success(request, f"Device '{device.name}' updated.")
        return redirect("devices:list")
    return render(request, "devices/form.html",
                  {"form": form, "title": "Edit Device", "active_nav": "devices"})


@login_required
@admin_required
def device_delete(request, pk):
    """Delete a device (administrator only)."""
    device = get_object_or_404(BiometricDevice, pk=pk)
    if request.method == "POST":
        name, snapshot = device.name, {"name": device.name, "endpoint": device.endpoint}
        record_audit(request, action=record_audit.DELETE, instance=device,
                     old=snapshot, description=f"Deleted device '{name}'.")
        device.delete()
        messages.success(request, f"Device '{name}' removed.")
        return redirect("devices:list")
    return render(request, "devices/confirm_delete.html",
                  {"device": device, "active_nav": "devices"})


@login_required
def device_test(request, pk):
    """Run a live connectivity test against a device and store the result."""
    device = get_object_or_404(BiometricDevice, pk=pk)
    if request.method != "POST":
        return redirect("devices:list")
    try:
        info = BiometricService(device).test_connection()
        record_audit(request, action=record_audit.DEVICE, instance=device,
                     description=f"Connectivity test OK for '{device.name}'.")
        messages.success(
            request,
            f"'{device.name}' is reachable - firmware {info.get('firmware', 'n/a')}, "
            f"{info.get('users', 0)} enrolled users.",
        )
    except DeviceConnectionError as exc:
        record_audit(request, action=record_audit.DEVICE, instance=device,
                     description=f"Connectivity test FAILED for '{device.name}': {exc}")
        messages.error(request, f"Could not reach '{device.name}': {exc}")
    return redirect("devices:list")
