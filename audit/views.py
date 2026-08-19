"""Audit log browsing (read-only, administrator access)."""
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import render

from accounts.decorators import admin_required
from .models import AuditAction, AuditLog


@login_required
@admin_required
def audit_log_list(request):
    """Searchable, paginated, read-only view of the audit trail."""
    entries = AuditLog.objects.select_related("actor").all()

    action = request.GET.get("action", "").strip()
    actor = request.GET.get("actor", "").strip()
    if action:
        entries = entries.filter(action=action)
    if actor:
        entries = entries.filter(actor_username__icontains=actor)

    paginator = Paginator(entries, 25)
    page = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page,
        "action_choices": AuditAction.choices,
        "selected_action": action,
        "actor_query": actor,
        "active_nav": "audit",
    }
    return render(request, "audit/list.html", context)
