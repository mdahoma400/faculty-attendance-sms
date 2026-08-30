# Smart Faculty Attendance & Instant SMS Notification System

An institutional-grade attendance platform that integrates a **ZKTeco K40
biometric terminal** with a Django web application. The moment a faculty
member punches the device, the system records an immutable biometric log,
derives a human-meaningful attendance record, and dispatches an **instant SMS
confirmation** through the MSG91 gateway -- with a complete audit trail and
an administrator approval workflow for every correction.

This is a final-year MCA project built to demonstrate real backend
engineering: hardware integration, a service-oriented architecture, a
tamper-evident data model, background scheduling and reporting -- not a
CRUD-only exercise.

---

## 1. Key Features

- **Biometric integration** -- live LAN/TCP-IP communication with a ZKTeco
  K40 (port 4370) via the `pyzk` SDK, with connection retry and back-off.
- **Immutable raw logs** -- every device punch is stored as a write-once
  `RawBiometricLog` (SHA-256 deduplicated). It can never be edited or deleted,
  by anyone, forming the institution's tamper-evident source of truth.
- **Derived attendance** -- the readable `Attendance` record is computed from
  raw punches: the first punch opens a check-in and is classified
  `PRESENT`/`LATE` against a configurable threshold; later punches extend the
  check-out time.
- **Instant SMS confirmation** -- MSG91 flow-based delivery, with every
  attempt persisted to an `SMSNotification` log. A dry-run mode lets the full
  workflow be demonstrated without a live gateway account.
- **Correction approval workflow** -- corrections are never applied to raw
  data; an operator raises a request, an administrator approves/rejects it,
  and only then is the *derived* record amended -- all audited.
- **Audit trail** -- an append-only `AuditLog` captures every privileged
  action (logins, master-data changes, syncs, SMS, approvals, exports), with
  a `pre_save` signal as a safety net for out-of-band edits.
- **Background scheduler** -- APScheduler polls devices for new punches and
  runs health checks at configurable intervals.
- **Reporting** -- daily / late-arrival / absentee reports exportable as
  print-ready **PDF** (ReportLab) or styled **Excel** (pandas + openpyxl).
- **Role-based access** -- `ADMIN` and `OPERATOR` roles on a custom user
  model, enforced by decorators.
- **REST API** -- DRF endpoints power the live-refreshing dashboard.

---

## 2. Technology Stack

| Layer            | Technology                                    |
|------------------|-----------------------------------------------|
| Language         | Python 3.12 / 3.13                            |
| Web framework    | Django 5.2 LTS                                |
| API              | Django REST Framework                         |
| Database         | PostgreSQL (via `psycopg` 3.x)                |
| Biometric SDK    | `pyzk` (ZKTeco TCP/IP)                        |
| SMS gateway      | MSG91 (HTTP, `requests`)                      |
| Scheduling       | APScheduler                                   |
| Reporting        | ReportLab (PDF), pandas + openpyxl (Excel)    |
| Front end        | Django templates + Bootstrap 5                |
| Static serving   | WhiteNoise                                    |
| App server       | Gunicorn                                      |

### Why Django 5.2 LTS (and not 6.0)?

Django 6.0 is the latest release, but **5.2 is the current Long-Term Support
version**, with security and data-loss fixes guaranteed into 2028. For an
institutional system that records statutory attendance, predictable
multi-year support outweighs access to the newest features. This is a
deliberate production-stability decision, not an outdated dependency.

---

## 3. Architecture

```
                 ZKTeco K40 device  (LAN / TCP-IP : 4370)
                          |
                          v
        +---------------------------------------+
        |   services/biometric_service.py       |   pyzk wrapper, retries
        +---------------------------------------+
                          |
                          v
        +---------------------------------------+
        |   services/attendance_sync.py         |   the sync engine
        |   - dedup raw punches (SHA-256)        |
        |   - store immutable RawBiometricLog   |
        |   - derive / update Attendance        |
        |   - trigger SMS on new check-in       |
        +---------------------------------------+
              |               |              |
              v               v              v
     RawBiometricLog      Attendance     services/sms_service.py
       (immutable)        (derived)        -> MSG91 -> SMSNotification
                          |
            +-------------+--------------+
            v                            v
   AttendanceCorrectionRequest      services/report_service.py
   (admin approval workflow)         -> PDF / Excel
            |
            v
        AuditLog  <----  every privileged action, append-only
```

Two recurring background jobs (APScheduler) drive the live system:
`attendance-sync` (pull punches) and `device-healthcheck` (probe devices).
The same sync logic is also exposed as the `sync_attendance` management
command for cron-based deployments.

### Project layout

```
smart_attendance/
├── config/         project settings, root URLs, WSGI/ASGI
├── core/           shared base model + management commands
├── accounts/       custom user model, roles, authentication
├── audit/          immutable audit log, context middleware
├── devices/        biometric device registry + health
├── faculty/        faculty master data
├── attendance/     raw logs, attendance, corrections, SMS log
├── reports/        PDF / Excel report builder
├── dashboard/      institutional overview
├── api/            DRF endpoints for the live dashboard
├── services/       biometric, sync, SMS, scheduler, reporting
├── templates/      Bootstrap 5 server-rendered UI
└── static/         CSS / JS
```

### The immutability guarantee

`RawBiometricLog.save()` raises if a row already exists, and `delete()`
always raises -- raw punches are write-once at the model level. `AuditLog`
likewise blocks deletion. Corrections therefore *cannot* rewrite history;
they only adjust the derived `Attendance` record, through an approval
workflow, leaving the original evidence intact.

---

## 4. Prerequisites

- Python 3.12 or 3.13
- PostgreSQL 14+
- A ZKTeco K40 (or compatible) device on the LAN -- *optional*; the app runs
  and can be fully explored without one (sync simply finds no punches).
- An MSG91 account -- *optional*; leave `MSG91_ENABLED=False` for dry-run SMS.

---

## 5. Setup

### 5.1 Clone and create a virtual environment

```bash
cd smart_attendance
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
#source venv/Scripts/activate

pip install -r requirements.txt
```

### 5.2 Create the PostgreSQL database

```sql
CREATE DATABASE smart_attendance;
CREATE USER attendance_admin WITH PASSWORD 'your-db-password';
GRANT ALL PRIVILEGES ON DATABASE smart_attendance TO attendance_admin;
-- PostgreSQL 15+: also grant schema rights
\c smart_attendance
GRANT ALL ON SCHEMA public TO attendance_admin;
```

### 5.3 Configure environment variables

```bash
cp .env.example .env
```

Then edit `.env`:

| Variable | Purpose |
|----------|---------|
| `SECRET_KEY` | Django cryptographic key (use a long random string) |
| `DEBUG` | `True` for development, `False` in production |
| `ALLOWED_HOSTS` | Comma-separated hostnames |
| `DB_*` | PostgreSQL connection details |
| `MSG91_AUTH_KEY` / `MSG91_FLOW_ID` / `MSG91_SENDER_ID` | MSG91 credentials |
| `MSG91_ENABLED` | `False` = dry-run SMS (no gateway call) |
| `DEVICE_SYNC_INTERVAL_MINUTES` | How often to poll devices for punches |
| `DEVICE_HEALTHCHECK_INTERVAL_MINUTES` | How often to probe device health |
| `ENABLE_SCHEDULER` | `False` to disable in-process jobs (use cron instead) |
| `WORK_DAY_START` / `LATE_THRESHOLD` | Business rules for `LATE` classification |
| `INSTITUTION_NAME` / `INSTITUTION_SHORT` | Branding on the UI and reports |

### 5.4 Apply migrations and seed demo data

```bash
python manage.py migrate
python manage.py seed_demo
```

`seed_demo` creates an administrator (`admin` / `Admin@12345`), an operator
(`operator` / `Operator@12345`), a sample device and faculty records. It
**does not fabricate attendance** -- real punches only arrive from a
connected device through the sync engine.

### 5.5 Run

```bash
python manage.py runserver
```

Open <http://127.0.0.1:8000/> and sign in. (For production, collect static
files with `python manage.py collectstatic` and serve via Gunicorn.)

---

## 6. Daily Workflow

1. **Register devices** under *Devices* and run *Test Connection* to confirm
   reachability and read firmware / enrolled-user count.
2. **Add faculty** under *Faculty*, mapping each person's `biometric_id` to
   the numeric user id enrolled on the physical device.
3. **Attendance flows automatically** -- the scheduler pulls punches every
   few minutes; each new check-in is classified and an SMS confirmation is
   sent. Use *Sync Now* on the dashboard for an on-demand pull.
4. **Corrections** -- if a device was offline or a punch is missing, an
   operator raises a correction request; an administrator reviews it, and on
   approval the derived record is amended (raw evidence is untouched).
5. **Reports** -- generate daily, late-arrival or absentee reports as PDF or
   Excel for any date.
6. **Audit** -- administrators can review every privileged action under
   *Audit Trail*.

### Useful management commands

```bash
python manage.py sync_attendance     # manual / cron device sync
python manage.py seed_demo           # (re)seed master demo data
python manage.py createsuperuser     # additional admin account
```

---

## 7. REST API

All endpoints require an authenticated session.

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET  | `/api/v1/dashboard/stats/`   | Today's headline metrics |
| GET  | `/api/v1/devices/status/`    | Health of every device |
| GET  | `/api/v1/attendance/recent/` | Most recent check-ins |
| POST | `/api/v1/sync/`              | Trigger a sync (admin only) |

---

## 8. Security & Integrity Notes

- Secrets live only in `.env` (git-ignored) -- never in source control.
- Custom user model with `ADMIN` / `OPERATOR` roles; sensitive views are
  decorator-guarded.
- Raw biometric logs and audit entries are immutable at the model level.
- Production mode (`DEBUG=False`) enables secure cookies, HSTS and
  SSL-redirect hardening.
- Auditing is wrapped so a logging failure can never break a user request.

---

## 9. Author

**MDAHOMA Idrisse**
MCA student / Data Engineering Intern
BSc Computer Science (completed), currently pursuing MCA at T. John College,
affiliated with Bangalore University.
Specializes in Data Engineering, with hands-on experience in Python, Django,
Databricks, and Spark.

This project demonstrates biometric hardware integration, service-oriented
Django architecture, and a tamper-evident attendance data model.

