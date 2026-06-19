from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User

from . import services
from .models import Appointment, Department, Patient, QueueTicket, StaffProfile, VisitNote

BULMA_INPUT = {'class': 'input'}
BULMA_SELECT = {'class': 'select is-fullwidth'}
BULMA_TEXTAREA = {'class': 'textarea'}


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = [
            'name', 'prefix', 'description', 'daily_appointment_limit',
            'average_consultation_minutes', 'is_active',
        ]
        widgets = {
            'name': forms.TextInput(attrs=BULMA_INPUT),
            'prefix': forms.TextInput(attrs=BULMA_INPUT),
            'description': forms.Textarea(attrs={**BULMA_TEXTAREA, 'rows': 3}),
            'daily_appointment_limit': forms.NumberInput(attrs=BULMA_INPUT),
            'average_consultation_minutes': forms.NumberInput(attrs=BULMA_INPUT),
            'is_active': forms.CheckboxInput(attrs={'class': 'checkbox-input'}),
        }


class PatientForm(forms.ModelForm):
    class Meta:
        model = Patient
        fields = [
            'first_name', 'last_name', 'id_or_passport_number', 'date_of_birth',
            'gender', 'phone_number', 'email', 'address', 'emergency_contact_name',
            'emergency_contact_number', 'medical_aid_status', 'notes',
        ]
        widgets = {
            'first_name': forms.TextInput(attrs=BULMA_INPUT),
            'last_name': forms.TextInput(attrs=BULMA_INPUT),
            'id_or_passport_number': forms.TextInput(attrs=BULMA_INPUT),
            'date_of_birth': forms.DateInput(attrs={**BULMA_INPUT, 'type': 'date'}),
            'gender': forms.Select(attrs=BULMA_SELECT),
            'phone_number': forms.TextInput(attrs=BULMA_INPUT),
            'email': forms.EmailInput(attrs=BULMA_INPUT),
            'address': forms.Textarea(attrs={**BULMA_TEXTAREA, 'rows': 2}),
            'emergency_contact_name': forms.TextInput(attrs=BULMA_INPUT),
            'emergency_contact_number': forms.TextInput(attrs=BULMA_INPUT),
            'medical_aid_status': forms.CheckboxInput(attrs={'class': 'checkbox-input'}),
            'notes': forms.Textarea(attrs={**BULMA_TEXTAREA, 'rows': 2}),
        }


class PatientSearchForm(forms.Form):
    q = forms.CharField(
        required=False, label='Search',
        widget=forms.TextInput(attrs={**BULMA_INPUT, 'placeholder': 'Name, patient number, ID or phone'}),
    )


class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ['patient', 'department', 'appointment_date', 'appointment_time', 'reason_for_visit']
        widgets = {
            'patient': forms.Select(attrs=BULMA_SELECT),
            'department': forms.Select(attrs=BULMA_SELECT),
            'appointment_date': forms.DateInput(attrs={**BULMA_INPUT, 'type': 'date'}),
            'appointment_time': forms.TimeInput(attrs={**BULMA_INPUT, 'type': 'time'}),
            'reason_for_visit': forms.TextInput(attrs=BULMA_INPUT),
        }

    def clean(self):
        cleaned_data = super().clean()
        patient = cleaned_data.get('patient')
        department = cleaned_data.get('department')
        appointment_date = cleaned_data.get('appointment_date')
        appointment_time = cleaned_data.get('appointment_time')
        if patient and department and appointment_date and appointment_time:
            services.validate_appointment_slot(
                patient, department, appointment_date, appointment_time, instance=self.instance,
            )
        return cleaned_data


class AppointmentFilterForm(forms.Form):
    date = forms.DateField(required=False, widget=forms.DateInput(attrs={**BULMA_INPUT, 'type': 'date'}))
    department = forms.ModelChoiceField(
        queryset=Department.objects.filter(is_active=True), required=False, widget=forms.Select(attrs=BULMA_SELECT),
    )
    status = forms.ChoiceField(
        choices=[('', 'Any status')] + Appointment.STATUS_CHOICES, required=False, widget=forms.Select(attrs=BULMA_SELECT),
    )
    q = forms.CharField(required=False, widget=forms.TextInput(attrs={**BULMA_INPUT, 'placeholder': 'Search patient'}))


class QueueStatusForm(forms.ModelForm):
    class Meta:
        model = QueueTicket
        fields = ['status']
        widgets = {'status': forms.Select(attrs=BULMA_SELECT)}


class VisitNoteForm(forms.ModelForm):
    class Meta:
        model = VisitNote
        fields = ['note']
        widgets = {'note': forms.Textarea(attrs={**BULMA_TEXTAREA, 'rows': 3, 'placeholder': 'Visit note...'})}


class StyledAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update(BULMA_INPUT)
        self.fields['password'].widget.attrs.update(BULMA_INPUT)


class StaffCreationForm(forms.Form):
    username = forms.CharField(widget=forms.TextInput(attrs=BULMA_INPUT))
    first_name = forms.CharField(widget=forms.TextInput(attrs=BULMA_INPUT))
    last_name = forms.CharField(widget=forms.TextInput(attrs=BULMA_INPUT))
    email = forms.EmailField(required=False, widget=forms.EmailInput(attrs=BULMA_INPUT))
    password = forms.CharField(widget=forms.PasswordInput(attrs=BULMA_INPUT))
    role = forms.ChoiceField(choices=StaffProfile.ROLE_CHOICES, widget=forms.Select(attrs=BULMA_SELECT))
    department = forms.ModelChoiceField(
        queryset=Department.objects.filter(is_active=True), required=False, widget=forms.Select(attrs=BULMA_SELECT),
    )
    phone_number = forms.CharField(required=False, widget=forms.TextInput(attrs=BULMA_INPUT))

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("A user with that username already exists.")
        return username

    def save(self):
        user = User.objects.create_user(
            username=self.cleaned_data['username'],
            first_name=self.cleaned_data['first_name'],
            last_name=self.cleaned_data['last_name'],
            email=self.cleaned_data['email'],
            password=self.cleaned_data['password'],
        )
        return StaffProfile.objects.create(
            user=user,
            role=self.cleaned_data['role'],
            department=self.cleaned_data['department'],
            phone_number=self.cleaned_data['phone_number'],
        )


class PatientLookupForm(forms.Form):
    reference_number = forms.CharField(
        label='Patient or appointment reference number',
        widget=forms.TextInput(attrs={**BULMA_INPUT, 'placeholder': 'e.g. KBH-PT-0001'}),
    )
