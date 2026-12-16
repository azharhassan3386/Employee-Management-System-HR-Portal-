import csv, secrets
from django.contrib.auth.models import User
from hr.models import Employee

rows = []
for e in Employee.objects.filter(is_active=True, user__isnull=True):
    parts = e.name.split()
    u, created = User.objects.get_or_create(
        username=e.emp_id.lower(),
        defaults={"first_name": parts[0], "last_name": parts[-1], "email": e.email},
    )
    if created:
        pw = secrets.token_urlsafe(8)
        u.set_password(pw)
        u.save()
        rows.append([u.username, pw])
    e.user = u
    e.save()

if rows:
    with open("credentials.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["username", "password"])
        w.writerows(rows)
print("New users:", len(rows))