from datetime import date, datetime
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from .models import Attendance, Department, Employee, LeaveRequest


def make_employee(username, emp_id):
    user = User.objects.create_user(username, password="pw12345!")
    dept, _ = Department.objects.get_or_create(name="IT", location="Lahore")
    emp = Employee.objects.create(
        emp_id=emp_id, name=f"Test {emp_id}", gender="Male", department=dept,
        designation="Dev", phone="0300-0000000", email=f"{username}@example.com",
        city="Lahore", joining_date=date(2025, 1, 1), salary=50000, user=user,
    )
    return user, emp


def at(hour, minute):
    return patch("hr.views.timezone.localtime", return_value=datetime(2026, 12, 17, hour, minute))


class AttendanceTests(TestCase):
    def setUp(self):
        self.user, self.emp = make_employee("emp900", "EMP900")
        self.client.login(username="emp900", password="pw12345!")

    def test_login_required(self):
        self.client.logout()
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/accounts/login/", resp.url)

    def test_unlinked_user_sees_no_employee(self):
        User.objects.create_user("nolink", password="pw12345!")
        self.client.login(username="nolink", password="pw12345!")
        resp = self.client.get("/")
        self.assertIsNone(resp.context["emp"])

    def test_checkin_before_cutoff_is_present(self):
        with at(9, 10):
            self.client.post("/", {"action": "checkin"})
        self.assertEqual(Attendance.objects.get(employee=self.emp).status, "Present")

    def test_checkin_at_exactly_915_is_present(self):
        with at(9, 15):
            self.client.post("/", {"action": "checkin"})
        self.assertEqual(Attendance.objects.get(employee=self.emp).status, "Present")

    def test_checkin_after_cutoff_is_late(self):
        with at(9, 16):
            self.client.post("/", {"action": "checkin"})
        self.assertEqual(Attendance.objects.get(employee=self.emp).status, "Late")

    def test_duplicate_checkin_creates_one_record(self):
        with at(9, 0):
            self.client.post("/", {"action": "checkin"})
            self.client.post("/", {"action": "checkin"})
        self.assertEqual(Attendance.objects.filter(employee=self.emp).count(), 1)

    def test_checkout_without_checkin_creates_nothing(self):
        with at(17, 0):
            self.client.post("/", {"action": "checkout"})
        self.assertEqual(Attendance.objects.filter(employee=self.emp).count(), 0)

    def test_checkout_sets_time_and_is_not_overwritten(self):
        with at(9, 0):
            self.client.post("/", {"action": "checkin"})
        with at(17, 0):
            self.client.post("/", {"action": "checkout"})
        with at(18, 0):
            self.client.post("/", {"action": "checkout"})
        rec = Attendance.objects.get(employee=self.emp)
        self.assertEqual(rec.check_out.hour, 17)

    def test_history_shows_only_own_records(self):
        _, other = make_employee("emp901", "EMP901")
        Attendance.objects.create(employee=other, date=date(2026, 12, 1), status="Present")
        Attendance.objects.create(employee=self.emp, date=date(2026, 12, 2), status="Present")
        resp = self.client.get("/")
        employees_in_history = {a.employee_id for a in resp.context["history"]}
        self.assertEqual(employees_in_history, {self.emp.id})


class LeaveTests(TestCase):
    def setUp(self):
        self.user, self.emp = make_employee("emp900", "EMP900")
        self.client.login(username="emp900", password="pw12345!")

    def apply(self, start, end, leave_type="Sick Leave"):
        return self.client.post("/leaves/", {
            "leave_type": leave_type, "start_date": start, "end_date": end, "reason": "Test",
        })

    def test_apply_creates_pending_with_days(self):
        self.apply("2026-12-20", "2026-12-22")
        leave = LeaveRequest.objects.get(employee=self.emp)
        self.assertEqual(leave.status, "Pending")
        self.assertEqual(leave.days, 3)

    def test_end_before_start_is_rejected(self):
        self.apply("2026-12-22", "2026-12-20")
        self.assertEqual(LeaveRequest.objects.count(), 0)

    def test_overlapping_leave_is_rejected(self):
        self.apply("2026-12-20", "2026-12-22")
        self.apply("2026-12-21", "2026-12-23")
        self.assertEqual(LeaveRequest.objects.count(), 1)

    def test_employee_cannot_open_manager_page(self):
        resp = self.client.get("/manage/leaves/")
        self.assertEqual(resp.status_code, 302)

    def test_employee_cannot_approve(self):
        self.apply("2026-12-20", "2026-12-21")
        leave = LeaveRequest.objects.get()
        self.client.post(f"/manage/leaves/{leave.pk}/decide/", {"decision": "Approved"})
        leave.refresh_from_db()
        self.assertEqual(leave.status, "Pending")

    def test_manager_can_approve_but_not_change_again(self):
        self.apply("2026-12-20", "2026-12-21")
        leave = LeaveRequest.objects.get()
        User.objects.create_user("boss", password="pw12345!", is_staff=True)
        self.client.login(username="boss", password="pw12345!")
        self.client.post(f"/manage/leaves/{leave.pk}/decide/", {"decision": "Approved"})
        self.client.post(f"/manage/leaves/{leave.pk}/decide/", {"decision": "Rejected"})
        leave.refresh_from_db()
        self.assertEqual(leave.status, "Approved")