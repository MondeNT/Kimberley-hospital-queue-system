# ClinicQueue RMSH

A Django-based appointment and queue management system inspired by hospital outpatient workflows in Kimberley, South Africa. On screen the system is branded as "Kimberley Hospital" — a single, consistent fictional identity used across the public site and the staff workspace; "ClinicQueue RMSH" is the name of the underlying project/software itself.

> **Disclaimer:** This is a **portfolio prototype only**. "Kimberley Hospital" is a fictional name used for demonstration purposes — this project is not an official system of, and is not affiliated with, approved by, or connected to, any real hospital or healthcare provider. No real patient data should ever be entered into this system — all seeded patients are fictional.

## Features

- **Role-based access control** — Admin, Reception Staff, and Clinic Staff roles, each with a tailored navigation menu and permitted actions, enforced via a `role_required` decorator.
- **Department management** — configurable daily appointment limits, average consultation time, and queue-number prefixes (e.g. `GOP`, `MAT`, `PHA`).
- **Patient registration** — auto-generated patient numbers (`KBH-PT-0001`), search by name/number/ID/phone, full appointment & queue history, and visit notes on the patient profile.
- **Appointment booking** — duplicate-slot prevention, per-department daily limits, filters by date/department/status/patient, reschedule and cancel workflows.
- **Queue management** — check-in generates a department-prefixed, daily-resetting queue number; clinic staff can call the next patient and update status, with `called_time`/`completed_time` stamped automatically.
- **Visit notes** — simple notes clinic staff can attach to a patient or a specific appointment.
- **Reminder log** — a "Send Reminder" button generates a realistic message preview and logs it as sent (no real SMS/email API is called).
- **Staff dashboard** — today's appointments, checked-in/waiting/completed/missed counts, average waiting time, busiest department, and live tables (today's queue, upcoming appointments, recently completed, longest-waiting patients).
- **Smart Queue Insight** — a rule-based "AI-style" helper (`clinic/services.py:queue_delay_insight`) that estimates delay from waiting count × average consultation time. No paid AI API is used; it's written as a single swappable function so a real model could replace it later.
- **Admin reports** — Chart.js visualizations (appointments by department, daily volume, status breakdown, queue status breakdown, average wait by department, staff activity) plus CSV exports for appointments, queue tickets, and patients.
- **Public patient lookup** — patients can check their appointment/queue status with just their reference number, no login required.

## Screenshots

### Homepage

![Homepage](docs/screenshots/homepage.png)

### Staff Login

![Staff Login](docs/screenshots/login.png)

### Dashboard

![Dashboard](docs/screenshots/dashboard.png)

### Patients

![Patients](docs/screenshots/patients.png)

### Patient Detail

![Patient Detail](docs/screenshots/patient-detail.png)

### Book Appointment

![Book Appointment](docs/screenshots/book-appointment.png)

### Today's Queue

![Today's Queue](docs/screenshots/todays-queue.png)

## Tech Stack

- Django 4.2 (Python)
- Django templates + Bulma CSS (via CDN)
- Chart.js (via CDN) for reports
- SQLite for local development, PostgreSQL-ready via environment variables
- Django's built-in authentication, ModelForms, and messages framework
- Django `TestCase` for automated tests

## Project Structure

- `hospital_management/` — Django project settings/urls.
- `clinic/` — the ClinicQueue RMSH app: models, views, forms, services (business logic), templates, tests, and the `seed_demo_data` management command.
- `hospital/` — the public-facing "Kimberley Hospital" themed site kept from the original project foundation. It remains mounted under `/directory/`, and the root URL `/` redirects there for visitors who are not logged in.

The public site keeps the original Kimberley Hospital identity and visual direction while linking into the staff workspace and patient lookup where useful. Real addresses/contact claims should stay out of the portfolio prototype unless they are clearly fictional placeholders.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate          # on Windows: venv\Scripts\activate
pip3 install -r requirements.txt  # or: python3 -m pip install -r requirements.txt
```

### Run migrations

```bash
python3 manage.py migrate
```

### Create a superuser (for the Django admin at `/admin/`)

```bash
python3 manage.py createsuperuser
```

### Seed sample data

Creates the 9 departments, 3 demo staff users, 10 fake patients, and a spread of appointments/queue tickets/visit notes:

```bash
python3 manage.py seed_demo_data
```

### Run the development server

```bash
python3 manage.py runserver
```

Visit `http://127.0.0.1:8000/` for the public site or `http://127.0.0.1:8000/login/` to sign in as staff.

### Run tests

```bash
python3 manage.py test
```

## Demo Login Details

Created by `seed_demo_data` (password is the same for all three):

| Username          | Role           | Password            |
|-------------------|----------------|----------------------|
| `admin_demo`      | Admin          | `ClinicQueue2024!`   |
| `reception_demo`  | Reception      | `ClinicQueue2024!`   |
| `clinic_demo`     | Clinic Staff   | `ClinicQueue2024!`   |

## Environment Variables (production-readiness)

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Django secret key | insecure dev key |
| `DEBUG` | `True`/`False` | `True` |
| `ALLOWED_HOSTS` | comma-separated hostnames | empty |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` | switches `DATABASES` to PostgreSQL when `POSTGRES_DB` is set | unset (uses SQLite) |

## Known Limitations

- No real SMS/email sending — reminders are simulated and logged only.
- The "AI" insight is a deterministic rule-based helper, not a call to a real model.
- No automated browser/UI tests — only Django `TestCase` unit/integration tests against models, services, and views.

## Future Improvements

- SMS/email integration for real reminders (e.g. Twilio, SendGrid).
- WebSocket/polling-based live queue updates instead of full-page refresh.
- Patient self-service appointment booking.
- Audit log for staff actions.
- Pagination on long patient/appointment lists.

## Recruiter-Focused Skills Demonstrated

- Django web development (apps, models, views, forms, templates, admin)
- Relational database design (FKs, OneToOne, unique constraints, migrations)
- Scheduling/business logic (slot validation, daily limits, rescheduling)
- Queue management logic (daily-resetting prefixed numbering, status transitions with timestamps)
- Role-based access control (custom decorator, role-aware navigation)
- Dashboard development (aggregated metrics, live tables)
- Reporting (Chart.js visualizations, CSV exports)
- CRUD workflows (departments, patients, appointments, staff)
- Business process automation (check-in → queue ticket → call → complete pipeline, reminder logging)
- Automated testing (Django `TestCase` covering models and service-layer business rules)
- Clean, responsive UI implementation with Bulma CSS
