from django import forms
from django.core.exceptions import ValidationError
from .models import LeaveRequest

LEAVE_TYPES = [
    ("Sick Leave", "Sick Leave"),
    ("Casual Leave", "Casual Leave"),
    ("Annual Leave", "Annual Leave"),
]


class LeaveForm(forms.ModelForm):
    leave_type = forms.ChoiceField(choices=LEAVE_TYPES)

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
        if start and end:
            if end < start:
                raise ValidationError("End date, start date se pehle nahi ho sakti.")
            clash = LeaveRequest.objects.filter(
                employee=self.employee,
                status__in=["Pending", "Approved"],
                start_date__lte=end,
                end_date__gte=start,
            ).exists()
            if clash:
                raise ValidationError("Is muddat mein pehle se leave request maujood hai.")
        return data

    def save(self, commit=True):
        leave = super().save(commit=False)
        leave.employee = self.employee
        leave.days = (leave.end_date - leave.start_date).days + 1
        leave.status = "Pending"
        if commit:
            leave.save()
        return leave