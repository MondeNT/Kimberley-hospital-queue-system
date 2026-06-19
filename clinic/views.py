import csv
import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from . import services
from .decorators import role_required
from .forms import (
    AppointmentFilterForm, AppointmentForm, DepartmentForm, PatientForm,
    PatientLookupForm, PatientSearchForm, QueueStatusForm, StaffCreationForm,
    VisitNoteForm,
)
from .models import Appointment, Department, Patient, QueueTicket, StaffProfile, VisitNote


# ---------------------------------------------------------------------------
# Landing / dashboard
# ---------------------------------------------------------------------------

def landing(request):
    if request.user.is_authenticated and hasattr(request.user, 'staffprofile'):
        return redirect('clinic:dashboard')
    return redirect('home')


@login_required
def dashboard(request):
    profile = getattr(request.user, 'staffprofile', None)
    metrics = services.dashboard_metrics()

    insights = []
    departments = Department.objects.filter(is_active=True)
    if profile and profile.department:
        departments = [profile.department]
    for department in departments:
        insights.append(services.queue_delay_insight(department))

    today_queue = QueueTicket.objects.filter(arrival_time__date=timezone.localdate()).select_related(
        'patient', 'department',
    )
    upcoming_appointments = Appointment.objects.filter(
        appointment_date__gte=timezone.localdate(),
    ).exclude(status=Appointment.STATUS_CANCELLED).select_related('patient', 'department')[:10]
    recently_completed = QueueTicket.objects.filter(
        status=QueueTicket.STATUS_COMPLETED,
    ).select_related('patient', 'department').order_by('-completed_time')[:10]
    longest_waiting = today_queue.filter(status=QueueTicket.STATUS_WAITING).order_by('arrival_time')[:10]

    context = {
        'profile': profile,
        'metrics': metrics,
        'insights': insights,
        'today_queue': today_queue[:15],
        'upcoming_appointments': upcoming_appointments,
        'recently_completed': recently_completed,
        'longest_waiting': longest_waiting,
    }
    return render(request, 'clinic/dashboard.html', context)


# ---------------------------------------------------------------------------
# Departments (Admin only)
# ---------------------------------------------------------------------------

@role_required(StaffProfile.ROLE_ADMIN)
def department_list(request):
    departments = Department.objects.all()
    return render(request, 'clinic/department_list.html', {'departments': departments})


@role_required(StaffProfile.ROLE_ADMIN)
def department_form(request, pk=None):
    department = get_object_or_404(Department, pk=pk) if pk else None
    if request.method == 'POST':
        form = DepartmentForm(request.POST, instance=department)
        if form.is_valid():
            form.save()
            messages.success(request, f"Department '{form.instance.name}' saved.")
            return redirect('clinic:department_list')
    else:
        form = DepartmentForm(instance=department)
    return render(request, 'clinic/department_form.html', {'form': form, 'department': department})


# ---------------------------------------------------------------------------
# Staff (Admin only)
# ---------------------------------------------------------------------------

@role_required(StaffProfile.ROLE_ADMIN)
def staff_list(request):
    staff = StaffProfile.objects.select_related('user', 'department')
    return render(request, 'clinic/staff_list.html', {'staff': staff})


@role_required(StaffProfile.ROLE_ADMIN)
def staff_create(request):
    if request.method == 'POST':
        form = StaffCreationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Staff member created.")
            return redirect('clinic:staff_list')
    else:
        form = StaffCreationForm()
    return render(request, 'clinic/staff_form.html', {'form': form})


# ---------------------------------------------------------------------------
# Patients
# ---------------------------------------------------------------------------

@login_required
def patient_list(request):
    form = PatientSearchForm(request.GET or None)
    patients = Patient.objects.all()
    query = form.cleaned_data.get('q') if form.is_valid() else None
    if query:
        patients = patients.filter(
            Q(first_name__icontains=query) | Q(last_name__icontains=query)
            | Q(patient_number__icontains=query) | Q(id_or_passport_number__icontains=query)
            | Q(phone_number__icontains=query)
        )
    return render(request, 'clinic/patient_list.html', {'patients': patients, 'form': form})


@role_required(StaffProfile.ROLE_RECEPTION)
def patient_register(request):
    if request.method == 'POST':
        form = PatientForm(request.POST)
        if form.is_valid():
            patient = form.save()
            messages.success(request, f"Patient {patient.full_name} registered as {patient.patient_number}.")
            return redirect('clinic:patient_detail', pk=patient.pk)
    else:
        form = PatientForm()
    return render(request, 'clinic/patient_form.html', {'form': form})


@role_required(StaffProfile.ROLE_RECEPTION)
def patient_edit(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    if request.method == 'POST':
        form = PatientForm(request.POST, instance=patient)
        if form.is_valid():
            form.save()
            messages.success(request, "Patient details updated.")
            return redirect('clinic:patient_detail', pk=patient.pk)
    else:
        form = PatientForm(instance=patient)
    return render(request, 'clinic/patient_form.html', {'form': form, 'patient': patient})


@login_required
def patient_detail(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    appointments = patient.appointments.select_related('department').all()
    queue_history = patient.queue_tickets.select_related('department').all()
    visit_notes = patient.visit_notes.select_related('staff_member').all()
    note_form = VisitNoteForm()
    return render(request, 'clinic/patient_detail.html', {
        'patient': patient,
        'appointments': appointments,
        'queue_history': queue_history,
        'visit_notes': visit_notes,
        'note_form': note_form,
    })


@role_required(StaffProfile.ROLE_CLINIC)
def add_visit_note(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    if request.method == 'POST':
        form = VisitNoteForm(request.POST)
        if form.is_valid():
            note = form.save(commit=False)
            note.patient = patient
            note.staff_member = request.user
            appointment_id = request.POST.get('appointment_id')
            if appointment_id:
                note.appointment_id = appointment_id
            note.save()
            messages.success(request, "Visit note added.")
    return redirect('clinic:patient_detail', pk=patient.pk)


# ---------------------------------------------------------------------------
# Appointments
# ---------------------------------------------------------------------------

@login_required
def appointment_list(request):
    form = AppointmentFilterForm(request.GET or None)
    appointments = Appointment.objects.select_related('patient', 'department')

    if form.is_valid():
        if form.cleaned_data.get('date'):
            appointments = appointments.filter(appointment_date=form.cleaned_data['date'])
        if form.cleaned_data.get('department'):
            appointments = appointments.filter(department=form.cleaned_data['department'])
        if form.cleaned_data.get('status'):
            appointments = appointments.filter(status=form.cleaned_data['status'])
        if form.cleaned_data.get('q'):
            q = form.cleaned_data['q']
            appointments = appointments.filter(
                Q(patient__first_name__icontains=q) | Q(patient__last_name__icontains=q)
                | Q(patient__patient_number__icontains=q)
            )

    return render(request, 'clinic/appointment_list.html', {'appointments': appointments, 'form': form})


@login_required
def today_appointments(request):
    appointments = Appointment.objects.filter(
        appointment_date=timezone.localdate(),
    ).select_related('patient', 'department')
    return render(request, 'clinic/appointment_today.html', {'appointments': appointments})


@role_required(StaffProfile.ROLE_RECEPTION)
def appointment_book(request):
    if request.method == 'POST':
        form = AppointmentForm(request.POST)
        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.created_by = request.user
            appointment.save()
            messages.success(request, "Appointment booked successfully.")
            return redirect('clinic:appointment_detail', pk=appointment.pk)
        else:
            for error in form.non_field_errors():
                messages.error(request, error)
    else:
        form = AppointmentForm()
    return render(request, 'clinic/appointment_form.html', {'form': form})


@login_required
def appointment_detail(request, pk):
    appointment = get_object_or_404(Appointment.objects.select_related('patient', 'department'), pk=pk)
    queue_ticket = getattr(appointment, 'queue_ticket', None)
    reminder_logs = appointment.reminder_logs.all()
    return render(request, 'clinic/appointment_detail.html', {
        'appointment': appointment,
        'queue_ticket': queue_ticket,
        'reminder_logs': reminder_logs,
    })


@role_required(StaffProfile.ROLE_RECEPTION)
def appointment_edit(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk)
    if request.method == 'POST':
        form = AppointmentForm(request.POST, instance=appointment)
        if form.is_valid():
            form.save()
            messages.success(request, "Appointment updated.")
            return redirect('clinic:appointment_detail', pk=appointment.pk)
        else:
            for error in form.non_field_errors():
                messages.error(request, error)
    else:
        form = AppointmentForm(instance=appointment)
    return render(request, 'clinic/appointment_form.html', {'form': form, 'appointment': appointment})


@role_required(StaffProfile.ROLE_RECEPTION)
def appointment_cancel(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk)
    appointment.status = Appointment.STATUS_CANCELLED
    appointment.save(update_fields=['status', 'updated_at'])
    messages.success(request, "Appointment cancelled.")
    return redirect('clinic:appointment_detail', pk=appointment.pk)


@role_required(StaffProfile.ROLE_RECEPTION)
def send_reminder(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk)
    services.send_reminder(appointment)
    messages.success(request, "Reminder sent (simulated).")
    return redirect('clinic:appointment_detail', pk=appointment.pk)


# ---------------------------------------------------------------------------
# Queue management
# ---------------------------------------------------------------------------

@login_required
def queue_today(request):
    department_id = request.GET.get('department')
    tickets = QueueTicket.objects.filter(
        arrival_time__date=timezone.localdate(),
    ).select_related('patient', 'department')
    if department_id:
        tickets = tickets.filter(department_id=department_id)
    departments = Department.objects.filter(is_active=True)
    return render(request, 'clinic/queue_today.html', {
        'tickets': tickets, 'departments': departments, 'selected_department': department_id,
    })


@login_required
def queue_detail(request, pk):
    ticket = get_object_or_404(QueueTicket.objects.select_related('patient', 'department', 'appointment'), pk=pk)
    status_form = QueueStatusForm(instance=ticket)
    return render(request, 'clinic/queue_detail.html', {'ticket': ticket, 'status_form': status_form})


@role_required(StaffProfile.ROLE_RECEPTION)
def check_in_patient(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk)
    try:
        ticket = services.check_in_patient(appointment)
        messages.success(request, f"Checked in. Queue number: {ticket.queue_number}")
    except ValidationError as exc:
        messages.error(request, exc.message)
    return redirect('clinic:appointment_detail', pk=appointment.pk)


@role_required(StaffProfile.ROLE_CLINIC)
def call_next(request, department_id):
    department = get_object_or_404(Department, pk=department_id)
    ticket = services.call_next_patient(department)
    if ticket:
        messages.success(request, f"Called {ticket.patient.full_name} ({ticket.queue_number}).")
    else:
        messages.info(request, f"No patients waiting in {department.name}.")
    return redirect(f"{reverse('clinic:queue_today')}?department={department.pk}")


@role_required(StaffProfile.ROLE_CLINIC)
def update_queue_status(request, pk):
    ticket = get_object_or_404(QueueTicket, pk=pk)
    if request.method == 'POST':
        form = QueueStatusForm(request.POST, instance=ticket)
        if form.is_valid():
            services.update_queue_status(ticket, form.cleaned_data['status'])
            messages.success(request, "Queue status updated.")
    return redirect('clinic:queue_detail', pk=ticket.pk)


# ---------------------------------------------------------------------------
# Reports (Admin)
# ---------------------------------------------------------------------------

@role_required(StaffProfile.ROLE_ADMIN)
def reports(request):
    appointments_by_department = list(
        Appointment.objects.values('department__name').annotate(total=Count('id')).order_by('-total')
    )
    status_breakdown = list(
        Appointment.objects.values('status').annotate(total=Count('id'))
    )
    queue_status_breakdown = list(
        QueueTicket.objects.values('status').annotate(total=Count('id'))
    )
    daily_volume = list(
        Appointment.objects.values('appointment_date').annotate(total=Count('id')).order_by('appointment_date')
    )
    staff_activity = list(
        VisitNote.objects.values('staff_member__username').annotate(total=Count('id')).order_by('-total')
    )

    total_appointments = Appointment.objects.count()
    missed_count = Appointment.objects.filter(status=Appointment.STATUS_MISSED).count()
    no_show_rate = round((missed_count / total_appointments) * 100, 1) if total_appointments else 0

    avg_wait_by_department = []
    for department in Department.objects.filter(is_active=True):
        completed = QueueTicket.objects.filter(
            department=department, status=QueueTicket.STATUS_COMPLETED, completed_time__isnull=False,
        )
        if completed.exists():
            waits = [(t.completed_time - t.arrival_time).total_seconds() / 60 for t in completed]
            avg_wait_by_department.append({'department': department.name, 'avg_minutes': round(sum(waits) / len(waits), 1)})

    context = {
        'appointments_by_department': json.dumps(appointments_by_department, default=str),
        'status_breakdown': json.dumps(status_breakdown, default=str),
        'queue_status_breakdown': json.dumps(queue_status_breakdown, default=str),
        'daily_volume': json.dumps(daily_volume, default=str),
        'staff_activity': json.dumps(staff_activity, default=str),
        'avg_wait_by_department': json.dumps(avg_wait_by_department, default=str),
        'no_show_rate': no_show_rate,
    }
    return render(request, 'clinic/reports.html', context)


@role_required(StaffProfile.ROLE_ADMIN)
def export_appointments_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="appointments.csv"'
    writer = csv.writer(response)
    writer.writerow(['Patient', 'Department', 'Date', 'Time', 'Status', 'Reason'])
    for appt in Appointment.objects.select_related('patient', 'department'):
        writer.writerow([
            appt.patient.full_name, appt.department.name, appt.appointment_date,
            appt.appointment_time, appt.get_status_display(), appt.reason_for_visit,
        ])
    return response


@role_required(StaffProfile.ROLE_ADMIN)
def export_queue_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="queue_tickets.csv"'
    writer = csv.writer(response)
    writer.writerow(['Queue Number', 'Patient', 'Department', 'Status', 'Arrival', 'Called', 'Completed'])
    for ticket in QueueTicket.objects.select_related('patient', 'department'):
        writer.writerow([
            ticket.queue_number, ticket.patient.full_name, ticket.department.name,
            ticket.get_status_display(), ticket.arrival_time, ticket.called_time, ticket.completed_time,
        ])
    return response


@role_required(StaffProfile.ROLE_ADMIN)
def export_patients_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="patients.csv"'
    writer = csv.writer(response)
    writer.writerow(['Patient Number', 'Name', 'ID/Passport', 'Phone', 'Medical Aid'])
    for patient in Patient.objects.all():
        writer.writerow([
            patient.patient_number, patient.full_name, patient.id_or_passport_number,
            patient.phone_number, 'Yes' if patient.medical_aid_status else 'No',
        ])
    return response


# ---------------------------------------------------------------------------
# Public patient lookup (no login required)
# ---------------------------------------------------------------------------

def patient_lookup(request):
    result = None
    form = PatientLookupForm(request.GET or None)
    if form.is_valid():
        reference = form.cleaned_data['reference_number'].strip()
        patient = Patient.objects.filter(patient_number__iexact=reference).first()
        if patient:
            result = {
                'patient': patient,
                'appointments': patient.appointments.order_by('-appointment_date')[:5],
                'queue_tickets': patient.queue_tickets.order_by('-arrival_time')[:5],
            }
        else:
            messages.error(request, "No record found for that reference number.")
    return render(request, 'clinic/patient_lookup.html', {'form': form, 'result': result})
