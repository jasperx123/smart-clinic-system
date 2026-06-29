from django.urls import path

from . import views

app_name = "clinic"

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("appointments/", views.appointments, name="appointments"),
    path("appointments/<int:pk>/action/", views.appointment_action, name="appointment_action"),
    path("patient/", views.patient_page, name="patient"),
    path("doctor/", views.doctor_page, name="doctor"),
    path("doctor/appointments/<int:pk>/status/", views.doctor_appointment_status, name="doctor_appointment_status"),
    path("account/", views.account_view, name="account"),
    path("dashboard/", views.dashboard, name="dashboard"),
]
