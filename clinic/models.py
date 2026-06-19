from django.conf import settings
from django.db import models
from django.utils import timezone


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    prefix = models.CharField(
        max_length=5, unique=True,
        help_text="Short code used for patient/queue numbers, e.g. GOP",
    )
    description = models.TextField(blank=True)
    daily_appointment_limit = models.PositiveIntegerField(default=30)
    average_consultation_minutes = models.PositiveIntegerField(default=15)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.prefix})"


class StaffProfile(models.Model):
    ROLE_ADMIN = 'ADMIN'
    ROLE_RECEPTION = 'RECEPTION'
    ROLE_CLINIC = 'CLINIC'
    ROLE_CHOICES = [
        (ROLE_ADMIN, 'Admin'),
        (ROLE_RECEPTION, 'Reception Staff'),
        (ROLE_CLINIC, 'Clinic Staff'),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='staffprofile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name='staff')
    phone_number = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.get_role_display()})"

    @property
    def is_admin(self):
        return self.role == self.ROLE_ADMIN

    @property
    def is_reception(self):
        return self.role == self.ROLE_RECEPTION

    @property
    def is_clinic_staff(self):
        return self.role == self.ROLE_CLINIC


class Patient(models.Model):
    GENDER_CHOICES = [
        ('M', 'Male'),
        ('F', 'Female'),
        ('O', 'Other'),
    ]

    patient_number = models.CharField(max_length=20, unique=True, editable=False)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    id_or_passport_number = models.CharField(max_length=30, unique=True)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES)
    phone_number = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    emergency_contact_name = models.CharField(max_length=150, blank=True)
    emergency_contact_number = models.CharField(max_length=20, blank=True)
    medical_aid_status = models.BooleanField(default=False, verbose_name="Has medical aid")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.full_name} ({self.patient_number})"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def save(self, *args, **kwargs):
        if not self.patient_number:
            from . import services
            self.patient_number = services.generate_patient_number()
        super().save(*args, **kwargs)


class Appointment(models.Model):
    STATUS_BOOKED = 'BOOKED'
    STATUS_CONFIRMED = 'CONFIRMED'
    STATUS_CHECKED_IN = 'CHECKED_IN'
    STATUS_CANCELLED = 'CANCELLED'
    STATUS_MISSED = 'MISSED'
    STATUS_COMPLETED = 'COMPLETED'
    STATUS_CHOICES = [
        (STATUS_BOOKED, 'Booked'),
        (STATUS_CONFIRMED, 'Confirmed'),
        (STATUS_CHECKED_IN, 'Checked In'),
        (STATUS_CANCELLED, 'Cancelled'),
        (STATUS_MISSED, 'Missed'),
        (STATUS_COMPLETED, 'Completed'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='appointments')
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='appointments')
    appointment_date = models.DateField()
    appointment_time = models.TimeField()
    reason_for_visit = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_BOOKED)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='appointments_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['appointment_date', 'appointment_time']
        constraints = [
            models.UniqueConstraint(
                fields=['patient', 'appointment_date', 'appointment_time'],
                name='unique_patient_slot',
            )
        ]

    def __str__(self):
        return f"{self.patient.full_name} - {self.department.name} on {self.appointment_date} {self.appointment_time}"


class QueueTicket(models.Model):
    STATUS_WAITING = 'WAITING'
    STATUS_CALLED = 'CALLED'
    STATUS_IN_CONSULTATION = 'IN_CONSULTATION'
    STATUS_SENT_TO_PHARMACY = 'SENT_TO_PHARMACY'
    STATUS_COMPLETED = 'COMPLETED'
    STATUS_NO_SHOW = 'NO_SHOW'
    STATUS_CHOICES = [
        (STATUS_WAITING, 'Waiting'),
        (STATUS_CALLED, 'Called'),
        (STATUS_IN_CONSULTATION, 'In Consultation'),
        (STATUS_SENT_TO_PHARMACY, 'Sent to Pharmacy'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_NO_SHOW, 'No Show'),
    ]

    appointment = models.OneToOneField(Appointment, on_delete=models.CASCADE, related_name='queue_ticket')
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='queue_tickets')
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='queue_tickets')
    queue_number = models.CharField(max_length=20)
    arrival_time = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_WAITING)
    called_time = models.DateTimeField(null=True, blank=True)
    completed_time = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['arrival_time']

    def __str__(self):
        return f"{self.queue_number} - {self.patient.full_name}"

    @property
    def waiting_minutes(self):
        end = self.called_time or timezone.now()
        delta = end - self.arrival_time
        return max(0, int(delta.total_seconds() // 60))


class VisitNote(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='visit_notes')
    appointment = models.ForeignKey(Appointment, on_delete=models.SET_NULL, null=True, blank=True, related_name='visit_notes')
    staff_member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='visit_notes')
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Note for {self.patient.full_name} on {self.created_at:%Y-%m-%d}"


class ReminderLog(models.Model):
    TYPE_SMS = 'SMS'
    TYPE_EMAIL = 'EMAIL'
    TYPE_CHOICES = [
        (TYPE_SMS, 'SMS'),
        (TYPE_EMAIL, 'Email'),
    ]
    STATUS_PENDING = 'PENDING'
    STATUS_SENT = 'SENT'
    STATUS_FAILED = 'FAILED'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_SENT, 'Sent'),
        (STATUS_FAILED, 'Failed'),
    ]

    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name='reminder_logs')
    reminder_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default=TYPE_SMS)
    message_preview = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_reminder_type_display()} reminder for {self.appointment}"
