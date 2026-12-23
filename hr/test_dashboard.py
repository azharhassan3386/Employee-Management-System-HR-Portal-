
from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from .models import Attendance, Department, Employee, LeaveRequest

PASSWORD = "pw12345!"


def make_emp(username, emp_id, active=True):
    user = User.objects.create_user(username, password=PASSWORD)
    dept, _ = Department.objects.get_or_create(name="IT", location="Lahore")
    return Employee.objects.create(
        emp_id=emp_id, name=f"Test {emp_id}", gender="Male", department=dept,
        designation="Dev", phone="0300-0000000", email=f"{username}@example.com",
        city="Lahore", joining_date=date(2025, 1, 1), salary=50000,
        user=user, is_active=active,
    )


class DashboardTests(TestCase):
    def test_anonymous_is_redirected(self):
        resp = self.client.get("/manage/dashboard/")
        self.assertEqual(resp.status_code, 302)

    def test_normal_employee_gets_403(self):
        make_emp("emp800", "EMP800")
        self.client.login(username="emp800", password=PASSWORD)
        self.assertEqual(self.client.get("/manage/dashboard/").status_code, 403)

    def test_manager_sees_correct_counts(self):
        e1 = make_emp("emp801", "EMP801")
        e2 = make_emp("emp802", "EMP802")
        make_emp("emp803", "EMP803")
        make_emp("emp804", "EMP804", active=False)
        today = timezone.localdate()
        Attendance.objects.create(employee=e1, date=today, status="Present")
        Attendance.objects.create(employee=e2, date=today, status="Late")

        User.objects.create_superuser("boss", password=PASSWORD)
        self.client.login(username="boss", password=PASSWORD)
        resp = self.client.get("/manage/dashboard/")

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["total"], 3)
        self.assertEqual(resp.context["present"], 1)
        self.assertEqual(resp.context["late"], 1)
        self.assertEqual(resp.context["absent"], 1)

    def test_approved_leave_counts_as_on_leave_not_absent(self):
        e1 = make_emp("emp805", "EMP805")
        today = timezone.localdate()
        LeaveRequest.objects.create(
            employee=e1, leave_type="Sick Leave", start_date=today,
            end_date=today, reason="x", status="Approved",
        )
        User.objects.create_superuser("boss", password=PASSWORD)
        self.client.login(username="boss", password=PASSWORD)
        resp = self.client.get("/manage/dashboard/")
        self.assertEqual(resp.context["on_leave"], 1)
        self.assertEqual(resp.context["absent"], 0)
