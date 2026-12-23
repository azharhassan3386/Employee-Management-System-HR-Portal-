from django.core.management import call_command
from django.test import TestCase

from .models import Attendance, Department, Employee, LeaveRequest, working_days


class ImportDataTests(TestCase):
    """Runs the import on an empty database, twice, like a fresh clone would."""

    def counts(self):
        return (
            Department.objects.count(),
            Employee.objects.count(),
            Attendance.objects.count(),
            LeaveRequest.objects.count(),
        )

    def test_import_on_empty_database_and_rerun(self):
        self.assertEqual(self.counts(), (0, 0, 0, 0))

        call_command("import_data", verbosity=0)
        self.assertEqual(self.counts(), (7, 60, 1176, 40))

        call_command("import_data", verbosity=0)  # second run must not duplicate anything
        self.assertEqual(self.counts(), (7, 60, 1176, 40))

    def test_imported_leaves_have_correct_working_days(self):
        call_command("import_data", verbosity=0)
        for leave in LeaveRequest.objects.all():
            self.assertEqual(leave.days, working_days(leave.start_date, leave.end_date))
