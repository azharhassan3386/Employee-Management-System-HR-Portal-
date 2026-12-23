# HR Portal (Django)

A small Employee Management System built with Django, SQLite and Bootstrap.

## Features
- Employee, Department, Attendance and Leave models with an admin panel
- Employee login with Check In / Check Out ("Late" after 9:15 AM, no check-in on weekends)
- Leave requests with validation: no past dates, none before joining, max 30 days,
  working days only, and a yearly allowance per type (Sick 10, Casual 10, Annual 14)
- Manager approval (permission based, nobody can approve their own leave, overdue requests are flagged)
- Manager dashboard with charts
- Mobile friendly pages with a shared navigation bar
- Automated tests (`python manage.py test`)
- Fake dataset: 60 employees, 1,176 attendance rows, 40 leave requests.
  All names, phone numbers, emails and salaries are randomly generated.

## Setup
```bash
git clone https://github.com/azharhassan3386/Employee-Management-System-HR-Portal-.git
cd Employee-Management-System-HR-Portal-
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # then put a real secret key in .env
python manage.py migrate
python manage.py import_data
python manage.py create_users
python manage.py createsuperuser
python manage.py runserver
```

## Environment variables (`.env`)
| Variable | Meaning | Default |
|---|---|---|
| `DJANGO_DEBUG` | `True` for local development | `False` |
| `DJANGO_SECRET_KEY` | Required when debug is off. Generate: `python -c "import secrets; print(secrets.token_urlsafe(50))"` | none |
| `DJANGO_ALLOWED_HOSTS` | Comma separated host names | `127.0.0.1,localhost` |

## Usage
- Admin panel: http://127.0.0.1:8000/admin
- Employee login: http://127.0.0.1:8000/accounts/login/
  (`create_users` writes random passwords to `credentials.csv`, which is not committed)
- Dashboard and leave approvals (managers): `/manage/dashboard/`, `/manage/leaves/`

## Managers
Only users with the "Can change leave request" permission can approve leaves and open the dashboard.
In the admin, create a group "Managers" with that permission and add users to it.
Superusers have it automatically.

## Management commands
- `python manage.py import_data` loads the CSV files (safe to run again)
- `python manage.py create_users` creates a login with a random password for each employee without one

## Tests
```bash
python manage.py test
```

## Roadmap
Excel export, password change page.

## Note
All data is dummy and for demo purposes only.