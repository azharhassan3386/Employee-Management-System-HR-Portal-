from datetime import time
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.utils import timezone
from .models import Attendance, Employee


@login_required
def my_attendance(request):
    emp = Employee.objects.filter(user=request.user).first()
    if emp is None:
        return render(request, "hr/my_attendance.html", {"emp": None})

    today = timezone.localdate()
    now = timezone.localtime().time().replace(microsecond=0)
    record = Attendance.objects.filter(employee=emp, date=today).first()

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "checkin":
            if record:
                messages.warning(request, "Aap aaj check-in kar chuke hain.")
            else:
                status = "Late" if now > time(9, 15) else "Present"
                Attendance.objects.create(employee=emp, date=today, status=status, check_in=now)
                messages.success(request, f"Check-in ho gaya ({now}) - {status}")
        elif action == "checkout":
            if not record:
                messages.warning(request, "Pehle check-in karein.")
            elif record.check_out:
                messages.warning(request, "Aap aaj check-out kar chuke hain.")
            else:
                record.check_out = now
                record.save()
                messages.success(request, f"Check-out ho gaya ({now})")
        return redirect("my_attendance")

    history = Attendance.objects.filter(employee=emp).order_by("-date")[:10]
    return render(request, "hr/my_attendance.html", {"emp": emp, "record": record, "history": history, "today": today})