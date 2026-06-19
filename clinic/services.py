"""
Business logic for the appointment/queue workflow, kept out of views so it is
independently testable and reusable (views, the seed command, and tests all
call the same functions instead of duplicating rules).
"""
from django.core.exceptions import ValidationError
from django.db.models import Avg, Count
from django.utils import timezone


def generate_patient_number():
    """KBH-PT-0001, KBH-PT-0002, ... based on the highest existing id."""
    from .models import Patient

    last = Patient.objects.order_by('-id').first()
    next_id = (last.id + 1) if last else 1
    return f"KBH-PT-{next_id:04d}"


def generate_queue_number(department, on_date=None):
    """Department-prefixed queue numbers that reset daily, e.g. GOP-001."""
    from .models import QueueTicket

    on_date = on_date or timezone.localdate()
    count_today = QueueTicket.objects.filter(
        department=department, arrival_time__date=on_date,
    ).count()
    return f"{department.prefix}-{count_today + 1:03d}"


def validate_appointment_slot(patient, department, appointment_date, appointment_time, instance=None):
    """Raises ValidationError if the slot is double-booked or the department is full for the day."""
    from .models import Appointment

    clashing = Appointment.objects.filter(
        patient=patient, appointment_date=appointment_date, appointment_time=appointment_time,
    ).exclude(status=Appointment.STATUS_CANCELLED)
    if instance and instance.pk:
        clashing = clashing.exclude(pk=instance.pk)
    if clashing.exists():
        raise ValidationError("This patient already has an appointment at that date and time.")

    same_day = Appointment.objects.filter(
        department=department, appointment_date=appointment_date,
    ).exclude(status=Appointment.STATUS_CANCELLED)
    if instance and instance.pk:
        same_day = same_day.exclude(pk=instance.pk)
    if same_day.count() >= department.daily_appointment_limit:
        raise ValidationError(
            f"{department.name} has reached its daily appointment limit "
            f"({department.daily_appointment_limit}) for {appointment_date}."
        )


def check_in_patient(appointment):
    """Creates the queue ticket for an appointment and marks it Checked In."""
    from .models import Appointment, QueueTicket

    if hasattr(appointment, 'queue_ticket'):
        raise ValidationError("This appointment already has a queue ticket.")

    ticket = QueueTicket.objects.create(
        appointment=appointment,
        patient=appointment.patient,
        department=appointment.department,
        queue_number=generate_queue_number(appointment.department),
    )
    appointment.status = Appointment.STATUS_CHECKED_IN
    appointment.save(update_fields=['status', 'updated_at'])
    return ticket


def call_next_patient(department):
    """Calls the longest-waiting ticket in the department, if any."""
    from .models import QueueTicket

    ticket = QueueTicket.objects.filter(
        department=department, status=QueueTicket.STATUS_WAITING,
    ).order_by('arrival_time').first()
    if ticket:
        update_queue_status(ticket, QueueTicket.STATUS_CALLED)
    return ticket


def update_queue_status(ticket, new_status):
    """Central place that stamps called_time/completed_time on status transitions."""
    from .models import QueueTicket

    ticket.status = new_status
    if new_status in (QueueTicket.STATUS_CALLED, QueueTicket.STATUS_IN_CONSULTATION) and not ticket.called_time:
        ticket.called_time = timezone.now()
    if new_status == QueueTicket.STATUS_COMPLETED:
        ticket.completed_time = timezone.now()
        if ticket.appointment:
            from .models import Appointment
            ticket.appointment.status = Appointment.STATUS_COMPLETED
            ticket.appointment.save(update_fields=['status', 'updated_at'])
    ticket.save()
    return ticket


def queue_delay_insight(department):
    """
    Rule-based "AI Queue Delay Insight". No external AI call is made; this is a
    small, swappable function so a real model/API could replace its body later
    without changing any caller.
    """
    from .models import QueueTicket

    today = timezone.localdate()
    waiting_count = QueueTicket.objects.filter(
        department=department, status=QueueTicket.STATUS_WAITING, arrival_time__date=today,
    ).count()
    completed_today = QueueTicket.objects.filter(
        department=department, status=QueueTicket.STATUS_COMPLETED, arrival_time__date=today,
    ).count()

    avg_minutes = department.average_consultation_minutes
    estimated_low = waiting_count * avg_minutes
    estimated_high = (waiting_count + 1) * avg_minutes

    if waiting_count == 0:
        level = 'quiet'
        message = f"{department.name} has no patients waiting right now."
    elif waiting_count <= 3:
        level = 'normal'
        message = (
            f"{department.name} is running normally. Estimated delay is "
            f"{estimated_low}-{estimated_high} minutes for newly arriving patients."
        )
    else:
        level = 'busy'
        message = (
            f"{department.name} is currently busy with {waiting_count} patients waiting. "
            f"Estimated delay is {estimated_low}-{estimated_high} minutes. "
            f"Consider sending reminder updates to later appointments."
        )

    return {
        'department': department,
        'waiting_count': waiting_count,
        'completed_today': completed_today,
        'estimated_low': estimated_low,
        'estimated_high': estimated_high,
        'level': level,
        'message': message,
    }


def dashboard_metrics():
    """Aggregate counts/averages used by the staff dashboard."""
    from .models import Appointment, Department, QueueTicket

    today = timezone.localdate()
    appointments_today = Appointment.objects.filter(appointment_date=today)
    tickets_today = QueueTicket.objects.filter(arrival_time__date=today)
    completed_tickets = tickets_today.filter(status=QueueTicket.STATUS_COMPLETED, completed_time__isnull=False)

    avg_wait_seconds = 0
    if completed_tickets.exists():
        waits = [
            (t.completed_time - t.arrival_time).total_seconds()
            for t in completed_tickets
        ]
        avg_wait_seconds = sum(waits) / len(waits)

    busiest = (
        tickets_today.values('department__name')
        .annotate(total=Count('id'))
        .order_by('-total')
        .first()
    )

    return {
        'appointments_today': appointments_today.count(),
        'checked_in': appointments_today.filter(status=Appointment.STATUS_CHECKED_IN).count(),
        'waiting': tickets_today.filter(status=QueueTicket.STATUS_WAITING).count(),
        'completed': appointments_today.filter(status=Appointment.STATUS_COMPLETED).count(),
        'missed': appointments_today.filter(status=Appointment.STATUS_MISSED).count(),
        'average_waiting_minutes': round(avg_wait_seconds / 60, 1) if avg_wait_seconds else 0,
        'busiest_department': busiest['department__name'] if busiest else None,
    }


def build_reminder_message(appointment):
    return (
        f"Dear {appointment.patient.full_name}, this is a reminder of your appointment "
        f"at Kimberley Hospital on {appointment.appointment_date:%d %B %Y} "
        f"at {appointment.appointment_time:%H:%M} for {appointment.department.name}."
    )


def send_reminder(appointment, reminder_type='SMS'):
    """No real SMS/email API is called; this simulates sending and logs it."""
    from .models import ReminderLog

    log = ReminderLog.objects.create(
        appointment=appointment,
        reminder_type=reminder_type,
        message_preview=build_reminder_message(appointment),
        status=ReminderLog.STATUS_SENT,
        sent_at=timezone.now(),
    )
    return log
