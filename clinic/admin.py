from django.contrib import admin

from .models import Appointment, Department, Patient, QueueTicket, ReminderLog, StaffProfile, VisitNote


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'prefix', 'daily_appointment_limit', 'average_consultation_minutes', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'prefix')


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'department', 'phone_number', 'is_active')
    list_filter = ('role', 'department', 'is_active')
    search_fields = ('user__username', 'user__first_name', 'user__last_name')


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ('patient_number', 'first_name', 'last_name', 'id_or_passport_number', 'phone_number', 'medical_aid_status')
    search_fields = ('patient_number', 'first_name', 'last_name', 'id_or_passport_number', 'phone_number')
    list_filter = ('medical_aid_status', 'gender')


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('patient', 'department', 'appointment_date', 'appointment_time', 'status')
    list_filter = ('status', 'department', 'appointment_date')
    search_fields = ('patient__first_name', 'patient__last_name', 'patient__patient_number')


@admin.register(QueueTicket)
class QueueTicketAdmin(admin.ModelAdmin):
    list_display = ('queue_number', 'patient', 'department', 'status', 'arrival_time', 'called_time', 'completed_time')
    list_filter = ('status', 'department')
    search_fields = ('queue_number', 'patient__first_name', 'patient__last_name')


@admin.register(VisitNote)
class VisitNoteAdmin(admin.ModelAdmin):
    list_display = ('patient', 'staff_member', 'created_at')
    search_fields = ('patient__first_name', 'patient__last_name', 'note')


@admin.register(ReminderLog)
class ReminderLogAdmin(admin.ModelAdmin):
    list_display = ('appointment', 'reminder_type', 'status', 'sent_at', 'created_at')
    list_filter = ('reminder_type', 'status')
