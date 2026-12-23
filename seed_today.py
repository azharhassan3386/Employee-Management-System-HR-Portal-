import random
from datetime import time
from django.utils import timezone
from hr.models import Attendance, Employee

today = timezone.localdate()
emps = list(Employee.objects.filter(is_active=True))
random.shuffle(emps)
made = 0
for e in emps[:48]:
    r = random.random()
    if r < 0.80:
        status, ci = "Present", time(9, random.randint(0, 14))
    elif r < 0.92:
        status, ci = "Late", time(9, random.randint(20, 59))
    else:
        status, ci = "Leave", None
    _, created = Attendance.objects.get_or_create(
        employee=e, date=today, defaults={"status": status, "check_in": ci}
    )
    made += created
print("Created:", made)
