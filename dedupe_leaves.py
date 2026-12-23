from hr.models import LeaveRequest

seen = set()
removed = 0
for l in LeaveRequest.objects.order_by("id"):
    key = (l.employee_id, l.leave_type, l.start_date, l.end_date, l.reason)
    if key in seen:
        l.delete()
        removed += 1
    else:
        seen.add(key)
print("Removed:", removed, "| Remaining:", LeaveRequest.objects.count())