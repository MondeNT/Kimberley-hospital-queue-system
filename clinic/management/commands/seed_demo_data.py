import datetime
import random

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from clinic import services
from clinic.models import Appointment, Department, Patient, QueueTicket, StaffProfile, VisitNote

DEPARTMENTS = [
    ('General Outpatients', 'GOP'),
    ('Emergency Follow-up', 'EMF'),
    ('Maternity', 'MAT'),
    ('Paediatrics', 'PED'),
    ('Dental', 'DEN'),
    ('Chronic Care', 'CHR'),
    ('Pharmacy Collection', 'PHA'),
    ('Mental Health', 'MEN'),
    ('Physiotherapy', 'PHY'),
]

DEMO_USERS = [
    ('admin_demo', StaffProfile.ROLE_ADMIN, None),
    ('reception_demo', StaffProfile.ROLE_RECEPTION, 'GOP'),
    ('clinic_demo', StaffProfile.ROLE_CLINIC, 'GOP'),
]
DEMO_PASSWORD = 'ClinicQueue2024!'

FAKE_PATIENTS = [
    ('Thabo', 'Molefe', 'M'), ('Naledi', 'Khumalo', 'F'), ('Sipho', 'Dlamini', 'M'),
    ('Lerato', 'Mokoena', 'F'), ('Johan', 'van der Merwe', 'M'), ('Amahle', 'Nkosi', 'F'),
    ('Pieter', 'Botha', 'M'), ('Zanele', 'Mahlangu', 'F'), ('David', 'Smith', 'M'),
    ('Precious', 'Tshabalala', 'F'),
]


class Command(BaseCommand):
    help = "Seeds demo departments, staff users, patients, appointments, queue tickets and visit notes."

    def handle(self, *args, **options):
        departments = self._seed_departments()
        self._seed_staff(departments)
        patients = self._seed_patients()
        self._seed_appointments_and_queue(patients, departments)
        self.stdout.write(self.style.SUCCESS("Demo data seeded successfully."))

    def _seed_departments(self):
        departments = {}
        for name, prefix in DEPARTMENTS:
            dept, _ = Department.objects.get_or_create(
                prefix=prefix,
                defaults={'name': name, 'daily_appointment_limit': 30, 'average_consultation_minutes': 15},
            )
            departments[prefix] = dept
        self.stdout.write(f"Departments: {len(departments)}")
        return departments

    def _seed_staff(self, departments):
        created = 0
        for username, role, dept_prefix in DEMO_USERS:
            if User.objects.filter(username=username).exists():
                continue
            user = User.objects.create_user(
                username=username, password=DEMO_PASSWORD,
                first_name=username.split('_')[0].capitalize(), last_name='Demo',
                is_staff=(role == StaffProfile.ROLE_ADMIN),
            )
            StaffProfile.objects.create(
                user=user, role=role, department=departments.get(dept_prefix) if dept_prefix else None,
            )
            created += 1
        self.stdout.write(f"Demo staff users created: {created}")

    def _seed_patients(self):
        patients = []
        for index, (first, last, gender) in enumerate(FAKE_PATIENTS):
            id_number = f"90010{index:02d}500{index:02d}"
            patient, _ = Patient.objects.get_or_create(
                id_or_passport_number=id_number,
                defaults={
                    'first_name': first,
                    'last_name': last,
                    'gender': gender,
                    'date_of_birth': datetime.date(1985, 1, 1) + datetime.timedelta(days=index * 400),
                    'phone_number': f"071000{index:04d}",
                    'medical_aid_status': bool(index % 2),
                },
            )
            patients.append(patient)
        self.stdout.write(f"Patients: {len(patients)}")
        return patients

    def _seed_appointments_and_queue(self, patients, departments):
        today = timezone.localdate()
        dept_list = list(departments.values())
        clinic_staff_user = User.objects.filter(username='clinic_demo').first()
        created_appointments = 0
        created_tickets = 0
        created_notes = 0

        for index, patient in enumerate(patients):
            department = dept_list[index % len(dept_list)]
            day_offset = (index % 5) - 2  # spread across past, today, future
            appointment_date = today + datetime.timedelta(days=day_offset)
            appointment_time = datetime.time(8 + (index % 6), 0)

            appointment, was_created = Appointment.objects.get_or_create(
                patient=patient, appointment_date=appointment_date, appointment_time=appointment_time,
                defaults={'department': department, 'reason_for_visit': 'Routine check-up'},
            )
            if was_created:
                created_appointments += 1

            if day_offset < 0:
                appointment.status = Appointment.STATUS_COMPLETED
                appointment.save(update_fields=['status'])
            elif day_offset == 0 and index % 2 == 0 and not hasattr(appointment, 'queue_ticket'):
                ticket = services.check_in_patient(appointment)
                ticket.arrival_time = timezone.now() - datetime.timedelta(minutes=random.randint(5, 90))
                ticket.save(update_fields=['arrival_time'])
                created_tickets += 1

            if day_offset < 0:
                VisitNote.objects.get_or_create(
                    patient=patient, appointment=appointment,
                    defaults={'note': 'Patient seen, no complications noted.', 'staff_member': clinic_staff_user},
                )
                created_notes += 1

        self.stdout.write(f"Appointments created: {created_appointments}")
        self.stdout.write(f"Queue tickets created: {created_tickets}")
        self.stdout.write(f"Visit notes created: {created_notes}")
