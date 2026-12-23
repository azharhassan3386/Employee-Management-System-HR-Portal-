from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import LeaveRequest, working_days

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
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", "form-control")

    def clean(self):
        data = super().clean()
        start, end = data.get("start_date"), data.get("end_date")
        if not start or not end or end < start:
            return data  # the model's clean() reports end < start

        if start < timezone.localdate():
            raise ValidationError("Guzri hui date ki leave nahi ho sakti.")
        if start < self.employee.joining_date:
            raise ValidationError("Leave joining date se pehle shuru nahi ho sakti.")
        if (end - start).days + 1 > MAX_LEAVE_DAYS:
            raise ValidationError(f"Ek request mein {MAX_LEAVE_DAYS} din se zyada leave nahi mil sakti.")
        if working_days(start, end) == 0:
            raise ValidationError("In dino mein koi working day (Mon-Fri) nahi hai.")

        clash = LeaveRequest.objects.filter(
            employee=self.employee,
            status__in=[LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED],
            start_date__lte=end,
            end_date__gte=start,
        ).exists()
        if clash:
            raise ValidationError("Is muddat mein pehle se leave request maujood hai.")
        return data

    def save(self, commit=True):
        leave = super().save(commit=False)
        leave.employee = self.employee
        leave.status = LeaveRequest.Status.PENDING
        if commit:
            leave.save()
        return leave