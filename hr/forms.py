from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import LEAVE_ALLOWANCE, LeaveRequest, leave_days_used, working_days

MAX_LEAVE_DAYS = 30  # calendar days per request


class LeaveForm(forms.ModelForm):
    class Meta:
        model = LeaveRequest
        fields = ["leave_type", "start_date", "end_date", "reason"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "reason": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, employee=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.employee = employee
        self.fields["leave_type"].choices = LeaveRequest.LeaveType.choices  # no blank option
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", "form-control")

    def clean(self):
        data = super().clean()
        start, end = data.get("start_date"), data.get("end_date")
        if not start or not end or end < start:
            return data  # the model's clean() reports end < start

        if start < timezone.localdate():
            raise ValidationError("Leave cannot start in the past.")
        if start < self.employee.joining_date:
            raise ValidationError("Leave cannot start before the joining date.")
        if (end - start).days + 1 > MAX_LEAVE_DAYS:
            raise ValidationError(f"A single request cannot be longer than {MAX_LEAVE_DAYS} days.")

        requested = working_days(start, end)
        if requested == 0:
            raise ValidationError("The selected dates contain no working day (Mon-Fri).")

        clash = LeaveRequest.objects.filter(
            employee=self.employee,
            status__in=[LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED],
            start_date__lte=end,
            end_date__gte=start,
        ).exists()
        if clash:
            raise ValidationError("You already have a pending or approved leave in this period.")

        leave_type = data.get("leave_type")
        allowance = LEAVE_ALLOWANCE.get(leave_type)
        if allowance is not None:
            used = leave_days_used(self.employee, leave_type, start.year)
            if used + requested > allowance:
                left = max(allowance - used, 0)
                raise ValidationError(
                    f"{leave_type} allowance for {start.year} is {allowance} working days. "
                    f"You have {left} left and requested {requested}."
                )
        return data

    def save(self, commit=True):
        leave = super().save(commit=False)
        leave.employee = self.employee
        leave.status = LeaveRequest.Status.PENDING
        if commit:
            leave.save()
        return leave