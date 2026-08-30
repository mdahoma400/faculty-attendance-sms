"""Views for generating and downloading attendance reports."""
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render

from audit.utils import record_audit
from services.exceptions import ReportGenerationError
from services.report_service import (
    generate_excel, generate_pdf, report_filename,
)
from .forms import ReportRequestForm

logger = logging.getLogger("services")

_CONTENT_TYPES = {
    "pdf": "application/pdf",
    "excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


@login_required
def report_home(request):
    """Render the report builder and stream the requested export on submit."""
    form = ReportRequestForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        report_type = form.cleaned_data["report_type"]
        report_date = form.cleaned_data["report_date"]
        output_format = form.cleaned_data["output_format"]
        faculty = form.cleaned_data["faculty"]

        try:
            if output_format == "pdf":
                payload = generate_pdf(report_type, report_date, faculty=faculty)
                extension = "pdf"
            else:
                payload = generate_excel(report_type, report_date, faculty=faculty)
                extension = "xlsx"
        except ReportGenerationError as exc:
            messages.error(request, f"Could not generate report: {exc}")
            return render(request, "reports/report.html",
                          {"form": form, "active_nav": "reports"})

        filename = report_filename(report_type, report_date, extension, faculty=faculty)
        record_audit(
            request, action=record_audit.EXPORT, model_name="Attendance",
            object_repr=filename,
            description=(
                f"Exported {report_type} report for {report_date} "
                f"as {output_format.upper()}"
                + (f" (faculty: {faculty.display_name})." if faculty else ".")
            ),
        )

        response = HttpResponse(
            payload, content_type=_CONTENT_TYPES[output_format],
        )
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response

    return render(request, "reports/report.html",
                  {"form": form, "active_nav": "reports"})
