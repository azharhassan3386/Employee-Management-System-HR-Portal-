import csv
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from hr.models import Employee


class Command(BaseCommand):
    help = "Create a login with a random password for every active employee that has none."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output",
            default=str(Path(settings.BASE_DIR) / "credentials.csv"),
            help="CSV file that receives the new usernames and passwords",
        )

    @transaction.atomic
    def handle(self, *args, **opts):
        rows = []
        for emp in Employee.objects.filter(is_active=True, user__isnull=True):
            parts = emp.name.split()
            user, created = User.objects.get_or_create(
                username=emp.emp_id.lower(),
                defaults={
                    "first_name": parts[0],
                    "last_name": parts[-1],
                    "email": emp.email,
                },
            )
            if created:
                password = secrets.token_urlsafe(8)
                user.set_password(password)
                user.save()
                rows.append([user.username, password])
            emp.user = user
            emp.save()

        if rows:
            out = Path(opts["output"])
            new_file = not out.exists()
            with open(out, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                if new_file:
                    writer.writerow(["username", "password"])
                writer.writerows(rows)

        self.stdout.write(self.style.SUCCESS(f"New logins created: {len(rows)}"))