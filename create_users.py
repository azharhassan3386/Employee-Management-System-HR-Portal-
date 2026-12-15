from django.contrib.auth.models import User
from hr.models import Employee

for e in Employee.objects.filter(is_active=True, user__isnull=True):
    parts = e.name.split()
    u, _ = User.objects.get_or_create(
        username=e.emp_id.lower(),
        defaults={"first_name": parts[0], "last_name": parts[-1], "email": e.email},
    )
    u.set_password("Pass@1234")
    u.save()
    e.user = u
    e.save()
print("Users created:", User.objects.count())