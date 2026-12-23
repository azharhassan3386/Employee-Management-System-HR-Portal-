import csv
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from hr.models import Attendance, Department, Employee, LeaveRequest


class Command(BaseCommand):
    help = "Import departments, employees, attendance and leaves from the CSV files. Safe to run again."

    def add_arguments(self, parser):
        parser.add_argument("--path", default=str(settings.BASE_DIR), help="Folder that holds the CSV files")

    def read(self, folder, name):
        file = Path(folder) / name
        if not file.exists():
            raise CommandError(f"{file} not found")
        with open(file, newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    @transaction.atomic  # any error rolls everything back
    def handle(self, *args, **opts):
        folder = opts["path"]

        for r in self.read(folder, "departments.csv"):
            Department.objects.update_or_create(
                id=int(r["dept_id"]),
                defaults={"name": r["dept_name"], "location": r["location"]},
            )

        for r in self.read(folder, "employees.csv"):
            Employee.objects.update_or_create(
                emp_id=r["emp_id"],
                defaults=dict(
                    name=r["name"], gender=r["gender"], department_id=int(r["dept_id"]),
                    designation=r["designation"], phone=r["phone"], email=r["email"],
                    city=r["city"], joining_date=date.fromisoformat(r["joining_date"]),
                    salary=r["salary_pkr"], is_active=(r["status"] == "Active"),
                ),
            )
        emps = {e.emp_id: e for e in Employee.objects.all()}

        n_att = 0
        for r in self.read(folder, "attendance.csv"):
            Attendance.objects.update_or_create(
                employee=emps[r["emp_id"]], date=date.fromisoformat(r["date"]),
                defaults={
                    "status": r["status"],
                    "check_in": r["check_in"] or None,
                    "check_out": r["check_out"] or None,
                },
            )
            n_att += 1

        n_leave = 0
        for r in self.read(folder, "leave_requests.csv"):
            # Real dates, not strings: save() computes working days from them.
            lookup = dict(
                employee=emps[r["emp_id"]],
                leave_type=r["leave_type"],
                start_date=date.fromisoformat(r["start_date"]),
                end_date=date.fromisoformat(r["end_date"]),
            )
            leave = LeaveRequest.objects.filter(**lookup).first()
            if leave is None:
                leave = LeaveRequest(**lookup)
            leave.reason = r["reason"]
            leave.status = r["status"]
            leave.save()
            n_leave += 1

        self.stdout.write(self.style.SUCCESS(
            f"Import complete: {len(emps)} employees, {n_att} attendance rows, {n_leave} leaves."
        ))