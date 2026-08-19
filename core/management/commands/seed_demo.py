"""Management command: seed institutional master data for evaluation.

Creates an administrator account, an operator account, a sample biometric
device and a set of faculty members so the application can be explored
immediately after setup::

    python manage.py seed_demo

IMPORTANT -- this command deliberately seeds **master data only**. It never
fabricates attendance punches: real attendance can only originate from a
connected biometric device processed through the synchronisation engine.
This keeps the demonstration honest about how the system actually works.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from devices.models import BiometricDevice
from faculty.models import Faculty

User = get_user_model()

_FACULTY_SEED = [
    ("FAC-1001", "Dr.", "Anjali Sharma", "Computer Applications",
     "Associate Professor", 1001, "9000000001"),
    ("FAC-1002", "Prof.", "Rajesh Kumar", "Computer Applications",
     "Professor & Head", 1002, "9000000002"),
    ("FAC-1003", "Dr.", "Meera Nair", "Mathematics",
     "Assistant Professor", 1003, "9000000003"),
    ("FAC-1004", "Mr.", "Imran Qureshi", "Computer Applications",
     "Assistant Professor", 1004, "9000000004"),
    ("FAC-1005", "Ms.", "Divya Rao", "Management Studies",
     "Assistant Professor", 1005, "9000000005"),
    ("FAC-1006", "Dr.", "Sunil Verma", "Mathematics",
     "Associate Professor", 1006, "9000000006"),
]


class Command(BaseCommand):
    help = "Seed administrator, operator, a device and sample faculty records."

    @transaction.atomic
    def handle(self, *args, **options):
        self._seed_users()
        device = self._seed_device()
        self._seed_faculty(device)
        self.stdout.write(self.style.SUCCESS(
            "\nDemo master data ready. Log in at /accounts/login/ "
            "with admin / Admin@12345."
        ))
        self.stdout.write(
            "No attendance has been created -- connect a device and run "
            "'python manage.py sync_attendance' (or use the dashboard) to "
            "record real punches."
        )

    # -- users -------------------------------------------------------------
    def _seed_users(self):
        admin, created = User.objects.get_or_create(
            username="admin",
            defaults={
                "email": "admin@institute.edu",
                "first_name": "System",
                "last_name": "Administrator",
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            admin.set_password("Admin@12345")
            admin.save()
            self.stdout.write(self.style.SUCCESS("Created admin user 'admin'."))
        else:
            self.stdout.write("Admin user 'admin' already exists -- left unchanged.")

        operator, created = User.objects.get_or_create(
            username="operator",
            defaults={
                "email": "operator@institute.edu",
                "first_name": "Front",
                "last_name": "Office",
                "role": User.Role.OPERATOR,
                "is_staff": False,
            },
        )
        if created:
            operator.set_password("Operator@12345")
            operator.save()
            self.stdout.write(self.style.SUCCESS("Created operator user 'operator'."))
        else:
            self.stdout.write("Operator user already exists -- left unchanged.")

    # -- device ------------------------------------------------------------
    def _seed_device(self):
        device, created = BiometricDevice.objects.get_or_create(
            name="Main Block Entrance",
            defaults={
                "ip_address": "192.168.1.201",
                "port": 4370,
                "location": "Main Block - Ground Floor",
                "serial_number": "K40-DEMO-0001",
                "is_active": True,
            },
        )
        verb = "Created" if created else "Found existing"
        self.stdout.write(f"{verb} biometric device '{device.name}'.")
        return device

    # -- faculty -----------------------------------------------------------
    def _seed_faculty(self, device):
        created_count = 0
        for (fid, title, name, dept, designation,
             biometric_id, phone) in _FACULTY_SEED:
            faculty, created = Faculty.objects.get_or_create(
                faculty_id=fid,
                defaults={
                    "title": title,
                    "name": name,
                    "department": dept,
                    "designation": designation,
                    "email": f"{name.split()[0].lower()}@institute.edu",
                    "phone_number": phone,
                    "biometric_id": biometric_id,
                    "device": device,
                    "is_active": True,
                },
            )
            if created:
                created_count += 1
        self.stdout.write(self.style.SUCCESS(
            f"Seeded {created_count} new faculty record(s) "
            f"({Faculty.objects.count()} total)."
        ))
