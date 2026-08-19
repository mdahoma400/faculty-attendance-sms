"""Test settings for the Smart Faculty Attendance System.

Inherits the full production configuration and overrides only what must not
touch live infrastructure during a verification run:

* the database is an isolated SQLite file (the PostgreSQL role used in
  development is not granted CREATEDB, and a test run must never write to
  the institutional database);
* the background scheduler is disabled so APScheduler does not poll a real
  device while tests execute;
* the SMS gateway is forced into dry-run mode so no billable message is
  ever dispatched by a test;
* password hashing is downgraded to MD5 purely for test speed.

Run with::

    python manage.py test tests --settings=config.settings_test
"""
from .settings import *  # noqa: F401,F403

# --- Isolated database ----------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "test_db.sqlite3",  # noqa: F405
        "TEST": {"NAME": BASE_DIR / "test_db.sqlite3"},  # noqa: F405
    }
}

# --- No background jobs, no outbound SMS ----------------------------------
ENABLE_SCHEDULER = False
TWILIO_ENABLED = False
MSG91_ENABLED = False

# --- Deterministic business rules for assertions --------------------------
from datetime import time as _time  # noqa: E402

WORK_DAY_START = _time(9, 0)
LATE_THRESHOLD = _time(9, 15)

# --- Speed ----------------------------------------------------------------
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
WHITENOISE_AUTOREFRESH = True
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
