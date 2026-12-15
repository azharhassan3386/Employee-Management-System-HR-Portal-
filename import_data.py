"""
Django shell mein chalao:  python manage.py shell < import_data.py
(CSV files project ke root folder mein rakho. App ka naam 'hr' farz kiya hai, apne hisaab se badlo.)
Models: Department(name, location), Employee(emp_id, name, gender, department, designation, phone, email, city, joining_date, salary, is_active),
        Attendance(employee, date, status, check_in, check_out), LeaveRequest(employee, leave_type, start_date, end_date, days, reason, status)
"""
import csv
from hr.models import Department, Employee, Attendance, LeaveRequest

for r in csv.DictReader(open("departments.csv")):
    Department.objects.update_or_create(id=r["dept_id"], defaults={"name": r["dept_name"], "location": r["location"]})
for r in csv.DictReader(open("employees.csv")):
    Employee.objects.update_or_create(emp_id=r["emp_id"], defaults=dict(
        name=r["name"], gender=r["gender"], department_id=r["dept_id"], designation=r["designation"],
        phone=r["phone"], email=r["email"], city=r["city"], joining_date=r["joining_date"],
        salary=r["salary_pkr"], is_active=(r["status"] == "Active")))
for r in csv.DictReader(open("attendance.csv")):
    Attendance.objects.update_or_create(employee=Employee.objects.get(emp_id=r["emp_id"]), date=r["date"],
        defaults={"status": r["status"], "check_in": r["check_in"] or None, "check_out": r["check_out"] or None})
for r in csv.DictReader(open("leave_requests.csv")):
    LeaveRequest.objects.create(employee=Employee.objects.get(emp_id=r["emp_id"]), leave_type=r["leave_type"],
        start_date=r["start_date"], end_date=r["end_date"], days=r["days"], reason=r["reason"], status=r["status"])
print("Import complete")
