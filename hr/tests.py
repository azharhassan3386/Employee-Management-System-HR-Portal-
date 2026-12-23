from datetime import date, datetime, timedelta
from unittest.mock import patch

from django.contrib.auth.models import Permission, User
from django.test import Client, TestCase
from django.utils import timezone

from .forms import MAX_LEAVE_DAYS
from .models import (
    LEAVE_ALLOWANCE,
    Attendance,
    Department,
    Employee,
    LeaveRequest,
    working_days,
)

PASSWORD = "pw12345!"


def monday_after(days_ahead=7):
    d = timezone.localdate() + timedelta(days=days_ahead)
    mon = d + timedelta(days=(7 - d.weekday()) % 7)
    while mon.year != (mon + timedelta(days=6)).year:  # keep Mon-Sun inside one year
        mon += timedelta(days=7)
    return mon


MON = monday_after()  # a Monday in the future, so tests never go stale


def make_employee(username, emp_id, active=True, joining=date(2025, 1, 1)):
    user = User.objects.create_user(username, password=PASSWORD)
    dept, _ = Department.objects.get_or_create(name="IT", location="Lahore")
    emp = Employee.objects.create(
        emp_id=emp_id, name=f"Test {emp_id}", gender="Male", department=dept,
        designation="Dev", phone="0300-0000000", email=f"{username}@example.com",
        city="Lahore", joining_date=joining, salary=50000, user=user, is_active=active,
    )
    return user, emp


def give_manager_permission(user):
    user.user_permissions.add(Permission.objects.get(codename="change_leaverequest"))


def at(hour, minute):
    """Pretend it is a Thursday at the given time."""
    return patch("hr.views.timezone.localtime", return_value=datetime(2026, 12, 17, hour, minute))


class AttendanceTests(TestCase):
    def setUp(self):
        self.user, self.emp = make_employee("emp900", "EMP900")
        self.client.login(username="emp900", password=PASSWORD)

    def test_login_required(self):
        self.client.logout()
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/accounts/login/", resp.url)

    def test_unlinked_user_sees_no_employee(self):
        User.objects.create_user("nolink", password=PASSWORD)
        self.client.login(username="nolink", password=PASSWORD)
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
        self.assertEqual(Attendance.objects.get(employee=self.emp).check_out.hour, 17)

    def test_history_shows_only_own_records(self):
        _, other = make_employee("emp901", "EMP901")
        Attendance.objects.create(employee=other, date=date(2026, 12, 1), status="Present")
        Attendance.objects.create(employee=self.emp, date=date(2026, 12, 2), status="Present")
        resp = self.client.get("/")
        self.assertEqual({a.employee_id for a in resp.context["history"]}, {self.emp.id})

    def test_inactive_employee_cannot_check_in(self):
        # The login is still active here, so the view itself must refuse.
        Employee.objects.filter(pk=self.emp.pk).update(is_active=False)
        self.client.post("/", {"action": "checkin"})
        self.assertEqual(Attendance.objects.filter(employee=self.emp).count(), 0)

    def test_deactivating_employee_deactivates_login(self):
        self.emp.is_active = False
        self.emp.save()
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    def test_checkin_blocked_on_approved_leave_day(self):
        today = timezone.localdate()
        LeaveRequest.objects.create(
            employee=self.emp, leave_type="Sick Leave", start_date=today,
            end_date=today, reason="Fever", status="Approved",
        )
        self.client.post("/", {"action": "checkin"})
        self.assertEqual(Attendance.objects.filter(employee=self.emp).count(), 0)

    def test_weekend_checkin_is_blocked(self):
        saturday = datetime(2026, 12, 19, 10, 0)
        with patch("hr.views.timezone.localtime", return_value=saturday):
            self.client.post("/", {"action": "checkin"})
        self.assertEqual(Attendance.objects.filter(employee=self.emp).count(), 0)


class LeaveTests(TestCase):
    def setUp(self):
        self.user, self.emp = make_employee("emp900", "EMP900")
        self.client.login(username="emp900", password=PASSWORD)

    def apply(self, start, end, **extra):
        data = {
            "leave_type": "Sick Leave", "start_date": str(start),
            "end_date": str(end), "reason": "Test",
        }
        data.update(extra)
        return self.client.post("/leaves/", data)

    def test_apply_creates_pending_with_working_days(self):
        self.apply(MON, MON + timedelta(days=2))
        leave = LeaveRequest.objects.get(employee=self.emp)
        self.assertEqual(leave.status, "Pending")
        self.assertEqual(leave.days, 3)

    def test_weekend_is_not_counted(self):
        self.apply(MON, MON + timedelta(days=6))  # Mon to next Sun
        self.assertEqual(LeaveRequest.objects.get().days, 5)

    def test_working_days_helper(self):
        self.assertEqual(working_days(MON, MON + timedelta(days=6)), 5)
        self.assertEqual(working_days(MON + timedelta(days=5), MON + timedelta(days=6)), 0)

    def test_end_before_start_is_rejected(self):
        self.apply(MON + timedelta(days=2), MON)
        self.assertEqual(LeaveRequest.objects.count(), 0)

    def test_past_date_is_rejected(self):
        self.apply(timezone.localdate() - timedelta(days=3), timezone.localdate() - timedelta(days=2))
        self.assertEqual(LeaveRequest.objects.count(), 0)

    def test_before_joining_date_is_rejected(self):
        Employee.objects.filter(pk=self.emp.pk).update(joining_date=MON + timedelta(days=30))
        self.apply(MON, MON)
        self.assertEqual(LeaveRequest.objects.count(), 0)

    def test_too_long_is_rejected(self):
        self.apply(MON, MON + timedelta(days=MAX_LEAVE_DAYS))  # one day over the limit
        self.assertEqual(LeaveRequest.objects.count(), 0)

    def test_exactly_max_length_is_allowed(self):
        with patch.dict(LEAVE_ALLOWANCE, {"Sick Leave": 100}):
            self.apply(MON, MON + timedelta(days=MAX_LEAVE_DAYS - 1))
        self.assertEqual(LeaveRequest.objects.count(), 1)

    def test_weekend_only_is_rejected(self):
        self.apply(MON + timedelta(days=5), MON + timedelta(days=6))
        self.assertEqual(LeaveRequest.objects.count(), 0)

    def test_overlapping_leave_is_rejected(self):
        self.apply(MON, MON + timedelta(days=2))
        self.apply(MON + timedelta(days=1), MON + timedelta(days=3))
        self.assertEqual(LeaveRequest.objects.count(), 1)

    def test_overlap_check_ignores_other_employees(self):
        make_employee("emp901", "EMP901")
        self.apply(MON, MON + timedelta(days=2))
        other = Client()
        other.login(username="emp901", password=PASSWORD)
        other.post("/leaves/", {
            "leave_type": "Sick Leave", "start_date": str(MON),
            "end_date": str(MON + timedelta(days=2)), "reason": "Test",
        })
        self.assertEqual(LeaveRequest.objects.count(), 2)

    def test_rejected_leave_does_not_block_a_new_request(self):
        self.apply(MON, MON + timedelta(days=1))
        LeaveRequest.objects.update(status="Rejected")
        self.apply(MON, MON + timedelta(days=1))
        self.assertEqual(LeaveRequest.objects.count(), 2)

    def test_status_sent_in_post_is_ignored(self):
        self.apply(MON, MON, status="Approved")
        self.assertEqual(LeaveRequest.objects.get().status, "Pending")

    def test_my_leaves_shows_only_mine(self):
        _, other = make_employee("emp901", "EMP901")
        LeaveRequest.objects.create(
            employee=other, leave_type="Sick Leave", start_date=MON, end_date=MON, reason="x"
        )
        self.apply(MON + timedelta(days=7), MON + timedelta(days=7))
        resp = self.client.get("/leaves/")
        self.assertEqual({l.employee_id for l in resp.context["leaves"]}, {self.emp.id})

    # --- yearly allowance ---

    def test_allowance_blocks_requests_over_the_limit(self):
        with patch.dict(LEAVE_ALLOWANCE, {"Sick Leave": 3}):
            self.apply(MON, MON + timedelta(days=1))                       # 2 days, ok
            self.apply(MON + timedelta(days=3), MON + timedelta(days=4))   # 2 more = 4 > 3
        self.assertEqual(LeaveRequest.objects.count(), 1)

    def test_allowance_counts_pending_and_approved_but_not_rejected(self):
        with patch.dict(LEAVE_ALLOWANCE, {"Sick Leave": 2}):
            self.apply(MON, MON + timedelta(days=1))
            LeaveRequest.objects.update(status="Rejected")  # rejected days are free again
            self.apply(MON + timedelta(days=3), MON + timedelta(days=4))
        self.assertEqual(LeaveRequest.objects.count(), 2)

    def test_allowance_is_per_leave_type(self):
        with patch.dict(LEAVE_ALLOWANCE, {"Sick Leave": 2, "Casual Leave": 2}):
            self.apply(MON, MON + timedelta(days=1))
            self.apply(MON + timedelta(days=3), MON + timedelta(days=4), leave_type="Casual Leave")
        self.assertEqual(LeaveRequest.objects.count(), 2)

    def test_balances_are_shown(self):
        year = timezone.localdate().year
        jan1 = date(year, 1, 1)
        monday = jan1 + timedelta(days=(7 - jan1.weekday()) % 7)
        LeaveRequest.objects.create(
            employee=self.emp, leave_type="Sick Leave", start_date=monday,
            end_date=monday + timedelta(days=1), reason="x", status="Approved",
        )
        resp = self.client.get("/leaves/")
        sick = next(b for b in resp.context["balances"] if b["type"] == "Sick Leave")
        self.assertEqual(sick["used"], 2)
        self.assertEqual(sick["left"], LEAVE_ALLOWANCE["Sick Leave"] - 2)


class ApprovalTests(TestCase):
    def setUp(self):
        self.user, self.emp = make_employee("emp900", "EMP900")
        self.leave = LeaveRequest.objects.create(
            employee=self.emp, leave_type="Sick Leave", start_date=MON,
            end_date=MON + timedelta(days=1), reason="Test",
        )

    def decide(self, decision, pk=None):
        return self.client.post(f"/manage/leaves/{pk or self.leave.pk}/decide/", {"decision": decision})

    def status(self):
        self.leave.refresh_from_db()
        return self.leave.status

    def login_boss(self):
        User.objects.create_superuser("boss", password=PASSWORD)
        self.client.login(username="boss", password=PASSWORD)

    def test_anonymous_is_redirected_to_login(self):
        resp = self.client.get("/manage/leaves/")
        self.assertEqual(resp.status_code, 302)

    def test_employee_cannot_open_manager_page(self):
        self.client.login(username="emp900", password=PASSWORD)
        self.assertEqual(self.client.get("/manage/leaves/").status_code, 403)

    def test_employee_cannot_approve(self):
        self.client.login(username="emp900", password=PASSWORD)
        self.assertEqual(self.decide("Approved").status_code, 403)
        self.assertEqual(self.status(), "Pending")

    def test_staff_without_permission_cannot_approve(self):
        User.objects.create_user("clerk", password=PASSWORD, is_staff=True)
        self.client.login(username="clerk", password=PASSWORD)
        self.assertEqual(self.decide("Approved").status_code, 403)
        self.assertEqual(self.status(), "Pending")

    def test_user_with_permission_can_approve(self):
        mgr = User.objects.create_user("mgr", password=PASSWORD)
        give_manager_permission(mgr)
        self.client.login(username="mgr", password=PASSWORD)
        self.decide("Approved")
        self.assertEqual(self.status(), "Approved")

    def test_cannot_approve_own_leave(self):
        give_manager_permission(self.user)
        self.client.login(username="emp900", password=PASSWORD)
        self.decide("Approved")
        self.assertEqual(self.status(), "Pending")

    def test_decided_leave_cannot_be_changed(self):
        self.login_boss()
        self.decide("Approved")
        self.decide("Rejected")
        self.assertEqual(self.status(), "Approved")

    def test_unknown_decision_is_ignored(self):
        self.login_boss()
        self.decide("Whatever")
        self.assertEqual(self.status(), "Pending")

    def test_get_on_decide_url_is_not_allowed(self):
        self.login_boss()
        resp = self.client.get(f"/manage/leaves/{self.leave.pk}/decide/")
        self.assertEqual(resp.status_code, 405)

    def test_status_filter_is_applied(self):
        LeaveRequest.objects.create(
            employee=self.emp, leave_type="Casual Leave", start_date=MON + timedelta(days=14),
            end_date=MON + timedelta(days=14), reason="x", status="Approved",
        )
        self.login_boss()
        approved = self.client.get("/manage/leaves/?status=Approved")
        self.assertEqual({l.status for l in approved.context["leaves"]}, {"Approved"})
        pending = self.client.get("/manage/leaves/")
        self.assertEqual({l.status for l in pending.context["leaves"]}, {"Pending"})

    def test_approval_list_is_paginated(self):
        for i in range(25):
            day = MON + timedelta(days=40 + i)
            LeaveRequest.objects.create(
                employee=self.emp, leave_type="Casual Leave",
                start_date=day, end_date=day, reason="x",
            )
        self.login_boss()  # 25 new + 1 from setUp = 26 pending
        self.assertEqual(len(self.client.get("/manage/leaves/").context["leaves"]), 20)
        self.assertEqual(len(self.client.get("/manage/leaves/?page=2").context["leaves"]), 6)

    def test_overdue_pending_leave_is_flagged(self):
        past = timezone.localdate() - timedelta(days=5)
        LeaveRequest.objects.create(
            employee=self.emp, leave_type="Casual Leave", start_date=past,
            end_date=past, reason="old",
        )
        self.login_boss()
        resp = self.client.get("/manage/leaves/")
        self.assertContains(resp, "Overdue")