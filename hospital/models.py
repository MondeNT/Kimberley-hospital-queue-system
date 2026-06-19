from django.db import models
from django.contrib.auth.models import AbstractUser



class AdminUser(AbstractUser):
    # Add related_name to avoid clashes with auth.User
    groups = models.ManyToManyField(
        'auth.Group',
        related_name='adminuser_set',  # This is the important part
        blank=True,
        help_text='The groups this user belongs to.',
        verbose_name='groups',
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        related_name='adminuser_set',  # This is the important part
        blank=True,
        help_text='Specific permissions for this user.',
        verbose_name='user permissions',
    )

    class Meta:
        verbose_name = 'Admin User'
        verbose_name_plural = 'Admin Users'

class Specialization(models.Model):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name

class Doctor(models.Model):
    name = models.CharField(max_length=100)
    contact_number = models.CharField(max_length=15, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    specialization = models.ForeignKey(Specialization, on_delete=models.CASCADE)  
    availability = models.CharField(max_length=100, blank=True, null=True)
    image = models.ImageField(upload_to='doctor_images/', blank=True, null=True)
    dynamic_fields = models.JSONField(default=dict)

    def __str__(self):
        return self.name
    

class PreAdmission(models.Model):
    surname = models.CharField(max_length=255)
    hospital_name = models.CharField(max_length=255)
    id_type = models.CharField(max_length=100)
    patient_id_number = models.CharField(max_length=50)
    date_of_admission = models.DateField()
    medical_aid_scheme = models.CharField(max_length=255, blank=True, null=True)
    medical_aid_number = models.CharField(max_length=50, blank=True, null=True)
    chronic_conditions = models.TextField(blank=True, null=True)
    current_medications = models.TextField(blank=True, null=True)
    emergency_contact_name = models.CharField(max_length=255)
    emergency_contact_phone = models.CharField(max_length=50)
    allergies = models.TextField(blank=True, null=True)

    def __str__(self):
        return f'{self.surname} - {self.hospital_name}'
    

class Field(models.Model):
    FIELD_TYPES = [
        ('text', 'Text'),
        ('email', 'Email'),
        ('number', 'Number'),
        ('select', 'Dropdown'),
    ]

    specialization = models.ForeignKey(Specialization, on_delete=models.CASCADE, related_name='fields')
    name = models.CharField(max_length=255)
    field_type = models.CharField(max_length=20, choices=FIELD_TYPES)

    def __str__(self):
        return f"{self.name} ({self.get_field_type_display()})"

