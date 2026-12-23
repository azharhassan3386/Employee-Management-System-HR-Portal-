import csv
import os
import tempfile
from datetime import date

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from .models import Department, Employee


def make(emp_id, active=True):
    dept, _ = Department.objects.get_or_create(name="IT", location="Lahore")
    return Employee.objects.create(
        emp_id=emp_id, name=f"Test {emp_id}", gender="Male", department=dept,
        designation="Dev", phone="0300-0000000", email=f"{emp_id.lower()}@example.com",
        city="Lahore", joining_date=date(2025, 1, 1), salary=50000, is_active=active,
    )


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


class CreateUsersTests(TestCase):
    def test_creates_logins_once_and_skips_inactive(self):
        first, second = make("EMP701"), make("EMP702")
        inactive = make("EMP703", active=False)

        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "credentials.csv")
            call_command("create_users", output=out, verbosity=0)

            rows = read_rows(out)
            self.assertEqual(rows[0], ["username", "password"])
            self.assertEqual({r[0] for r in rows[1:]}, {"emp701", "emp702"})
            self.assertEqual(len({r[1] for r in rows[1:]}), 2)  # different passwords

            call_command("create_users", output=out, verbosity=0)  # nothing new to create
            self.assertEqual(len(read_rows(out)), 3)

        first.refresh_from_db()
        second.refresh_from_db()
        inactive.refresh_from_db()
        self.assertEqual(User.objects.count(), 2)
        self.assertIsNotNone(first.user)
        self.assertIsNotNone(second.user)
        self.assertIsNone(inactive.user)