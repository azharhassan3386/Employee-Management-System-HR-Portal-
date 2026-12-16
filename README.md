# HR Portal (Django)

A simple Employee Management System built with Django.

## Features
- Employee, Department, Attendance and Leave models
- Admin panel with search and filters
- Employee login with Check In / Check Out page
- Auto "Late" status after 9:15 AM
- Leave requests with manager approval
- Automated tests (`python manage.py test`)
- Dummy dataset (60 employees, 1176 attendance records, 40 leave requests)
- All names, phone numbers, emails and salaries in the CSV files are randomly generated fake data.

## Setup
```bash
git clone https://github.com/azharhassan3386/Employee-Management-System-HR-Portal-.git
cd Employee-Management-System-HR-Portal-
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py shell -c "exec(open('import_data.py').read())"
python manage.py shell -c "exec(open('create_users.py').read())"
python manage.py createsuperuser
python manage.py runserver
```

## Usage
- Admin panel: http://127.0.0.1:8000/admin
- Employee login: http://127.0.0.1:8000/accounts/login/
  (employee passwords are generated randomly and saved to `credentials.csv`, which is not committed)
- Leave approvals (staff users only): http://127.0.0.1:8000/manage/leaves/

## Running tests
```bash
python manage.py test
```

## Roadmap
Dashboard with charts, role-based access, Excel export.

## Note
All data is dummy and for demo purposes only.
