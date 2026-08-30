"""Report generation service.

Produces institutional attendance reports in two formats:

* **PDF**  -- a print-ready document built with ReportLab, carrying an
  institution header, the reporting date range and a per-faculty table.
* **Excel** -- a styled ``.xlsx`` workbook built with pandas + openpyxl,
  complete with a frozen header row and auto-filter for analysis.

Three report types are supported -- ``daily`` (all attendance for a date),
``late`` (LATE arrivals only) and ``absentee`` (active faculty with no
record for the date).

Heavy libraries (ReportLab, pandas, openpyxl) are imported lazily inside the
functions so the Django project boots cleanly even when only the core
dependencies are installed.
"""
import io
import logging
from datetime import date as date_cls

from django.conf import settings
from django.utils import timezone

from attendance.models import Attendance, AttendanceStatus
from .exceptions import ReportGenerationError

logger = logging.getLogger("services")

REPORT_TYPES = ("daily", "late", "absentee")
_TYPE_TITLES = {
    "daily": "Daily Attendance Report",
    "late": "Late Arrivals Report",
    "absentee": "Absentee Report",
}


# ===========================================================================
#  Data collection
# ===========================================================================
def collect_report_rows(report_type, target_date, faculty=None):
    """Return a list of plain dict rows for the requested report.

    Each row: ``faculty_id``, ``name``, ``department``, ``status``,
    ``check_in``, ``check_out``, ``remarks``. When ``faculty`` is given, the
    report is limited to that single faculty member.
    """
    if report_type not in REPORT_TYPES:
        raise ReportGenerationError(f"Unknown report type '{report_type}'.")

    rows = []

    if report_type == "absentee":
        # Derived on demand: active faculty with no attendance for the day.
        from .attendance_sync import compute_absentees
        absentees = compute_absentees(target_date).select_related("device")
        if faculty is not None:
            absentees = absentees.filter(pk=faculty.pk)
        for member in absentees:
            rows.append({
                "faculty_id": member.faculty_id,
                "name": member.display_name,
                "department": member.department,
                "status": "Absent",
                "check_in": "-",
                "check_out": "-",
                "remarks": "No biometric punch recorded.",
            })
        return rows

    queryset = (
        Attendance.objects
        .select_related("faculty")
        .filter(date=target_date)
        .order_by("faculty__name")
    )
    if report_type == "late":
        queryset = queryset.filter(status=AttendanceStatus.LATE)
    if faculty is not None:
        queryset = queryset.filter(faculty=faculty)

    for record in queryset:
        rows.append({
            "faculty_id": record.faculty.faculty_id,
            "name": record.faculty.display_name,
            "department": record.faculty.department,
            "status": record.get_status_display(),
            "check_in": _fmt_time(record.check_in_time),
            "check_out": _fmt_time(record.check_out_time),
            "remarks": record.remarks or ("Corrected" if record.is_corrected else ""),
        })
    return rows


def build_summary(rows):
    """Return aggregate counts used in report footers."""
    summary = {"total": len(rows), "present": 0, "late": 0,
               "absent": 0, "on_leave": 0}
    for row in rows:
        status = row["status"].lower()
        if "late" in status:
            summary["late"] += 1
        elif "absent" in status:
            summary["absent"] += 1
        elif "leave" in status:
            summary["on_leave"] += 1
        elif "present" in status:
            summary["present"] += 1
    return summary


# ===========================================================================
#  PDF
# ===========================================================================
def generate_pdf(report_type, target_date, faculty=None):
    """Build a PDF report and return raw ``bytes``."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
        )
    except Exception as exc:  # pragma: no cover - optional dependency
        raise ReportGenerationError(
            f"ReportLab is required for PDF export but is unavailable: {exc}"
        ) from exc

    rows = collect_report_rows(report_type, target_date, faculty=faculty)
    summary = build_summary(rows)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=18 * mm, bottomMargin=18 * mm,
        leftMargin=15 * mm, rightMargin=15 * mm,
        title=_TYPE_TITLES[report_type],
    )
    styles = getSampleStyleSheet()
    accent = colors.HexColor("#1d4ed8")

    title_style = ParagraphStyle(
        "InstTitle", parent=styles["Title"], fontSize=16, textColor=accent,
        spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "InstSub", parent=styles["Normal"], fontSize=10,
        textColor=colors.HexColor("#475569"),
    )
    meta_style = ParagraphStyle(
        "Meta", parent=styles["Normal"], fontSize=9,
        textColor=colors.HexColor("#475569"),
    )

    story = [
        Paragraph(settings.INSTITUTION_NAME, title_style),
        Paragraph(_TYPE_TITLES[report_type], sub_style),
        Spacer(1, 4 * mm),
        Paragraph(f"Report date: <b>{target_date:%d %B %Y}</b>", meta_style),
        Paragraph(
            f"Generated: {timezone.localtime(timezone.now()):%d %b %Y %I:%M %p}",
            meta_style,
        ),
    ]
    if faculty is not None:
        story.append(Paragraph(
            f"Faculty: <b>{faculty.display_name} [{faculty.faculty_id}]</b>",
            meta_style,
        ))
    story.append(Spacer(1, 6 * mm))

    header = ["#", "Faculty ID", "Name", "Department",
              "Status", "Check In", "Check Out", "Remarks"]
    table_data = [header]
    for index, row in enumerate(rows, start=1):
        table_data.append([
            str(index), row["faculty_id"], row["name"], row["department"],
            row["status"], row["check_in"], row["check_out"], row["remarks"],
        ])
    if not rows:
        table_data.append(["-", "-", "No records for the selected criteria.",
                           "", "", "", "", ""])

    table = Table(
        table_data, repeatRows=1,
        colWidths=[10 * mm, 22 * mm, 33 * mm, 28 * mm,
                   18 * mm, 20 * mm, 20 * mm, 29 * mm],
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), accent),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#f1f5f9")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(table)
    story.append(Spacer(1, 6 * mm))

    summary_line = (
        f"Total: {summary['total']}  |  Present: {summary['present']}  |  "
        f"Late: {summary['late']}  |  Absent: {summary['absent']}  |  "
        f"On Leave: {summary['on_leave']}"
    )
    story.append(Paragraph(f"<b>Summary</b> &nbsp; {summary_line}", meta_style))
    story.append(Spacer(1, 10 * mm))
    story.append(Paragraph(
        f"This is a system-generated report from the "
        f"{settings.INSTITUTION_SHORT} attendance platform.",
        ParagraphStyle("Foot", parent=meta_style, fontSize=7.5,
                       textColor=colors.HexColor("#94a3b8")),
    ))

    try:
        doc.build(story)
    except Exception as exc:  # pragma: no cover
        raise ReportGenerationError(f"PDF rendering failed: {exc}") from exc

    logger.info("Generated %s PDF for %s (%s rows).",
                report_type, target_date, len(rows))
    return buffer.getvalue()


# ===========================================================================
#  Excel
# ===========================================================================
def generate_excel(report_type, target_date, faculty=None):
    """Build an ``.xlsx`` report and return raw ``bytes``."""
    try:
        import pandas as pd
        from openpyxl.styles import Font, PatternFill, Alignment
    except Exception as exc:  # pragma: no cover - optional dependency
        raise ReportGenerationError(
            f"pandas/openpyxl are required for Excel export but are unavailable: {exc}"
        ) from exc

    rows = collect_report_rows(report_type, target_date, faculty=faculty)
    columns = ["faculty_id", "name", "department", "status",
               "check_in", "check_out", "remarks"]
    headers = ["Faculty ID", "Name", "Department", "Status",
               "Check In", "Check Out", "Remarks"]

    frame = pd.DataFrame(rows, columns=columns)
    frame.columns = headers

    buffer = io.BytesIO()
    sheet_name = _TYPE_TITLES[report_type][:31]

    try:
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            frame.to_excel(writer, index=False, sheet_name=sheet_name, startrow=2)
            worksheet = writer.sheets[sheet_name]

            # Title rows above the table.
            worksheet["A1"] = settings.INSTITUTION_NAME
            worksheet["A1"].font = Font(size=13, bold=True,
                                        color="1D4ED8")
            subtitle = f"{_TYPE_TITLES[report_type]}  -  {target_date:%d %B %Y}"
            if faculty is not None:
                subtitle += f"  -  {faculty.display_name} [{faculty.faculty_id}]"
            worksheet["A2"] = subtitle
            worksheet["A2"].font = Font(size=10, italic=True, color="475569")

            # Header styling on the table row (row 3).
            header_fill = PatternFill("solid", fgColor="1D4ED8")
            for cell in worksheet[3]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = header_fill
                cell.alignment = Alignment(horizontal="center")

            # Column widths.
            widths = [16, 26, 22, 12, 14, 14, 32]
            for idx, width in enumerate(widths, start=1):
                worksheet.column_dimensions[
                    worksheet.cell(row=3, column=idx).column_letter
                ].width = width

            # Freeze header + enable auto-filter over the data block.
            worksheet.freeze_panes = "A4"
            last_row = 3 + max(len(rows), 1)
            worksheet.auto_filter.ref = f"A3:G{last_row}"
    except ReportGenerationError:
        raise
    except Exception as exc:  # pragma: no cover
        raise ReportGenerationError(f"Excel rendering failed: {exc}") from exc

    logger.info("Generated %s Excel workbook for %s (%s rows).",
                report_type, target_date, len(rows))
    return buffer.getvalue()


# ===========================================================================
#  Helpers
# ===========================================================================
def _fmt_time(value):
    """Render a datetime as a local ``hh:mm AM/PM`` string, or ``-``."""
    if not value:
        return "-"
    return f"{timezone.localtime(value):%I:%M %p}"


def report_filename(report_type, target_date, extension, faculty=None):
    """Return a tidy download filename for a report."""
    if isinstance(target_date, date_cls):
        stamp = target_date.strftime("%Y%m%d")
    else:  # pragma: no cover - defensive
        stamp = str(target_date)
    short = settings.INSTITUTION_SHORT.replace(" ", "")
    name = f"{short}_{report_type}_{stamp}"
    if faculty is not None:
        name += f"_{faculty.faculty_id}"
    return f"{name}.{extension}"
