from datetime import timedelta

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum


def working_days(start, end):
    """Count Monday-Friday days between start and end (both included)."""
    if end < start:
        return 0
    return sum(
        1
        for i in range((end - start).days + 1)
        if (start + timedelta(days=i)).weekday() < 5
    )


class Department(models.Model):
    name = models.CharField(max_length=100)
    location = models.CharField(max_length=50)

    def __str__(self):
        return self.name


class Employee(models.Model):
    emp_id = models.CharField(max_length=10, unique=True)
    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True)
    name = models.CharField(max_length=100)
    gender = models.CharField(max_length=10)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True)
    designation = models.CharField(max_length=100)
    phone = models.CharField(max_length=15)
    email = models.EmailField()
    city = models.CharField(max_length=50)
    joining_date = models.DateField()
    salary = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.emp_id} - {self.name}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Keep the login in sync: an inactive employee cannot sign in.
        if self.user_id and self.user.is_active != self.is_active:
            self.user.is_active = self.is_active
            self.user.save(update_fields=["is_active"])


class Attendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = "Present", "Present"
        LATE = "Late", "Late"
        LEAVE = "Leave", "Leave"
        ABSENT = "Absent", "Absent"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices)
    check_in = models.TimeField(null=True, blank=True)
    check_out = models.TimeField(null=True, blank=True)

    class Meta:
        unique_together = ("employee", "date")


class LeaveRequest(models.Model):
    class LeaveType(models.TextChoices):
        SICK = "Sick Leave", "Sick Leave"
        CASUAL = "Casual Leave", "Casual Leave"
        ANNUAL = "Annual Leave", "Annual Leave"

    class Status(models.TextChoices):
        PENDING = "Pending", "Pending"
        APPROVED = "Approved", "Approved"
        REJECTED = "Rejected", "Rejected"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    leave_type = models.CharField(max_length=20, choices=LeaveType.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    days = models.PositiveIntegerField(editable=False, default=0)  # working days, computed
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError("End date cannot be before the start date.")

    def save(self, *args, **kwargs):
        self.days = working_days(self.start_date, self.end_date)
        super().save(*args, **kwargs)


# Yearly allowance per leave type, in working days.
LEAVE_ALLOWANCE = {
    "Sick Leave": 10,
    "Casual Leave": 10,
    "Annual Leave": 14,
}


def leave_days_used(employee, leave_type, year):
    """Working days already taken or waiting for approval in the given year."""
    total = LeaveRequest.objects.filter(
        employee=employee,
        leave_type=leave_type,
        status__in=[LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED],
        start_date__year=year,
    ).aggregate(total=Sum("days"))["total"]
    return total or 0


def leave_balances(employee, year):
    balances = []
    for leave_type, allowance in LEAVE_ALLOWANCE.items():
        used = leave_days_used(employee, leave_type, year)
        balances.append({
            "type": leave_type,
            "allowance": allowance,
            "used": used,
            "left": max(allowance - used, 0),
        })
    return balances