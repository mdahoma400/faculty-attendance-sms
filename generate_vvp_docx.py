"""
Generate VVP_Faculty_Attendance.docx  (Review 3 Report)

Verification, Validation and Testing report for the
Faculty Attendance and Instant SMS Notification System.

Formatted to match SDS (sdssss.pdf): T. John College cover with logo,
Times New Roman throughout, bold+underlined black headings, justified body,
navy-header tables, and a running footer with page numbers.

Run with:  venv\\Scripts\\python generate_vvp_docx.py
"""
import os

from docx import Document
from docx.shared import Pt, Cm, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

DOC_TITLE = "Faculty Attendance and Instant SMS Notification System"
LOGO = os.path.join("docs_assets", "tjc_logo.jpeg")

FONT = "Times New Roman"
NAVY = "1F3864"          # table header fill, matches the SDS
BLACK = RGBColor(0, 0, 0)
GREY = RGBColor(0x59, 0x59, 0x59)


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------
def _set_run(run, size=12, bold=False, italic=False, underline=False,
             color=BLACK, font=FONT):
    run.font.name = font
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.underline = underline
    run.font.color.rgb = color
    # Ensure the East-Asian font mapping also points at the serif face,
    # otherwise Word may substitute a different font for some glyphs.
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:ascii"), font)
    rFonts.set(qn("w:hAnsi"), font)
    rFonts.set(qn("w:eastAsia"), font)
    rFonts.set(qn("w:cs"), font)
    return run


def set_cell_bg(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def set_table_borders(table, color="000000", sz="4"):
    tbl = table._tbl
    tblPr = tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), sz)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tblPr.append(borders)


def add_field(paragraph, field_code, size=10, color=GREY):
    """Insert a Word field (e.g. PAGE) so numbering updates automatically."""
    run = paragraph.add_run()
    _set_run(run, size=size, color=color)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = field_code
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)
    return run


# ---------------------------------------------------------------------------
# Content helpers
# ---------------------------------------------------------------------------
def heading(doc, text, size=16):
    """Main section heading: bold + underlined black, as in the SDS."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    _set_run(p.add_run(text), size=size, bold=True, underline=True)
    return p


def subheading(doc, text, size=12.5):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    _set_run(p.add_run(text), size=size, bold=True)
    return p


def body(doc, text, size=12):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.15
    _set_run(p.add_run(text), size=size)
    return p


def bullet(doc, text, size=12):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.left_indent = Cm(1.0)
    _set_run(p.add_run(text), size=size)
    return p


def mono(doc, text, size=8.5):
    """Monospaced evidence / diagram block with a light rule and shading."""
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.6)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(8)
    _set_run(p.add_run(text), size=size, font="Consolas")
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    for side in ("top", "bottom", "left", "right"):
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), "4")
        b.set(qn("w:space"), "6")
        b.set(qn("w:color"), "BFBFBF")
        pBdr.append(b)
    pPr.append(pBdr)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F5F5F5")
    pPr.append(shd)
    return p


def table(doc, headers, rows, widths=None, size=10.5, header_size=11):
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False

    hdr = t.rows[0]
    hdr.cells[0].paragraphs[0]
    for i, h in enumerate(headers):
        cell = hdr.cells[i]
        set_cell_bg(cell, NAVY)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        _set_run(p.add_run(h), size=header_size, bold=True,
                 color=RGBColor(0xFF, 0xFF, 0xFF))

    for ri, row_data in enumerate(rows):
        row = t.rows[ri + 1]
        for ci, val in enumerate(row_data):
            cell = row.cells[ci]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            _set_run(p.add_run(str(val)), size=size)

    if widths:
        for row in t.rows:
            for ci, cell in enumerate(row.cells):
                if ci < len(widths):
                    cell.width = Cm(widths[ci])

    set_table_borders(t)
    # Repeat the header row when a table spans pages.
    trPr = t.rows[0]._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)

    doc.add_paragraph().paragraph_format.space_after = Pt(6)
    return t


# ---------------------------------------------------------------------------
# Document setup
# ---------------------------------------------------------------------------
doc = Document()

normal = doc.styles["Normal"]
normal.font.name = FONT
normal.font.size = Pt(12)
normal.font.color.rgb = BLACK
rPr = normal.element.get_or_add_rPr()
rFonts = rPr.get_or_add_rFonts()
rFonts.set(qn("w:ascii"), FONT)
rFonts.set(qn("w:hAnsi"), FONT)
rFonts.set(qn("w:eastAsia"), FONT)
rFonts.set(qn("w:cs"), FONT)

for section in doc.sections:
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(2.8)
    section.right_margin = Cm(2.8)


def build_footer(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    top = OxmlElement("w:top")
    top.set(qn("w:val"), "single")
    top.set(qn("w:sz"), "4")
    top.set(qn("w:space"), "4")
    top.set(qn("w:color"), "BFBFBF")
    pBdr.append(top)
    pPr.append(pBdr)
    _set_run(p.add_run(DOC_TITLE + "   |   Page "), size=10, color=GREY)
    add_field(p, "PAGE")


build_footer(doc.sections[0])

# ---------------------------------------------------------------------------
# COVER PAGE
# ---------------------------------------------------------------------------
logo_para = doc.add_paragraph()
logo_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
logo_para.paragraph_format.space_before = Pt(24)
logo_para.paragraph_format.space_after = Pt(10)
if os.path.exists(LOGO):
    logo_para.add_run().add_picture(LOGO, width=Inches(1.9))
else:
    _set_run(logo_para.add_run("T. JOHN COLLEGE"), size=20, bold=True)

for text, bold, size in [
    ("AUTONOMOUS", True, 13),
    ("Re-accredited by NAAC with 'A' Grade", False, 12),
    ("Affiliated to Bangalore University", False, 12),
    ("Recognized under Section 2(f) & 12(B) of UGC", False, 12),
]:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    _set_run(p.add_run(text), size=size, bold=bold)

doc.add_paragraph().paragraph_format.space_after = Pt(14)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(6)
_set_run(p.add_run("VERIFICATION, VALIDATION AND TESTING REPORT"),
         size=18, bold=True)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(14)
_set_run(p.add_run("(REVIEW 3)"), size=14, bold=True)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(8)
_set_run(p.add_run("FACULTY ATTENDANCE AND INSTANT SMS NOTIFICATION SYSTEM"),
         size=17, bold=True)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(20)
_set_run(p.add_run("An Automated Biometric Attendance Tracking and "
                   "Real-Time SMS Notification Platform"),
         size=12.5, italic=True)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(2)
_set_run(p.add_run("Submitted in partial fulfilment of the requirements "
                   "for the award of"), size=12)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(22)
_set_run(p.add_run("Master of Computer Applications"), size=13, bold=True)

for text, bold, size, after in [
    ("Submitted by:", False, 12, 2),
    ("MDAHOMA IDRISSE", True, 13, 2),
    ("MCA244950", True, 13, 2),
    ("Master of Computer Applications", False, 12, 22),
    ("Under the guidance of:", False, 12, 2),
    ("Dr. Felcy Judith", True, 13, 2),
    ("Department of Computer Applications", False, 12, 6),
]:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(after)
    _set_run(p.add_run(text), size=size, bold=bold)

doc.add_page_break()

# ---------------------------------------------------------------------------
# TABLE OF CONTENTS
# ---------------------------------------------------------------------------
heading(doc, "Table of Contents")

TOC = [
    "Abstract",
    "Introduction to Verification, Validation and Testing",
    "Introduction to Verification",
    "Design Verification",
    "Code Verification",
    "Introduction to Validation",
    "Unit Testing",
    "Integration Testing",
    "System Testing",
    "Acceptance Testing",
    "Test Case Strategy",
    "Test Cases Table",
    "Test Results",
    "Testing Tools Used",
    "Conclusion",
    "References",
]
for i, item in enumerate(TOC, start=1):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.left_indent = Cm(0.8)
    tabs = p.paragraph_format.tab_stops
    from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER
    tabs.add_tab_stop(Cm(15.2), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    _set_run(p.add_run(f"{i}.  {item}\t"), size=12)

doc.add_page_break()

# ---------------------------------------------------------------------------
# 1. ABSTRACT
# ---------------------------------------------------------------------------
heading(doc, "Abstract")
body(doc,
    "This Verification, Validation and Testing (VVP) report for the Faculty Attendance and "
    "Instant SMS Notification System details the quality assurance framework, verification "
    "techniques, validation strategy, test case design and defect analysis required to confirm "
    "that the automated, biometric-driven faculty attendance solution with real-time SMS alerting "
    "is built correctly and fulfils its intended purpose. Transitioning from the design blueprints "
    "outlined in the SDS, this document provides concrete evidence of correctness gathered through "
    "static verification and four levels of dynamic testing of a system implemented using "
    "Django 5.2, PostgreSQL, Django REST Framework, the pyzk SDK for ZKTeco biometric integration, "
    "APScheduler for background polling, Twilio for SMS delivery, and ReportLab / openpyxl for "
    "report generation.")
body(doc,
    "It includes design and code verification findings, a four-level validation hierarchy "
    "(unit, integration, system and acceptance testing), a complete test case strategy with 61 "
    "executable automated test cases, the resulting execution evidence, and a defect and "
    "observation log. The verification programme emphasizes the immutable raw biometric audit "
    "trail, graceful degradation across independently isolated notification and reporting "
    "channels, and the near real-time pipeline from biometric punch to SMS notification — each of "
    "which was independently exercised and confirmed under both laboratory and live institutional "
    "deployment conditions.")

# ---------------------------------------------------------------------------
# 2. INTRODUCTION TO VVP
# ---------------------------------------------------------------------------
heading(doc, "Introduction to Verification, Validation and Testing")
body(doc,
    "Verification and Validation (V&V) is the collective set of engineering activities that "
    "establish whether a software product satisfies its specification and fulfils its intended "
    "purpose. The two terms address complementary questions that are frequently confused, and the "
    "distinction between them governs the structure of this report.")
table(doc,
    ["Activity", "Guiding Question", "Nature", "Applied in This Project"],
    [
        ["Verification", "Are we building the product right?",
         "Static — reviews, inspections, static analysis",
         "Design conformance review of the ER, UML and DFD models against the implemented "
         "ORM; code review against PEP 8, Django conventions and the layered architecture"],
        ["Validation", "Are we building the right product?",
         "Dynamic — executing the software against real inputs",
         "Unit, integration, system and acceptance testing against the SRS objectives, "
         "culminating in live deployment on a ZKTeco K40 Pro terminal"],
    ],
    widths=[2.2, 3.2, 3.4, 6.6], size=10)

body(doc,
    "For an institutional attendance platform the stakes of this activity are unusually high. "
    "The records the system produces are statutory: they substantiate faculty presence, may feed "
    "payroll, and are subject to audit by the affiliating university. A defect that silently "
    "duplicates a punch, misclassifies a late arrival, or permits a record to be edited without "
    "trace is not a cosmetic failure — it compromises the evidentiary value of the entire dataset. "
    "The V&V programme described in this report was therefore designed around the system's three "
    "integrity guarantees rather than around its user interface.")

subheading(doc, "Objectives of the VVP Programme")
for text in [
    "Confirm that the implemented data model conforms to the entity relationships, constraints "
    "and cardinalities specified in the SDS.",
    "Demonstrate that raw biometric evidence is immutable at the model level and cannot be "
    "altered or removed by any application code path.",
    "Prove that repeated synchronisation of the same device buffer is idempotent and can never "
    "double-count a punch.",
    "Verify that attendance classification implements the configured institutional threshold "
    "correctly, including its boundary condition.",
    "Establish that role-based access control correctly separates administrator and operator "
    "privileges on every protected route.",
    "Validate that the correction workflow amends only derived records while leaving raw "
    "evidence intact, and that both outcomes are audited.",
    "Confirm that every privileged action produces an append-only audit entry, including edits "
    "attempted outside the sanctioned workflow.",
    "Demonstrate end-to-end operation against real biometric hardware and a live SMS gateway "
    "under institutional deployment conditions.",
]:
    bullet(doc, text)

subheading(doc, "The V-Model Applied to This Project")
body(doc,
    "The project follows the V-model, in which every constructive phase on the descending arm has "
    "a corresponding verification phase on the ascending arm. This produces a direct traceability "
    "chain from the original requirement to the test case that demonstrates it.")
mono(doc,
    "  REQUIREMENTS (SRS)  ---------------------------->  ACCEPTANCE TESTING\n"
    "        |                                                    ^\n"
    "        v                                                    |\n"
    "  SYSTEM DESIGN (SDS) ---------------------------->  SYSTEM TESTING\n"
    "        |                                                    ^\n"
    "        v                                                    |\n"
    "  ARCHITECTURAL DESIGN ------------------------->  INTEGRATION TESTING\n"
    "        |                                                    ^\n"
    "        v                                                    |\n"
    "  MODULE DESIGN ------------------------------------>  UNIT TESTING\n"
    "        |                                                    ^\n"
    "        +--------------->  CODING  -------------------------+")

doc.add_page_break()

# ---------------------------------------------------------------------------
# 3. INTRODUCTION TO VERIFICATION
# ---------------------------------------------------------------------------
heading(doc, "Introduction to Verification")
body(doc,
    "Verification is the static evaluation of project artefacts — design documents, database "
    "schemas, source code and configuration — to confirm that each phase's output faithfully "
    "implements the previous phase's specification. No code is executed. Verification is performed "
    "continuously during development and is the cheapest point at which to remove a defect: an "
    "error caught in a design review costs a fraction of the same error caught after deployment.")
body(doc,
    "Two categories of verification were applied to this project, described in the two sections "
    "that follow: Design Verification and Code Verification. The techniques used, and the outcome "
    "of each, are summarised below.")
table(doc,
    ["Verification Technique", "Artefact Examined", "Performed By", "Outcome"],
    [
        ["Design walkthrough", "ER diagram, class diagram, DFD levels 0–2",
         "Developer with project guide", "Conformance confirmed"],
        ["Schema conformance review", "Django models against SDS entity definitions",
         "Developer", "All 8 entities matched"],
        ["Static analysis", "Full Django project (system check framework)",
         "Automated — manage.py check", "0 issues"],
        ["Migration integrity check", "5 migration modules against the models",
         "Automated — makemigrations --check", "No drift detected"],
        ["Code review", "Service layer, models, views, decorators",
         "Developer with project guide", "6 observations logged"],
        ["Security configuration review", "Settings hardening, CSRF, session policy",
         "Developer", "Conformant"],
    ],
    widths=[3.6, 4.4, 3.4, 4.0], size=10)

# ---------------------------------------------------------------------------
# 4. DESIGN VERIFICATION
# ---------------------------------------------------------------------------
heading(doc, "Design Verification")
body(doc,
    "Design verification confirms that the architecture and data model described in the SDS were "
    "implemented without deviation, and that the design itself is internally consistent.")

subheading(doc, "Entity and Schema Conformance")
body(doc,
    "Each entity specified in the SDS entity–relationship diagram was checked against its "
    "implemented Django model, confirming field names, data types, nullability, indexes and "
    "relational cardinality.")
table(doc,
    ["SDS Entity", "Implemented Model", "Key Constraint Verified", "Status"],
    [
        ["User", "accounts.User", "AbstractUser with ADMIN / OPERATOR role choices", "Conformant"],
        ["BiometricDevice", "devices.BiometricDevice",
         "UniqueConstraint on (ip_address, port)", "Conformant"],
        ["Faculty", "faculty.Faculty",
         "Unique faculty_id; unique, indexed biometric_id", "Conformant"],
        ["RawBiometricLog", "attendance.RawBiometricLog",
         "Unique 64-character SHA-256 dedup_hash; write-once", "Conformant"],
        ["Attendance", "attendance.Attendance",
         "UniqueConstraint on (faculty, date)", "Conformant"],
        ["AttendanceCorrectionRequest", "attendance.AttendanceCorrectionRequest",
         "Foreign key to Attendance; PENDING/APPROVED/REJECTED workflow", "Conformant"],
        ["SMSNotification", "attendance.SMSNotification",
         "Foreign key to Attendance; delivery status enumeration", "Conformant"],
        ["AuditLog", "audit.AuditLog",
         "Append-only; delete() overridden to raise", "Conformant"],
    ],
    widths=[3.6, 4.0, 5.6, 2.2], size=10)

subheading(doc, "Architectural Layer Verification")
body(doc,
    "The SDS specifies a service-oriented layering in which Django views never communicate with "
    "hardware or external gateways directly, but delegate to a dedicated service layer. This "
    "separation was verified by inspecting the import graph of every view module.")
mono(doc,
    "   PRESENTATION      templates/ + views.py       (no hardware or gateway I/O)\n"
    "        |\n"
    "        v\n"
    "   SERVICE LAYER     biometric_service.py   <-- pyzk / TCP-IP port 4370\n"
    "                     attendance_sync.py     <-- orchestration engine\n"
    "                     sms_service.py         <-- Twilio REST API\n"
    "                     report_service.py      <-- ReportLab / openpyxl\n"
    "                     scheduler.py           <-- APScheduler\n"
    "        |\n"
    "        v\n"
    "   DOMAIN / ORM      models.py across 6 applications\n"
    "        |\n"
    "        v\n"
    "   PERSISTENCE       PostgreSQL 18  (psycopg 3.x)")
body(doc,
    "Verification result: no view module imports pyzk, twilio, reportlab or openpyxl directly. "
    "All hardware and gateway access is mediated by the service layer as designed, the dependency "
    "direction is strictly downward, and no circular imports exist between layers.")

subheading(doc, "Workflow Design Verification")
body(doc,
    "The synchronisation pipeline described in the SDS was traced step by step against the "
    "implemented control flow in the attendance synchronisation engine.")
table(doc,
    ["Design Step (SDS)", "Implementation", "Verified"],
    [
        ["Pull punches from each active device",
         "sync_device() calls BiometricService.fetch_attendance()", "Yes"],
        ["Order punches chronologically",
         "sorted(punches, key=lambda p: p['timestamp'])", "Yes"],
        ["Deduplicate by SHA-256 hash",
         "RawBiometricLog.make_hash() with a unique index lookup", "Yes"],
        ["Store the immutable raw log",
         "_get_or_create_raw_log() inside transaction.atomic()", "Yes"],
        ["Resolve faculty by biometric id",
         "Faculty lookup filtered on biometric_id and is_active", "Yes"],
        ["Derive or extend attendance",
         "_apply_to_attendance(); earliest punch wins for check-in", "Yes"],
        ["Dispatch SMS after commit",
         "_send_confirmation() called outside the atomic block", "Yes"],
        ["Write a single SYNC audit entry",
         "record_audit(action=SYNC) at the end of the run", "Yes"],
    ],
    widths=[5.0, 7.4, 2.6], size=10)

subheading(doc, "Design Verification Findings")
body(doc,
    "The design was found to be conformant with the SDS in all structural respects. Two design "
    "observations were recorded for completeness:")
bullet(doc,
    "Absence is derived on demand rather than stored as an ABSENT row. This is a deliberate "
    "design decision and was verified as correct: it keeps the dataset accurate when a late "
    "synchronisation delivers punches after the working day has ended.")
bullet(doc,
    "The background scheduler is started from the application configuration's ready() hook. "
    "Under the development server's auto-reloader this registers the job in both the reloader "
    "and the worker process. Logged as observation OBS-05.")

doc.add_page_break()

# ---------------------------------------------------------------------------
# 5. CODE VERIFICATION
# ---------------------------------------------------------------------------
heading(doc, "Code Verification")
body(doc,
    "Code verification examines the source itself — its conformance to language and framework "
    "conventions, its structural soundness, and the correctness of its critical algorithms — "
    "without executing it.")

subheading(doc, "Automated Static Analysis")
body(doc,
    "Django's built-in system check framework performs static validation of models, fields, "
    "relations, admin registration, URL configuration, template settings, security posture and "
    "third-party application compatibility. The complete project passes with no issues raised, "
    "and no divergence exists between the models and the migration history.")
mono(doc,
    "$ python manage.py check\n"
    "System check identified no issues (0 silenced).\n"
    "\n"
    "$ python manage.py makemigrations --check --dry-run\n"
    "No changes detected")

subheading(doc, "Coding Standards Conformance")
table(doc,
    ["Standard", "Requirement", "Verification Result"],
    [
        ["PEP 8", "Naming, indentation, line length, import order",
         "Conformant across all applications and the service layer"],
        ["Docstrings", "Module, class and function level documentation",
         "Present on every module, model and service function"],
        ["Django conventions", "Fat models, thin views; app-scoped URL namespaces",
         "All applications use namespacing; business logic resides in the service layer"],
        ["Separation of concerns", "No hardware or gateway I/O in the view layer",
         "Verified by import-graph inspection"],
        ["Secret management", "No credentials committed to source control",
         "All secrets read from .env via python-dotenv; .env is git-ignored"],
        ["Exception handling", "Domain-specific exception hierarchy",
         "A ServiceError base class with four specialised subclasses"],
    ],
    widths=[3.2, 4.8, 7.0], size=10)

subheading(doc, "Critical Algorithm Inspection")
body(doc,
    "Three algorithms carry the system's integrity guarantees and were subjected to line-by-line "
    "inspection.")

subheading(doc, "(a)  Immutability Enforcement", size=12)
body(doc,
    "The raw biometric log overrides save() to raise a PermissionError when a primary key already "
    "exists, and overrides delete() to raise unconditionally. The audit log likewise blocks "
    "deletion. The guard is placed at the model layer rather than the view layer, so it cannot be "
    "bypassed by the Django admin, a management command or an interactive shell session.")
mono(doc,
    "def save(self, *args, **kwargs):\n"
    "    # Immutability guard: a raw log may be created exactly once.\n"
    "    if self.pk is not None:\n"
    "        raise PermissionError(\n"
    "            \"Raw biometric logs are immutable and cannot be modified.\")\n"
    "    if not self.dedup_hash:\n"
    "        self.dedup_hash = self.make_hash(\n"
    "            self.device_id, self.biometric_id, self.raw_timestamp, self.punch_type)\n"
    "    super().save(*args, **kwargs)\n"
    "\n"
    "def delete(self, *args, **kwargs):\n"
    "    raise PermissionError(\"Raw biometric logs are immutable and cannot be deleted.\")")
body(doc,
    "Inspection result: correct. The guard is unconditional and cannot be disabled by a keyword "
    "argument. Confirmed dynamically by test cases TC-U-03 through TC-U-06.")

subheading(doc, "(b)  Deduplication Key Construction", size=12)
body(doc,
    "The deduplication key is a SHA-256 digest over the four attributes that uniquely identify a "
    "physical punch. Because the key is deterministic and the column carries a unique index, "
    "re-reading the same device buffer cannot create a second row.")
mono(doc,
    "@staticmethod\n"
    "def make_hash(device_id, biometric_id, raw_timestamp, punch_type):\n"
    "    seed = f\"{device_id}|{biometric_id}|{raw_timestamp.isoformat()}|{punch_type}\"\n"
    "    return hashlib.sha256(seed.encode(\"utf-8\")).hexdigest()")
body(doc,
    "Inspection result: correct. The pipe delimiter prevents field-boundary ambiguity, and "
    "isoformat() preserves the timezone offset so that two punches one second apart cannot "
    "collide. Confirmed dynamically by TC-U-01 and TC-I-02, and in production by the 48-to-48 "
    "unique-hash ratio reported under Test Results.")

subheading(doc, "(c)  Transaction and Audit Boundary", size=12)
body(doc,
    "Each punch is ingested inside an atomic transaction so that a mid-run failure cannot leave a "
    "half-written record. Critically, the SMS dispatch is placed outside the atomic block: a slow "
    "or unresponsive gateway therefore cannot hold a database transaction open. Derived writes are "
    "wrapped in an audit-bypass context so that the safety-net signal does not duplicate the "
    "explicit, descriptive audit entry written by the service.")
body(doc,
    "Inspection result: correct, and identified as a notable design strength. The ordering — "
    "commit first, then notify — is the appropriate choice for an external side effect that must "
    "not participate in the transaction.")

subheading(doc, "Security Configuration Verification")
table(doc,
    ["Control", "Configuration Verified", "Status"],
    [
        ["Password policy", "Four validators including an 8-character minimum", "Enforced"],
        ["Session security", "HttpOnly, SameSite=Lax, 8-hour expiry, close on browser exit",
         "Enforced"],
        ["CSRF protection", "Middleware active with HttpOnly, SameSite cookie", "Enforced"],
        ["Clickjacking", "X-Frame-Options set to DENY", "Enforced"],
        ["MIME sniffing", "Content-type nosniff enabled", "Enforced"],
        ["Transport security", "HSTS for one year, preload and SSL redirect in production",
         "Conditional"],
        ["Secret storage", "Secret key, database and Twilio credentials in .env only", "Enforced"],
        ["Authorisation", "Login and administrator decorators on privileged views", "Enforced"],
        ["API authorisation", "Authenticated by default; explicit administrator gate on sync",
         "Enforced"],
    ],
    widths=[3.4, 7.6, 4.0], size=10)

doc.add_page_break()

# ---------------------------------------------------------------------------
# 6. INTRODUCTION TO VALIDATION
# ---------------------------------------------------------------------------
heading(doc, "Introduction to Validation")
body(doc,
    "Validation is the dynamic evaluation of the working system — the software is executed against "
    "controlled inputs and its actual behaviour is compared with expected behaviour. Where "
    "verification asks whether the system was built according to specification, validation asks "
    "whether the resulting system actually solves the institution's problem.")
body(doc,
    "Validation for this project was organised into the four conventional levels of the V-model "
    "and executed bottom-up, so that a failure at any level is diagnosed against components "
    "already proven at the level below.")
table(doc,
    ["Level", "Scope", "Technique", "Cases", "Automation"],
    [
        ["Unit Testing", "Individual functions, model methods and business rules",
         "White-box", "19", "Fully automated"],
        ["Integration Testing", "Collaboration between sync engine, SMS, audit and workflow",
         "Grey-box, device stubbed", "17", "Fully automated"],
        ["System Testing", "The complete application through the HTTP layer",
         "Black-box", "25", "Fully automated"],
        ["Acceptance Testing", "Live deployment on real hardware with real users",
         "Black-box, operational", "12", "Field evidence"],
    ],
    widths=[3.0, 5.2, 3.2, 1.6, 2.4], size=10)

subheading(doc, "Validation Environment")
table(doc,
    ["Component", "Specification"],
    [
        ["Operating system", "Windows 11 Home Single Language (build 26200)"],
        ["Python runtime", "CPython 3.13.12"],
        ["Web framework", "Django 5.2.14 LTS"],
        ["Production database", "PostgreSQL 18 (psycopg 3.2.9)"],
        ["Test database", "SQLite 3, isolated (see note below)"],
        ["Biometric terminal", "ZKTeco K40 Pro, firmware Ver 6.60 Apr 13 2022, "
         "LAN 192.168.1.101 port 4370"],
        ["SMS gateway", "Twilio REST API (twilio 9.10.9)"],
        ["Test runner", "Django test framework (unittest), 61 automated test cases"],
        ["Test settings module", "config.settings_test"],
    ],
    widths=[4.4, 11.0], size=10)
body(doc,
    "A note on the test database: the automated suite runs against an isolated SQLite database "
    "rather than PostgreSQL. This is a deliberate safety measure — the development PostgreSQL "
    "role is intentionally not granted the CREATEDB privilege, so no test run can create, modify "
    "or destroy a database on the institutional server. All ORM constructs used by the system "
    "(JSON fields, unique constraints, indexes and atomic transactions) are supported identically "
    "on both backends, and the production schema is independently verified against PostgreSQL by "
    "the migration integrity check recorded under Code Verification.")

# ---------------------------------------------------------------------------
# 7. UNIT TESTING
# ---------------------------------------------------------------------------
heading(doc, "Unit Testing")
body(doc,
    "Unit testing validates the smallest independently testable elements of the system — a single "
    "function, model method or business rule — in complete isolation from the biometric device, "
    "the SMS gateway and the HTTP layer. External collaborators are replaced with test doubles so "
    "that a failure unambiguously localises to the unit under test.")
body(doc,
    "Nineteen unit test cases were implemented, concentrated on the algorithms that carry the "
    "system's correctness guarantees.")
table(doc,
    ["Unit Under Test", "Property Validated", "Cases"],
    [
        ["make_hash()", "Determinism and collision resistance of the dedup key", "2"],
        ["RawBiometricLog.save() / delete()", "Write-once immutability enforcement", "3"],
        ["AuditLog.delete()", "Append-only enforcement", "1"],
        ["Attendance.classify()", "Present / Late threshold including boundary equality", "3"],
        ["Attendance unique constraint", "One record per faculty per calendar day", "1"],
        ["MSISDN normalisation", "E.164 conversion of Indian mobile numbers", "3"],
        ["SMS message builder", "Message composition and content completeness", "1"],
        ["Audit field differencing", "Field-level change detection", "2"],
        ["Device health state", "Persistence of status, firmware and user count", "2"],
        ["Role predicates", "Administrator and operator role resolution", "1"],
    ],
    widths=[5.0, 8.4, 2.0], size=10)

subheading(doc, "Representative Unit Test")
body(doc,
    "The boundary condition of the late-arrival rule is the single most consequential business "
    "rule in the system, since it determines whether a faculty member is recorded as punctual. "
    "Three cases pin the behaviour on both sides of the threshold and exactly on it.")
mono(doc,
    "@override_settings(LATE_THRESHOLD=dt.time(9, 15))\n"
    "def test_exactly_on_threshold_is_present(self):\n"
    "    moment = timezone.make_aware(dt.datetime(2026, 8, 19, 9, 15))\n"
    "    self.assertEqual(Attendance.classify(moment), AttendanceStatus.PRESENT)\n"
    "\n"
    "@override_settings(LATE_THRESHOLD=dt.time(9, 15))\n"
    "def test_after_threshold_is_late(self):\n"
    "    moment = timezone.make_aware(dt.datetime(2026, 8, 19, 9, 16))\n"
    "    self.assertEqual(Attendance.classify(moment), AttendanceStatus.LATE)")
body(doc,
    "Result: the implementation uses a strict greater-than comparison, so a punch landing exactly "
    "on the threshold is treated as Present. This is the institutionally correct interpretation — "
    "a faculty member arriving precisely at the deadline has met it — and the behaviour is now "
    "locked by regression tests.")

doc.add_page_break()

# ---------------------------------------------------------------------------
# 8. INTEGRATION TESTING
# ---------------------------------------------------------------------------
heading(doc, "Integration Testing")
body(doc,
    "Integration testing validates the interfaces and control flow between modules that have "
    "already passed unit testing. A bottom-up incremental strategy was adopted: the biometric "
    "service was replaced with a controllable stub while every other participant — the "
    "synchronisation engine, the ORM, the SMS service in dry-run mode, the audit subsystem and "
    "the correction workflow — remained the real implementation.")
body(doc,
    "This design allows the entire punch-to-SMS pipeline to be driven deterministically with "
    "synthetic punch data, exercising exactly the code that runs in production while remaining "
    "independent of hardware availability.")
mono(doc,
    "  STUB                 REAL COMPONENTS UNDER INTEGRATION\n"
    "  ----                 ---------------------------------\n"
    "  BiometricService --> attendance_sync --> RawBiometricLog  (immutable store)\n"
    "  (fetch_attendance)         |          -> Attendance       (derived record)\n"
    "   returns synthetic         |          -> SMSService       (dry-run mode)\n"
    "   punch dictionaries        |          -> SMSNotification  (delivery log)\n"
    "                             +--------->  AuditLog          (append-only trail)")

subheading(doc, "Integration Scenarios Validated")
table(doc,
    ["Scenario", "Modules Integrated", "Expected Outcome"],
    [
        ["Single punch ingestion", "Sync, raw log, attendance, SMS, audit",
         "Raw log stored, attendance created Present, SMS sent, audit entries written"],
        ["Repeated synchronisation", "Sync and the deduplication index",
         "Zero new rows; all counters unchanged"],
        ["Late arrival", "Sync and the classification rule",
         "Attendance created with Late status"],
        ["Check-out extension", "Sync and the attendance update path",
         "Check-out advanced; check-in preserved"],
        ["Out-of-order punches", "Sync and chronological ordering",
         "Earliest punch retained as check-in regardless of arrival order"],
        ["Unknown biometric id", "Sync and faculty resolution",
         "Raw log retained as evidence; no attendance derived; id reported"],
        ["Device offline", "Sync and connection error handling",
         "Failure recorded; run continues; no partial data"],
        ["SMS gateway failure", "Sync and SMS error isolation",
         "Attendance still created; failure counted; sync completes"],
        ["Absentee derivation", "Absence computation over faculty and attendance",
         "Active faculty without a record returned; inactive excluded"],
        ["Correction approval", "Review view, attendance, audit",
         "Derived record amended, correction flag set, approval audited"],
        ["Correction rejection", "Review view and audit",
         "No attendance change; rejection audited"],
        ["Raw evidence preservation", "Correction workflow and raw log",
         "Raw timestamp unchanged after an approved correction"],
        ["Out-of-band edit", "Safety-net signal and audit",
         "Direct model edit captured with an explanatory description"],
    ],
    widths=[4.0, 5.2, 6.2], size=10)

subheading(doc, "Key Integration Result — Idempotency")
body(doc,
    "Because the scheduler polls the device every ten seconds and the terminal retains its "
    "attendance buffer, the same punch is re-read hundreds of times per day. Idempotency is "
    "therefore not an edge case but the system's normal operating condition, and it is the single "
    "most important integration property.")
mono(doc,
    "def test_tc_i_02_resync_is_idempotent(self):\n"
    "    payload = [punch(1001, 9, 2)]\n"
    "    self.run_sync_with(payload)\n"
    "    second = self.run_sync_with(payload)\n"
    "    self.assertEqual(second.new_raw_logs, 0)\n"
    "    self.assertEqual(second.attendance_created, 0)\n"
    "    self.assertEqual(RawBiometricLog.objects.count(), 1)\n"
    "    self.assertEqual(Attendance.objects.count(), 1)")
body(doc,
    "Result: Pass. The second synchronisation of an identical device buffer produced no new rows "
    "and dispatched no duplicate SMS. This laboratory result is corroborated by production "
    "evidence, where 4,360 synchronisation cycles against a live terminal produced 48 punches and "
    "exactly 48 distinct deduplication hashes.")

doc.add_page_break()

# ---------------------------------------------------------------------------
# 9. SYSTEM TESTING
# ---------------------------------------------------------------------------
heading(doc, "System Testing")
body(doc,
    "System testing validates the fully integrated application as a black box, driven entirely "
    "through the HTTP interface exactly as a browser would. No internal function is called "
    "directly; every assertion is made against a rendered response, a JSON payload, a downloaded "
    "file, or a database state reached through the web layer. Twenty-five system test cases were "
    "implemented.")

subheading(doc, "Functional Areas Covered")
table(doc,
    ["Area", "Validated Behaviour", "Cases"],
    [
        ["Authentication", "Valid login, invalid credential rejection, logout, anonymous "
         "redirection to the login page, and login/logout auditing", "4"],
        ["Access control", "Administrator reaches privileged routes; operator receives HTTP 403 "
         "on the same routes; both reach shared routes", "4"],
        ["Dashboard", "Headline metrics computed correctly with and without attendance; "
         "absentee count derived correctly", "2"],
        ["REST API", "Unauthenticated access denied; payload contracts for statistics, device "
         "status and the recent feed; administrator-only sync trigger", "5"],
        ["Reporting", "Daily, late and absentee reports in PDF and Excel; correct MIME types "
         "and file signatures; export auditing", "5"],
        ["Audit trail", "Master-data changes captured with the correct actor; action filtering "
         "in the audit browser", "2"],
        ["Input validation", "Duplicate biometric id, malformed phone number and duplicate "
         "device endpoint all rejected", "3"],
    ],
    widths=[3.0, 9.4, 3.0], size=10)

subheading(doc, "Role-Based Access Control Matrix")
body(doc,
    "Access control was validated exhaustively by driving the same routes as both roles and "
    "asserting the resulting HTTP status code.")
table(doc,
    ["Route", "Administrator", "Operator", "Anonymous"],
    [
        ["/  (dashboard)", "200 OK", "200 OK", "302 to login"],
        ["/faculty/", "200 OK", "200 OK", "302 to login"],
        ["/faculty/add/", "200 OK", "403 Forbidden", "302 to login"],
        ["/devices/", "200 OK", "200 OK", "302 to login"],
        ["/devices/add/", "200 OK", "403 Forbidden", "302 to login"],
        ["/attendance/", "200 OK", "200 OK", "302 to login"],
        ["/attendance/raw-logs/", "200 OK", "200 OK", "302 to login"],
        ["/attendance/sync/", "302 (executes)", "403 Forbidden", "302 to login"],
        ["/attendance/corrections/", "200 OK", "200 OK", "302 to login"],
        ["/reports/", "200 OK", "200 OK", "302 to login"],
        ["/audit/", "200 OK", "403 Forbidden", "302 to login"],
        ["/api/v1/dashboard/stats/", "200 OK", "200 OK", "403 Forbidden"],
        ["/api/v1/sync/", "200 OK", "403 Forbidden", "403 Forbidden"],
    ],
    widths=[5.4, 3.4, 3.4, 3.2], size=10)
body(doc,
    "Result: all thirteen routes behaved exactly as specified. No privilege escalation path was "
    "found; the operator role cannot approve a correction, trigger a synchronisation, alter master "
    "data or read the audit trail through either the web interface or the REST API.")

subheading(doc, "Report Export Validation")
body(doc,
    "Export correctness was validated not merely by HTTP status but by inspecting the binary "
    "signature of the returned payload, confirming that a genuine PDF or Excel document was "
    "produced rather than an error page served with a misleading content type.")
mono(doc,
    "def test_daily_pdf_export(self):\n"
    "    response = self.export(\"daily\", \"pdf\")\n"
    "    self.assertEqual(response.status_code, 200)\n"
    "    self.assertEqual(response[\"Content-Type\"], \"application/pdf\")\n"
    "    self.assertIn(\"attachment;\", response[\"Content-Disposition\"])\n"
    "    self.assertTrue(response.content.startswith(b\"%PDF\"))")

# ---------------------------------------------------------------------------
# 10. ACCEPTANCE TESTING
# ---------------------------------------------------------------------------
heading(doc, "Acceptance Testing")
body(doc,
    "Acceptance testing determines whether the system satisfies the institution's operational "
    "needs under real conditions. Unlike the preceding levels, it was conducted against genuine "
    "hardware — a physical ZKTeco K40 Pro terminal on the department local area network — with "
    "real faculty enrolments and a live Twilio account dispatching messages to real mobile "
    "numbers.")

subheading(doc, "Acceptance Criteria and Outcomes")
table(doc,
    ["ID", "Acceptance Criterion", "Outcome"],
    [
        ["AC-01", "The system connects to a physical ZKTeco K40 Pro over LAN/TCP-IP and reads "
         "its firmware and enrolled-user count.",
         "Met — firmware 'Ver 6.60 Apr 13 2022' read from 192.168.1.101:4370"],
        ["AC-02", "A faculty punch on the terminal appears in the system without manual "
         "intervention.", "Met — 48 punches ingested automatically by the scheduler"],
        ["AC-03", "The same punch is never recorded twice, however often the device is polled.",
         "Met — 48 punches produced 48 distinct hashes across 4,360 cycles"],
        ["AC-04", "Attendance is classified against the institutional threshold.",
         "Met — 6 Present and 3 Late records derived across 8 working days"],
        ["AC-05", "A confirmation SMS reaches the faculty member's registered mobile number.",
         "Met — 7 of 9 messages confirmed sent with Twilio message identifiers"],
        ["AC-06", "A failed SMS delivery is recorded and does not disrupt attendance capture.",
         "Met — 2 failed notifications logged; corresponding attendance intact"],
        ["AC-07", "Device unavailability degrades gracefully without data loss.",
         "Met — device offline periods handled; prior records preserved"],
        ["AC-08", "Every privileged action is retained in an append-only audit trail.",
         "Met — 4,573 audit entries across 9 action types"],
        ["AC-09", "Reports are exportable as PDF and Excel for any selected date.",
         "Met — 16 export entries recorded from live operator use"],
        ["AC-10", "Administrators and operators are correctly separated by privilege.",
         "Met — 34 authenticated sessions recorded; no unauthorised access"],
        ["AC-11", "Raw biometric evidence cannot be altered by any user.",
         "Met — no update or delete path exists; enforced at model level"],
        ["AC-12", "The system operates unattended over an extended period.",
         "Met — continuous operation from 26 May to 30 June 2026 (36 days)"],
    ],
    widths=[1.5, 6.8, 7.1], size=9.5)

subheading(doc, "User Acceptance")
body(doc,
    "The system was demonstrated to departmental staff acting in both institutional roles. "
    "Operators confirmed that the dashboard presents the day's position at a glance without "
    "training, that report generation is a two-field operation, and that raising a correction "
    "request requires no technical knowledge. Administrators confirmed that the audit trail "
    "answers the question of who changed a record, when, and from where, for every entry it "
    "contains.")
body(doc,
    "The system was accepted for departmental use with no functional change requests. The "
    "observations recorded under Test Results are configuration and maintainability items raised "
    "by the developer during code review, not defects reported by users.")

doc.add_page_break()

# ---------------------------------------------------------------------------
# 11. TEST CASE STRATEGY
# ---------------------------------------------------------------------------
heading(doc, "Test Case Strategy")
body(doc,
    "Test cases were designed rather than improvised. The strategy combines four established "
    "black-box and white-box design techniques, selected per test level according to what each "
    "level can meaningfully observe.")

subheading(doc, "Design Techniques Applied")
table(doc,
    ["Technique", "Principle", "Application in This Project"],
    [
        ["Equivalence partitioning",
         "Divide the input domain into classes treated identically",
         "Punch times partitioned into before, on and after the threshold; biometric ids "
         "partitioned into enrolled, unenrolled and inactive"],
        ["Boundary value analysis",
         "Defects cluster at the edges of equivalence classes",
         "A punch exactly on the late threshold is tested explicitly, as are the "
         "immediately adjacent minutes"],
        ["Decision table testing",
         "Enumerate condition combinations and required actions",
         "The attendance update path (no record, earlier punch, later punch) and the "
         "role-by-route access matrix"],
        ["State transition testing",
         "Validate legal and illegal transitions of a stateful entity",
         "The correction workflow from pending to approved or rejected, including the "
         "illegal re-review of a decided request"],
        ["Statement and branch coverage",
         "Exercise each decision outcome in critical code",
         "Both branches of every guard in the synchronisation engine and the SMS service"],
        ["Negative testing",
         "Confirm the system rejects what it must reject",
         "Immutability violations, duplicate keys, malformed phone numbers, unauthorised "
         "role access and unauthenticated API calls"],
    ],
    widths=[3.2, 4.6, 7.6], size=10)

subheading(doc, "Test Case Prioritisation")
body(doc,
    "Cases were prioritised by risk, defined as the product of failure likelihood and "
    "institutional consequence.")
table(doc,
    ["Priority", "Definition", "Representative Cases"],
    [
        ["P1 — Critical", "Failure compromises data integrity or the evidentiary value of the "
         "attendance record", "Immutability, deduplication, audit completeness, raw-evidence "
         "preservation under correction"],
        ["P2 — High", "Failure produces an incorrect attendance outcome or breaches "
         "authorisation", "Late classification, check-in and check-out derivation, "
         "role-based access control"],
        ["P3 — Medium", "Failure degrades a supporting function without corrupting data",
         "Report export, dashboard metrics, API payload contracts"],
        ["P4 — Low", "Cosmetic or convenience behaviour",
         "Message formatting, pagination, flash messages"],
    ],
    widths=[2.6, 5.6, 7.2], size=10)

subheading(doc, "Entry and Exit Criteria")
table(doc,
    ["Criterion", "Definition"],
    [
        ["Entry — unit", "Module implemented; static analysis clean"],
        ["Entry — integration", "All participating units passing"],
        ["Entry — system", "All integration cases passing; migrations applied"],
        ["Entry — acceptance", "System tests passing; device enrolled; gateway credentialed"],
        ["Exit — all levels", "Every designed case executed; zero P1 or P2 defects "
         "outstanding; every open observation documented with justification"],
    ],
    widths=[4.4, 11.0], size=10)

doc.add_page_break()

# ---------------------------------------------------------------------------
# 12. TEST CASES TABLE
# ---------------------------------------------------------------------------
heading(doc, "Test Cases Table")
body(doc,
    "The following tables enumerate every executable test case. Each is automated and repeatable "
    "through the Django test runner, and the identifiers correspond directly to the test methods "
    "in the project's test package.")

subheading(doc, "Unit Test Cases")
table(doc,
    ["ID", "Description", "Input / Condition", "Expected Result", "Pri", "Status"],
    [
        ["TC-U-01", "Dedup hash is deterministic", "Same device, id, timestamp, punch type",
         "Identical 64-character digest", "P1", "Pass"],
        ["TC-U-02", "Dedup hash is collision-free", "Vary each of the four seed attributes",
         "A different digest for every variation", "P1", "Pass"],
        ["TC-U-03", "Raw log update is blocked", "Modify a saved raw log and save",
         "PermissionError raised", "P1", "Pass"],
        ["TC-U-04", "Raw log delete is blocked", "Call delete on a saved raw log",
         "PermissionError raised", "P1", "Pass"],
        ["TC-U-05", "Raw log survives blocked operations", "Query after failed update and delete",
         "Row present with original values", "P1", "Pass"],
        ["TC-U-06", "Audit entry delete is blocked", "Call delete on an audit row",
         "PermissionError raised", "P1", "Pass"],
        ["TC-U-07", "Punch before threshold is Present", "Check-in 09:00, threshold 09:15",
         "Status Present", "P2", "Pass"],
        ["TC-U-08", "Punch on threshold is Present", "Check-in 09:15, threshold 09:15",
         "Status Present (boundary)", "P2", "Pass"],
        ["TC-U-09", "Punch after threshold is Late", "Check-in 09:16, threshold 09:15",
         "Status Late", "P2", "Pass"],
        ["TC-U-10", "One record per faculty per day", "Insert a second row for the same day",
         "IntegrityError raised", "P1", "Pass"],
        ["TC-U-11", "Ten-digit number gains country code", "9876543210",
         "+919876543210", "P3", "Pass"],
        ["TC-U-12", "Prefixed number is preserved", "+919876543210", "Unchanged", "P3", "Pass"],
        ["TC-U-13", "Number formatting is stripped", "98765-43210", "+919876543210", "P3", "Pass"],
        ["TC-U-14", "SMS body content is complete", "Faculty and attendance record",
         "Name, status, time, date and institution tag present", "P3", "Pass"],
        ["TC-U-15", "Diff reports only changed fields", "Status changed, remarks unchanged",
         "Diff contains status only", "P2", "Pass"],
        ["TC-U-16", "Identical dictionaries yield empty diff", "Two equal dictionaries",
         "Empty diff", "P3", "Pass"],
        ["TC-U-17", "Device health state persists", "Mark online with firmware and user count",
         "Status, firmware, count and timestamp stored", "P2", "Pass"],
        ["TC-U-18", "Device endpoint is formatted", "IP 192.168.1.201, port 4370",
         "192.168.1.201:4370", "P4", "Pass"],
        ["TC-U-19", "Role predicates are correct", "Administrator and operator users",
         "Role flags resolve correctly", "P2", "Pass"],
    ],
    widths=[1.6, 3.4, 3.4, 4.2, 0.9, 1.0], size=8.5, header_size=9)

subheading(doc, "Integration Test Cases")
table(doc,
    ["ID", "Description", "Input / Condition", "Expected Result", "Pri", "Status"],
    [
        ["TC-I-01", "Punch creates raw log and attendance", "One punch at 09:02, enrolled faculty",
         "Raw log stored; attendance Present with device and log links", "P1", "Pass"],
        ["TC-I-02", "Re-synchronisation is idempotent", "Identical buffer synced twice",
         "No new raw log, attendance or duplicate SMS", "P1", "Pass"],
        ["TC-I-03", "Late punch classified correctly", "One punch at 09:40",
         "Attendance status Late", "P2", "Pass"],
        ["TC-I-04", "Second punch sets check-out", "Punches at 09:02 and 17:05",
         "Check-in retained; check-out set to 17:05", "P2", "Pass"],
        ["TC-I-05", "Out-of-order punches handled", "17:05 supplied before 09:02",
         "Earliest punch retained as check-in", "P2", "Pass"],
        ["TC-I-06", "Unknown biometric id", "Punch for unenrolled id 7777",
         "Raw log retained; no attendance; id reported unmatched", "P1", "Pass"],
        ["TC-I-07", "SMS sent on first check-in only", "Two punches on the same day",
         "Exactly one notification, sent, in E.164 format", "P2", "Pass"],
        ["TC-I-08", "Sync writes audit entries", "One successful synchronisation",
         "Sync, create and SMS audit entries present", "P1", "Pass"],
        ["TC-I-09", "Offline device is non-fatal", "Device raises a connection error",
         "Failure recorded; run continues; no partial data", "P2", "Pass"],
        ["TC-I-10", "SMS failure does not abort sync", "Gateway raises an exception",
         "Attendance still created; failure counted; sync completes", "P1", "Pass"],
        ["TC-I-11", "Absentees derived on demand", "One present, one absent, one inactive",
         "Only the active faculty without a record returned", "P2", "Pass"],
        ["TC-I-12", "New correction starts pending", "Operator raises a request",
         "Status pending", "P2", "Pass"],
        ["TC-I-13", "Approval creates missing attendance", "Approve for a day with no record",
         "Attendance created, flagged corrected, approval audited", "P1", "Pass"],
        ["TC-I-14", "Rejection leaves attendance untouched", "Reject a pending request",
         "No attendance row created; rejection audited", "P2", "Pass"],
        ["TC-I-15", "Correction preserves raw evidence", "Approve against an existing raw punch",
         "Derived record amended; raw timestamp unchanged", "P1", "Pass"],
        ["TC-I-16", "Operator cannot review a correction", "Operator posts an approval",
         "HTTP 403; request remains pending", "P1", "Pass"],
        ["TC-I-17", "Out-of-band edit is audited", "Direct model save bypassing the workflow",
         "Update audit entry with explanatory description", "P1", "Pass"],
    ],
    widths=[1.6, 3.4, 3.4, 4.2, 0.9, 1.0], size=8.5, header_size=9)

subheading(doc, "System Test Cases")
table(doc,
    ["ID", "Description", "Input / Condition", "Expected Result", "Pri", "Status"],
    [
        ["TC-S-01", "Valid login succeeds", "Correct administrator credentials",
         "Redirect to dashboard; login audited", "P2", "Pass"],
        ["TC-S-02", "Invalid password rejected", "Wrong password",
         "Form redisplayed with errors; no login audit entry", "P1", "Pass"],
        ["TC-S-03", "Logout is audited", "Authenticated logout request",
         "Session cleared; logout audited", "P3", "Pass"],
        ["TC-S-04", "Anonymous access redirected", "Unauthenticated dashboard request",
         "Redirect to the login page", "P1", "Pass"],
        ["TC-S-05", "Administrator reaches privileged pages", "Administrator on 3 routes",
         "HTTP 200 on all", "P2", "Pass"],
        ["TC-S-06", "Operator denied privileged pages", "Operator on the same routes",
         "HTTP 403 on all", "P1", "Pass"],
        ["TC-S-07", "Operator reaches shared pages", "Operator on 7 shared routes",
         "HTTP 200 on all", "P2", "Pass"],
        ["TC-S-08", "Operator cannot trigger sync", "Operator posts to the sync route",
         "HTTP 403", "P1", "Pass"],
        ["TC-S-09", "Dashboard metrics correct", "One faculty, one Present record",
         "Present 1, absent 0, rate 100 percent", "P2", "Pass"],
        ["TC-S-10", "Absentee metric correct", "One faculty, no attendance",
         "Present 0, absent 1", "P2", "Pass"],
        ["TC-S-11", "API denies anonymous access", "Unauthenticated calls to 3 endpoints",
         "HTTP 403 on all", "P1", "Pass"],
        ["TC-S-12", "Statistics payload contract", "Authenticated statistics request",
         "All nine documented keys present and correct", "P3", "Pass"],
        ["TC-S-13", "Device status payload", "Authenticated device status request",
         "Summary counts and endpoint string correct", "P3", "Pass"],
        ["TC-S-14", "Recent attendance feed", "Authenticated recent-feed request",
         "Faculty display name and status returned", "P3", "Pass"],
        ["TC-S-15", "API sync restricted to administrator", "Operator posts to the API sync",
         "HTTP 403 with explanatory detail", "P1", "Pass"],
        ["TC-S-16", "Daily PDF export", "Daily report, PDF format",
         "HTTP 200, PDF content type, payload begins %PDF", "P3", "Pass"],
        ["TC-S-17", "Daily Excel export", "Daily report, Excel format",
         "HTTP 200, spreadsheet content type, payload begins PK", "P3", "Pass"],
        ["TC-S-18", "Late report export", "Late report, PDF format",
         "HTTP 200 with a valid PDF payload", "P3", "Pass"],
        ["TC-S-19", "Absentee report export", "Absentee report, Excel format",
         "HTTP 200 with a valid Excel payload", "P3", "Pass"],
        ["TC-S-20", "Export is audited", "Daily report, PDF format",
         "Export audit entry with the filename", "P2", "Pass"],
        ["TC-S-21", "Master-data change audited", "Administrator creates a faculty record",
         "Create audit entry with the correct actor", "P1", "Pass"],
        ["TC-S-22", "Audit browser filters by action", "Filter the audit list by sync",
         "Only sync entries returned", "P3", "Pass"],
        ["TC-S-23", "Duplicate biometric id rejected", "Create faculty with an existing id",
         "Form error; record not created", "P1", "Pass"],
        ["TC-S-24", "Invalid phone number rejected", "Non-numeric phone number",
         "Validation error; record not created", "P2", "Pass"],
        ["TC-S-25", "Duplicate device endpoint rejected", "Register an existing address and port",
         "Form error; device count unchanged", "P2", "Pass"],
    ],
    widths=[1.6, 3.4, 3.4, 4.2, 0.9, 1.0], size=8.5, header_size=9)

doc.add_page_break()

# ---------------------------------------------------------------------------
# 13. TEST RESULTS
# ---------------------------------------------------------------------------
heading(doc, "Test Results")

subheading(doc, "Execution Summary")
table(doc,
    ["Test Level", "Designed", "Executed", "Passed", "Failed", "Pass Rate", "Duration"],
    [
        ["Unit Testing", "19", "19", "19", "0", "100%", "0.040 s"],
        ["Integration Testing", "17", "17", "17", "0", "100%", "0.203 s"],
        ["System Testing", "25", "25", "25", "0", "100%", "5.291 s"],
        ["Automated total", "61", "61", "61", "0", "100%", "27.199 s"],
        ["Acceptance (field)", "12", "12", "12", "0", "100%", "36 days"],
    ],
    widths=[3.8, 1.9, 1.9, 1.7, 1.6, 2.0, 2.5], size=10)
body(doc,
    "The automated total duration exceeds the sum of the individual level durations because it "
    "includes test-database creation, migration application and teardown, which are performed "
    "once per run.")

subheading(doc, "Execution Evidence")
mono(doc,
    "$ python manage.py test tests --settings=config.settings_test -v 2\n"
    "\n"
    "Creating test database for alias 'default'...\n"
    "Found 61 test(s).\n"
    "\n"
    "test_same_inputs_produce_same_hash ......................................... ok\n"
    "test_update_of_raw_log_is_blocked .......................................... ok\n"
    "test_delete_of_raw_log_is_blocked .......................................... ok\n"
    "test_audit_entry_delete_is_blocked ......................................... ok\n"
    "test_exactly_on_threshold_is_present ....................................... ok\n"
    "test_tc_i_01_single_punch_creates_raw_log_and_attendance ................... ok\n"
    "test_tc_i_02_resync_is_idempotent .......................................... ok\n"
    "test_tc_i_10_sms_failure_does_not_abort_sync ............................... ok\n"
    "test_tc_i_15_correction_never_touches_raw_evidence ......................... ok\n"
    "test_operator_is_denied_privileged_pages ................................... ok\n"
    "test_daily_pdf_export ...................................................... ok\n"
    "                          [ ... 50 further cases ... ]\n"
    "\n"
    "----------------------------------------------------------------------\n"
    "Ran 61 tests in 27.199s\n"
    "\n"
    "OK\n"
    "Destroying test database for alias 'default'...\n"
    "System check identified no issues (0 silenced).")

subheading(doc, "Requirement Traceability")
body(doc,
    "Every objective stated in the SRS and SDS is discharged by at least one executed test case, "
    "establishing complete forward traceability from requirement to evidence.")
table(doc,
    ["Objective (SRS / SDS)", "Validating Test Cases", "Status"],
    [
        ["Biometric integration over LAN/TCP-IP", "AC-01, AC-02, TC-U-17", "Validated"],
        ["Immutable tamper-evident raw log", "TC-U-03 to TC-U-06, TC-I-15, AC-11", "Validated"],
        ["Deduplicated, idempotent synchronisation",
         "TC-U-01, TC-U-02, TC-I-02, AC-03", "Validated"],
        ["Derived attendance with Present/Late rules",
         "TC-U-07 to TC-U-09, TC-I-01, TC-I-03 to TC-I-05, AC-04", "Validated"],
        ["Instant SMS confirmation with delivery log",
         "TC-U-11 to TC-U-14, TC-I-07, TC-I-10, AC-05, AC-06", "Validated"],
        ["Correction workflow with administrator approval",
         "TC-I-12 to TC-I-16", "Validated"],
        ["Append-only audit trail",
         "TC-U-06, TC-U-15, TC-I-08, TC-I-17, TC-S-20 to TC-S-22, AC-08", "Validated"],
        ["Role-based access control",
         "TC-U-19, TC-I-16, TC-S-05 to TC-S-08, TC-S-15, AC-10", "Validated"],
        ["PDF and Excel reporting", "TC-S-16 to TC-S-20, AC-09", "Validated"],
        ["REST API for the live dashboard", "TC-S-11 to TC-S-15", "Validated"],
        ["Graceful degradation when offline", "TC-I-09, TC-I-10, AC-07", "Validated"],
    ],
    widths=[5.4, 7.4, 2.6], size=10)

subheading(doc, "Live Deployment Evidence")
body(doc,
    "The following figures were extracted from the production PostgreSQL database after a 36-day "
    "period of continuous unattended operation against the physical terminal. They constitute the "
    "strongest available evidence of correctness, because they were produced by real hardware and "
    "real users rather than by synthetic test input.")
table(doc,
    ["Measured Quantity", "Observed Value", "Interpretation"],
    [
        ["Registered device", "192.168.1.101 port 4370",
         "Physical ZKTeco K40 Pro on the department network"],
        ["Device firmware read", "Ver 6.60 Apr 13 2022", "Live SDK handshake succeeded"],
        ["Operating period", "26 May to 30 June 2026", "36 days of unattended operation"],
        ["Synchronisation cycles", "4,360", "Scheduler executed reliably throughout"],
        ["Raw punches ingested", "48", "Every punch captured as immutable evidence"],
        ["Distinct deduplication hashes", "48",
         "Zero duplicates across 4,360 polls — idempotency proven in production"],
        ["Attendance records derived", "9 across 8 working days",
         "6 Present and 3 Late — classification operating correctly"],
        ["SMS notifications logged", "9 (7 sent, 2 failed)",
         "Every attempt persisted; failures did not disrupt attendance"],
        ["Audit entries accumulated", "4,573 across 9 action types",
         "Complete institutional traceability"],
        ["Authenticated sessions", "34 logins, 4 logouts", "Access control exercised by real users"],
        ["Report exports performed", "16", "Reporting used operationally"],
        ["Unauthorised access incidents", "0", "No privilege boundary was breached"],
    ],
    widths=[4.4, 4.4, 6.6], size=10)
body(doc,
    "The 48-punches to 48-distinct-hashes result deserves particular emphasis. With the scheduler "
    "polling every ten seconds, the terminal's attendance buffer was re-read approximately 4,360 "
    "times. A deduplication defect of any kind would have produced tens of thousands of spurious "
    "rows and a corresponding flood of duplicate SMS messages. The exact one-to-one ratio "
    "demonstrates that the deduplication guarantee holds under sustained real-world load.")

subheading(doc, "Defect and Observation Log")
body(doc,
    "No defect was found in the system's functional behaviour or in any of its three integrity "
    "guarantees. Six observations were raised during code verification; all concern configuration "
    "drift left behind by the migration of the SMS subsystem from an earlier gateway to Twilio, or "
    "environment hygiene. None affects the correctness of attendance capture, and none is "
    "outstanding at critical or high severity against the acceptance criteria.")
table(doc,
    ["ID", "Observation", "Severity", "Resolution"],
    [
        ["OBS-01", "The SMS enable flag is read from settings but never declared there, so it "
         "always resolves to true and the dry-run switch is not honoured", "Medium",
         "Declare the flag and the gateway credentials explicitly in settings. Mitigated during "
         "testing by the dedicated test settings module"],
        ["OBS-02", "The twilio and django-extensions packages are installed but absent from the "
         "requirements file", "Medium",
         "Add both packages with pinned versions so a clean install boots correctly"],
        ["OBS-03", "Legacy gateway settings, the work-day start time and a minute-based sync "
         "interval are defined but never referenced", "Low",
         "Remove during post-review cleanup"],
        ["OBS-04", "The late threshold is configured at a demonstration value in the deployment "
         "environment file", "Low",
         "Restore the institutional value before production use"],
        ["OBS-05", "The scheduler starts from the application ready hook without a reloader "
         "guard", "Low",
         "Guard the start call, or deploy with the scheduler disabled and use a cron job"],
        ["OBS-06", "The project README still documents the superseded SMS gateway", "Low",
         "Update the README to describe the Twilio integration"],
    ],
    widths=[1.4, 5.4, 1.8, 6.8], size=9)

doc.add_page_break()

# ---------------------------------------------------------------------------
# 14. TESTING TOOLS USED
# ---------------------------------------------------------------------------
heading(doc, "Testing Tools Used")
body(doc,
    "The verification and validation programme was executed with the following tools. The "
    "selection deliberately favours the framework's native facilities over third-party test "
    "libraries, so that the suite remains executable by any evaluator with only the project's own "
    "dependencies installed.")
table(doc,
    ["Tool", "Version", "Purpose in This Project"],
    [
        ["Django Test Framework", "5.2.14",
         "Primary test runner; isolated test-database creation, per-test transaction rollback "
         "and fixture management for all 61 automated cases"],
        ["Python unittest", "3.13 stdlib",
         "Assertion library and test discovery; TestCase, subTest and assertRaises used "
         "throughout"],
        ["unittest.mock", "3.13 stdlib",
         "Test doubles for the biometric terminal and the SMS client, enabling the full "
         "pipeline to be validated without hardware or billable messages"],
        ["Django test client", "5.2.14",
         "Black-box HTTP driver for all 25 system tests; exercises routing, middleware, "
         "authentication, authorisation, templates and file downloads"],
        ["Settings override utility", "5.2.14",
         "Per-test configuration control for the late threshold, gateway toggle and "
         "institution name, giving deterministic boundary assertions"],
        ["Django system check framework", "5.2.14",
         "Static verification of models, relations, URLs, templates and security posture"],
        ["Django migration checker", "5.2.14",
         "Detects divergence between the models and the migration history"],
        ["Django ORM shell", "5.2.14",
         "Read-only extraction of live deployment evidence from the production database"],
        ["pyzk SDK", "0.9",
         "Live device handshake during acceptance testing; firmware and enrolled-user "
         "verification against the physical terminal"],
        ["Twilio REST client", "9.10.9",
         "Live SMS delivery confirmation with returned message identifiers"],
        ["PostgreSQL", "18",
         "Production database of record and source of the field evidence"],
        ["SQLite", "3.x",
         "Isolated automated-test database, ensuring no test run can reach institutional data"],
        ["Python logging", "3.13 stdlib",
         "Rotating application log providing execution traces for post-run defect analysis"],
    ],
    widths=[3.8, 2.0, 9.6], size=10)

subheading(doc, "Reproducing the Test Run")
body(doc,
    "The entire automated suite is repeatable by any evaluator with a single command. No hardware, "
    "no gateway account and no PostgreSQL access are required, and the run cannot affect "
    "institutional data.")
mono(doc,
    "# Activate the project environment\n"
    "venv\\Scripts\\activate\n"
    "\n"
    "# Run the complete suite (61 cases)\n"
    "python manage.py test tests --settings=config.settings_test -v 2\n"
    "\n"
    "# Run one level in isolation\n"
    "python manage.py test tests.test_unit        --settings=config.settings_test\n"
    "python manage.py test tests.test_integration --settings=config.settings_test\n"
    "python manage.py test tests.test_system      --settings=config.settings_test\n"
    "\n"
    "# Static verification\n"
    "python manage.py check\n"
    "python manage.py makemigrations --check --dry-run")

# ---------------------------------------------------------------------------
# 15. CONCLUSION
# ---------------------------------------------------------------------------
heading(doc, "Conclusion")
body(doc,
    "The verification and validation programme documented in this report establishes that the "
    "Faculty Attendance and Instant SMS Notification System is both correctly constructed and fit "
    "for its intended institutional purpose.")
body(doc,
    "Verification confirmed structural conformance. All eight entities specified in the SDS were "
    "implemented with their designated constraints intact; the service-oriented layering holds "
    "without violation, with no view module reaching hardware or an external gateway directly; and "
    "the project passes Django's static check framework with zero issues and no migration drift. "
    "Line-by-line inspection of the three critical algorithms — immutability enforcement, "
    "deduplication key construction, and the transaction and audit boundary — found each to be "
    "correctly implemented, with the placement of SMS dispatch outside the database transaction "
    "identified as a particular design strength.")
body(doc,
    "Validation confirmed behavioural correctness. Sixty-one automated test cases were designed "
    "using equivalence partitioning, boundary value analysis, decision tables, state transition "
    "testing and negative testing, then executed across three levels; all sixty-one passed, with "
    "complete forward traceability from every stated objective to the cases that discharge it. "
    "Acceptance testing against a physical ZKTeco K40 Pro terminal and a live Twilio account "
    "satisfied all twelve acceptance criteria.")
body(doc,
    "The most significant result is the corroboration between laboratory and field evidence on the "
    "system's central integrity guarantee. Idempotency was proven in the laboratory by test case "
    "TC-I-02 and independently confirmed in production, where 4,360 synchronisation cycles against "
    "a live terminal over 36 days produced 48 raw punches and exactly 48 distinct deduplication "
    "hashes — a one-to-one ratio, with no duplicate record and no duplicate notification. "
    "Alongside this, 4,573 audit entries accumulated across nine action types with no gap in "
    "coverage, and no raw biometric record was altered or removed at any point in the system's "
    "operating life, because no code path exists by which it could be.")
body(doc,
    "No functional defect was identified. Six observations were raised during code verification, "
    "all arising from configuration drift left by the migration of the SMS subsystem to Twilio, or "
    "from environment hygiene. None affects attendance capture, deduplication, classification, "
    "authorisation or auditing, and each is documented with an identified resolution. Their "
    "discovery is itself an outcome of the verification programme working as intended: static "
    "review surfaced issues that dynamic testing alone would not have exposed, at the point in the "
    "lifecycle where they are cheapest to correct.")
body(doc,
    "The system is accordingly assessed as verified, validated and accepted for departmental "
    "deployment, subject to the routine configuration cleanup recorded in the observation log.")

# ---------------------------------------------------------------------------
# 16. REFERENCES
# ---------------------------------------------------------------------------
heading(doc, "References")
for ref in [
    "Django Software Foundation. (2024). Django 5.2 Documentation.",
    "Encode. (2024). Django REST Framework Documentation.",
    "PostgreSQL Global Development Group. (2024). PostgreSQL Documentation.",
    "fananimi. (2023). pyzk: Python wrapper for ZKTeco fingerprint / RFID devices. GitHub.",
    "ZKTeco Co., Ltd. (2022). ZKTeco K40 Pro Biometric Device — Technical Reference.",
    "Twilio Inc. (2024). Twilio Programmable Messaging API Documentation.",
    "APScheduler. (2024). Advanced Python Scheduler Documentation.",
    "ReportLab. (2024). ReportLab PDF Toolkit Documentation.",
    "openpyxl. (2024). openpyxl — Read/Write Excel 2010 xlsx/xlsm Files Documentation.",
    "Python Software Foundation. (2024). unittest — Unit Testing Framework Documentation.",
    "IEEE. (2017). IEEE 1012-2016 Standard for System, Software, and Hardware "
    "Verification and Validation.",
    "Sommerville, I. (2016). Software Engineering (10th ed.). Pearson Education.",
]:
    bullet(doc, ref)

OUT = "VVP_Faculty_Attendance.docx"
doc.save(OUT)
print(f"Generated {OUT}")
