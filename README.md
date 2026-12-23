# HR Portal (Django)

A small Employee Management System built with Django, SQLite and Bootstrap.

## Features
- Employee, Department, Attendance and Leave models
- Admin panel with search and filters
- Employee login with Check In / Check Out page
- Auto "Late" status after 9:15 AM
- Dummy dataset (60 employees, 1176 attendance records, 40 leave requests)
-All names, phone numbers, emails and salaries in the CSV files are randomly generated fake data.
- Leave requests with manager approval
- Automated tests (`python manage.py test`)
- All names, phone numbers, emails and salaries in the CSV files are randomly generated fake data.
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
python manage.py shell -c "exec(open('create_users.py').read())"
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
Employee passwords are generated randomly and saved to credentials.csv (not committed).

## Roadmap
Leave approval, dashboard with charts, role-based access, Excel export.

## Note
All data is dummy and for demo purposes only.