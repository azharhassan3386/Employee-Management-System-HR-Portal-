from datetime import time

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import LeaveForm
from .models import Attendance, Department, Employee, LeaveRequest

LATE_AFTER = time(9, 15)


def manager_required(view):
    """Login first, then the 'change leave request' permission (403 without it)."""
    return login_required(
        permission_required("hr.change_leaverequest", raise_exception=True)(view)
    )


def get_employee(user):
    """The active employee linked to this login, or None."""
    return Employee.objects.filter(user=user, is_active=True).first()


@login_required
def my_attendance(request):
    emp = get_employee(request.user)
    if emp is None:
        return render(request, "hr/my_attendance.html", {"emp": None})

    today = timezone.localdate()
    now = timezone.localtime().time().replace(microsecond=0)
    record = Attendance.objects.filter(employee=emp, date=today).first()

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "checkin":
            on_leave = LeaveRequest.objects.filter(
                employee=emp, status="Approved", start_date__lte=today, end_date__gte=today
            ).exists()
            if record:
                messages.warning(request, "Aap aaj check-in kar chuke hain.")
            elif on_leave:
                messages.warning(request, "Aaj aapki approved leave hai, check-in nahi ho sakta.")
            else:
                status = "Late" if now > LATE_AFTER else "Present"
                # get_or_create is safe against a double click / two tabs.
                _, created = Attendance.objects.get_or_create(
                    employee=emp, date=today, defaults={"status": status, "check_in": now}
                )
                if created:
                    messages.success(request, f"Check-in ho gaya ({now}) - {status}")
                else:
                    messages.warning(request, "Aap aaj check-in kar chuke hain.")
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
    return render(
        request,
        "hr/my_attendance.html",
        {"emp": emp, "record": record, "history": history, "today": today},
    )


@login_required
def my_leaves(request):
    emp = get_employee(request.user)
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


@manager_required
def manage_leaves(request):
    status = request.GET.get("status", "Pending")
    leaves = LeaveRequest.objects.select_related(
        "employee", "employee__department"
    ).order_by("-start_date")
    if status in ("Pending", "Approved", "Rejected"):
        leaves = leaves.filter(status=status)
    return render(request, "hr/manage_leaves.html", {"leaves": leaves, "status": status})


@manager_required
@require_POST
def decide_leave(request, pk):
    leave = get_object_or_404(LeaveRequest.objects.select_related("employee"), pk=pk)
    decision = request.POST.get("decision")
    if leave.employee.user_id == request.user.id:
        messages.warning(request, "Aap apni hi leave approve ya reject nahi kar sakte.")
    elif leave.status != "Pending":
        messages.warning(request, "Ye request pehle hi decide ho chuki hai.")
    elif decision in ("Approved", "Rejected"):
        leave.status = decision
        leave.save()
        messages.success(request, f"{leave.employee.name} ki leave {decision} ho gayi.")
    else:
        messages.warning(request, "Ghalat decision.")
    return redirect("manage_leaves")


@manager_required
def dashboard(request):
    today = timezone.localdate()
    total = Employee.objects.filter(is_active=True).count()

      todays = Attendance.objects.filter(date=today, employee__is_active=True)
    present = todays.filter(status="Present").count()
    late = todays.filter(status="Late").count()
    checked_in = set(
        todays.filter(status__in=["Present", "Late"]).values_list("employee_id", flat=True)
    )
    # On leave = a "Leave" attendance row OR an approved leave covering today.
    leave_ids = set(todays.filter(status="Leave").values_list("employee_id", flat=True))
    leave_ids |= set(
        LeaveRequest.objects.filter(
            status="Approved", start_date__lte=today, end_date__gte=today,
            employee__is_active=True,
        ).values_list("employee_id", flat=True)
    )
    on_leave = len(leave_ids - checked_in)
    absent = max(total - present - late - on_leave, 0)

    depts = Department.objects.annotate(
        n=Count("employee", filter=Q(employee__is_active=True))
    ).order_by("name")

    pending = LeaveRequest.objects.filter(status="Pending")

    context = {
        "today": today,
        "is_weekend": today.weekday() >= 5,
        "total": total,
        "present": present,
        "late": late,
        "on_leave": on_leave,
        "absent": absent,
        "pending_count": pending.count(),
        "pending_list": pending.select_related("employee").order_by("start_date")[:5],
        "dept_labels": [d.name for d in depts],
        "dept_counts": [d.n for d in depts],
        "att_counts": [present, late, on_leave, absent],
    }
    return render(request, "hr/dashboard.html", context)