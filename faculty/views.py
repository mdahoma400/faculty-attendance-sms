"""CRUD views for faculty master data."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import admin_required
from audit.utils import record_audit
from .forms import FacultyForm
from .models import Faculty

_TRACKED = ["faculty_id", "title", "name", "department", "designation",
            "email", "phone_number", "biometric_id", "is_active"]


def _snapshot(faculty):
    """Return a JSON-serialisable snapshot of a faculty record for auditing."""
    data = {f: getattr(faculty, f) for f in _TRACKED}
    data["device"] = faculty.device.name if faculty.device_id else None
    return data


@login_required
def faculty_list(request):
    """Paginated, searchable list of faculty members."""
    query = request.GET.get("q", "").strip()
    faculty = Faculty.objects.select_related("device").all()
    if query:
        faculty = faculty.filter(
            Q(name__icontains=query) | Q(faculty_id__icontains=query)
            | Q(department__icontains=query)
        )
    page = Paginator(faculty, 15).get_page(request.GET.get("page"))
    return render(request, "faculty/list.html",
                  {"page_obj": page, "query": query, "active_nav": "faculty"})


@login_required
@admin_required
def faculty_create(request):
    """Add a new faculty member."""
    form = FacultyForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        faculty = form.save()
        record_audit(request, action=record_audit.CREATE, instance=faculty,
                     new=_snapshot(faculty),
                     description=f"Added faculty '{faculty.display_name}'.")
        messages.success(request, f"Faculty '{faculty.display_name}' added.")
        return redirect("faculty:list")
    return render(request, "faculty/form.html",
                  {"form": form, "title": "Add Faculty", "active_nav": "faculty"})


@login_required
@admin_required
def faculty_update(request, pk):
    """Edit an existing faculty member."""
    faculty = get_object_or_404(Faculty, pk=pk)
    before = _snapshot(faculty)
    form = FacultyForm(request.POST or None, instance=faculty)
    if request.method == "POST" and form.is_valid():
        faculty = form.save()
        record_audit(request, action=record_audit.UPDATE, instance=faculty,
                     old=before, new=_snapshot(faculty),
                     description=f"Updated faculty '{faculty.display_name}'.")
        messages.success(request, f"Faculty '{faculty.display_name}' updated.")
        return redirect("faculty:list")
    return render(request, "faculty/form.html",
                  {"form": form, "title": "Edit Faculty", "active_nav": "faculty"})


@login_required
@admin_required
def faculty_delete(request, pk):
    """Delete a faculty member (administrator only)."""
    faculty = get_object_or_404(Faculty, pk=pk)
    if request.method == "POST":
        label = faculty.display_name
        record_audit(request, action=record_audit.DELETE, instance=faculty,
                     old=_snapshot(faculty),
                     description=f"Deleted faculty '{label}'.")
        faculty.delete()
        messages.success(request, f"Faculty '{label}' removed.")
        return redirect("faculty:list")
    return render(request, "faculty/confirm_delete.html",
                  {"faculty": faculty, "active_nav": "faculty"})
