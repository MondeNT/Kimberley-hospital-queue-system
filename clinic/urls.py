from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import StyledAuthenticationForm

app_name = 'clinic'

urlpatterns = [
    path('', views.landing, name='landing'),
    path('login/', auth_views.LoginView.as_view(
        template_name='clinic/login.html', authentication_form=StyledAuthenticationForm,
    ), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),

    path('departments/', views.department_list, name='department_list'),
    path('departments/new/', views.department_form, name='department_create'),
    path('departments/<int:pk>/edit/', views.department_form, name='department_edit'),

    path('staff/', views.staff_list, name='staff_list'),
    path('staff/new/', views.staff_create, name='staff_create'),

    path('patients/', views.patient_list, name='patient_list'),
    path('patients/register/', views.patient_register, name='patient_register'),
    path('patients/<int:pk>/', views.patient_detail, name='patient_detail'),
    path('patients/<int:pk>/edit/', views.patient_edit, name='patient_edit'),
    path('patients/<int:pk>/add-note/', views.add_visit_note, name='add_visit_note'),

    path('appointments/', views.appointment_list, name='appointment_list'),
    path('appointments/today/', views.today_appointments, name='today_appointments'),
    path('appointments/book/', views.appointment_book, name='appointment_book'),
    path('appointments/<int:pk>/', views.appointment_detail, name='appointment_detail'),
    path('appointments/<int:pk>/edit/', views.appointment_edit, name='appointment_edit'),
    path('appointments/<int:pk>/cancel/', views.appointment_cancel, name='appointment_cancel'),
    path('appointments/<int:pk>/check-in/', views.check_in_patient, name='check_in_patient'),
    path('appointments/<int:pk>/send-reminder/', views.send_reminder, name='send_reminder'),

    path('queue/', views.queue_today, name='queue_today'),
    path('queue/<int:pk>/', views.queue_detail, name='queue_detail'),
    path('queue/<int:pk>/update-status/', views.update_queue_status, name='update_queue_status'),
    path('queue/call-next/<int:department_id>/', views.call_next, name='call_next'),

    path('reports/', views.reports, name='reports'),
    path('reports/export/appointments.csv', views.export_appointments_csv, name='export_appointments_csv'),
    path('reports/export/queue.csv', views.export_queue_csv, name='export_queue_csv'),
    path('reports/export/patients.csv', views.export_patients_csv, name='export_patients_csv'),

    path('lookup/', views.patient_lookup, name='patient_lookup'),
]
