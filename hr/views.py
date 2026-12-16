from datetime import time

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import LeaveForm
from .models import Attendance, Employee, LeaveRequest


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


@login_required
def my_leaves(request):
    emp = Employee.objects.filter(user=request.user).first()
    if emp is None:
        return render(request, "hr/leaves.html", {"emp": None})

    if request.method == "POST":
        form = LeaveForm(request.POST, employee=emp)
        if form.is_valid():
            form.save()
            messages.success(request, "Leave request bhej di gayi. Manager ke approval ka intezar karein.")
            return redirect("my_leaves")
    else:
        form = LeaveForm(employee=emp)

    leaves = LeaveRequest.objects.filter(employee=emp).order_by("-start_date")
    return render(request, "hr/leaves.html", {"emp": emp, "form": form, "leaves": leaves})


@staff_member_required
def manage_leaves(request):
    status = request.GET.get("status", "Pending")
    leaves = LeaveRequest.objects.select_related("employee", "employee__department").order_by("-start_date")
    if status in ("Pending", "Approved", "Rejected"):
        leaves = leaves.filter(status=status)
    return render(request, "hr/manage_leaves.html", {"leaves": leaves, "status": status})


@staff_member_required
def decide_leave(request, pk):
    if request.method == "POST":
        leave = get_object_or_404(LeaveRequest, pk=pk)
        decision = request.POST.get("decision")
        if leave.status != "Pending":
            messages.warning(request, "Ye request pehle hi decide ho chuki hai.")
        elif decision in ("Approved", "Rejected"):
            leave.status = decision
            leave.save()
            messages.success(request, f"{leave.employee.name} ki leave {decision} ho gayi.")
    return redirect("manage_leaves")