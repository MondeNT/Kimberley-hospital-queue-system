import datetime

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from . import services
from .models import Appointment, Department, Patient, QueueTicket, VisitNote


def make_patient(**kwargs):
    defaults = {
        'first_name': 'Jane',
        'last_name': 'Doe',
        'id_or_passport_number': '8001015009087',
        'date_of_birth': datetime.date(1980, 1, 1),
        'gender': 'F',
        'phone_number': '0710000000',
    }
    defaults.update(kwargs)
    return Patient.objects.create(**defaults)


def make_department(**kwargs):
    defaults = {
        'name': 'General Outpatients',
        'prefix': 'GOP',
        'daily_appointment_limit': 2,
        'average_consultation_minutes': 15,
    }
    defaults.update(kwargs)
    return Department.objects.create(**defaults)


class PatientModelTests(TestCase):
    def test_patient_number_is_auto_generated_sequentially(self):
        first = make_patient(id_or_passport_number='1')
        second = make_patient(id_or_passport_number='2')
        self.assertEqual(first.patient_number, 'KBH-PT-0001')
        self.assertEqual(second.patient_number, 'KBH-PT-0002')

    def test_registration_via_full_name_property(self):
        patient = make_patient()
        self.assertEqual(patient.full_name, 'Jane Doe')


class AppointmentTests(TestCase):
    def setUp(self):
        self.patient = make_patient()
        self.department = make_department()

    def test_appointment_creation(self):
        appointment = Appointment.objects.create(
            patient=self.patient, department=self.department,
            appointment_date=timezone.localdate(), appointment_time=datetime.time(9, 0),
        )
        self.assertEqual(appointment.status, Appointment.STATUS_BOOKED)

    def test_duplicate_slot_for_same_patient_is_rejected(self):
        date = timezone.localdate()
        time = datetime.time(9, 0)
        Appointment.objects.create(
            patient=self.patient, department=self.department, appointment_date=date, appointment_time=time,
        )
        with self.assertRaises(ValidationError):
            services.validate_appointment_slot(self.patient, self.department, date, time)

    def test_department_daily_limit_is_enforced(self):
        date = timezone.localdate()
        Appointment.objects.create(
            patient=self.patient, department=self.department, appointment_date=date, appointment_time=datetime.time(9, 0),
        )
        other_patient = make_patient(id_or_passport_number='other-id')
        Appointment.objects.create(
            patient=other_patient, department=self.department, appointment_date=date, appointment_time=datetime.time(10, 0),
        )
        # daily_appointment_limit is 2, so a third appointment that day should be rejected
        third_patient = make_patient(id_or_passport_number='third-id')
        with self.assertRaises(ValidationError):
            services.validate_appointment_slot(third_patient, self.department, date, datetime.time(11, 0))


class QueueTests(TestCase):
    def setUp(self):
        self.department = make_department()
        self.patient = make_patient()
        self.appointment = Appointment.objects.create(
            patient=self.patient, department=self.department,
            appointment_date=timezone.localdate(), appointment_time=datetime.time(9, 0),
        )

    def test_check_in_creates_queue_ticket_and_updates_appointment(self):
        ticket = services.check_in_patient(self.appointment)
        self.appointment.refresh_from_db()
        self.assertEqual(ticket.queue_number, 'GOP-001')
        self.assertEqual(self.appointment.status, Appointment.STATUS_CHECKED_IN)

    def test_check_in_twice_is_rejected(self):
        services.check_in_patient(self.appointment)
        with self.assertRaises(ValidationError):
            services.check_in_patient(self.appointment)

    def test_queue_number_increments_within_a_day(self):
        second_patient = make_patient(id_or_passport_number='second-id')
        second_appointment = Appointment.objects.create(
            patient=second_patient, department=self.department,
            appointment_date=timezone.localdate(), appointment_time=datetime.time(10, 0),
        )
        first_ticket = services.check_in_patient(self.appointment)
        second_ticket = services.check_in_patient(second_appointment)
        self.assertEqual(first_ticket.queue_number, 'GOP-001')
        self.assertEqual(second_ticket.queue_number, 'GOP-002')

    def test_queue_number_resets_on_a_new_day(self):
        yesterday = timezone.now() - datetime.timedelta(days=1)
        QueueTicket.objects.create(
            appointment=self.appointment, patient=self.patient, department=self.department,
            queue_number='GOP-001', arrival_time=yesterday,
        )
        next_number = services.generate_queue_number(self.department, on_date=timezone.localdate())
        self.assertEqual(next_number, 'GOP-001')

    def test_update_queue_status_stamps_called_and_completed_times(self):
        ticket = services.check_in_patient(self.appointment)
        self.assertIsNone(ticket.called_time)
        services.update_queue_status(ticket, QueueTicket.STATUS_CALLED)
        ticket.refresh_from_db()
        self.assertIsNotNone(ticket.called_time)
        self.assertIsNone(ticket.completed_time)

        services.update_queue_status(ticket, QueueTicket.STATUS_COMPLETED)
        ticket.refresh_from_db()
        self.assertIsNotNone(ticket.completed_time)
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, Appointment.STATUS_COMPLETED)

    def test_call_next_patient_picks_oldest_waiting_ticket(self):
        second_patient = make_patient(id_or_passport_number='second-id')
        second_appointment = Appointment.objects.create(
            patient=second_patient, department=self.department,
            appointment_date=timezone.localdate(), appointment_time=datetime.time(10, 0),
        )
        first_ticket = services.check_in_patient(self.appointment)
        services.check_in_patient(second_appointment)

        called = services.call_next_patient(self.department)
        self.assertEqual(called.pk, first_ticket.pk)
        self.assertEqual(called.status, QueueTicket.STATUS_CALLED)


class ReminderTests(TestCase):
    def test_send_reminder_creates_log_marked_sent(self):
        patient = make_patient()
        department = make_department()
        appointment = Appointment.objects.create(
            patient=patient, department=department,
            appointment_date=timezone.localdate(), appointment_time=datetime.time(9, 0),
        )
        log = services.send_reminder(appointment)
        self.assertEqual(log.status, 'SENT')
        self.assertIn(patient.full_name, log.message_preview)
        self.assertIn(department.name, log.message_preview)


class DashboardServiceTests(TestCase):
    def test_dashboard_metrics_counts_today_only(self):
        department = make_department()
        patient = make_patient()
        today_appt = Appointment.objects.create(
            patient=patient, department=department,
            appointment_date=timezone.localdate(), appointment_time=datetime.time(9, 0),
        )
        other_patient = make_patient(id_or_passport_number='other-id')
        Appointment.objects.create(
            patient=other_patient, department=department,
            appointment_date=timezone.localdate() + datetime.timedelta(days=1), appointment_time=datetime.time(9, 0),
        )

        metrics = services.dashboard_metrics()
        self.assertEqual(metrics['appointments_today'], 1)

        services.check_in_patient(today_appt)
        metrics = services.dashboard_metrics()
        self.assertEqual(metrics['checked_in'], 1)
        self.assertEqual(metrics['waiting'], 1)

    def test_queue_delay_insight_levels(self):
        department = make_department(average_consultation_minutes=10)
        quiet = services.queue_delay_insight(department)
        self.assertEqual(quiet['level'], 'quiet')

        patient = make_patient()
        appointment = Appointment.objects.create(
            patient=patient, department=department,
            appointment_date=timezone.localdate(), appointment_time=datetime.time(9, 0),
        )
        services.check_in_patient(appointment)
        normal = services.queue_delay_insight(department)
        self.assertEqual(normal['level'], 'normal')
        self.assertIn(department.name, normal['message'])
