from datetime import datetime

from django.contrib.auth.models import User
from django.db import models


class UserProfile(models.Model):
    ROLE_PATIENT = "patient"
    ROLE_DOCTOR = "doctor"

    ROLE_CHOICES = [
        (ROLE_PATIENT, "Patient"),
        (ROLE_DOCTOR, "Doctor"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_PATIENT)
    mobile_number = models.CharField(max_length=20, blank=True)
    medical_registration_id = models.CharField(max_length=120, blank=True)
    specialty = models.CharField(max_length=120, blank=True, help_text="Doctor's specialty (e.g., General Medicine, Pediatrics, Dermatology, Dental)")

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class DoctorAvailability(models.Model):
    doctor = models.OneToOneField(User, on_delete=models.CASCADE, related_name="availability")
    lunch_start = models.TimeField(blank=True, null=True)
    lunch_end = models.TimeField(blank=True, null=True)
    tomorrow_available = models.BooleanField(default=True)

    def __str__(self):
        return f"Availability - {self.doctor.username}"


class Appointment(models.Model):
    STATUS_BOOKED = "Booked"
    STATUS_CHECKED_IN = "Checked In"
    STATUS_COMPLETED = "Completed"
    STATUS_RESCHEDULED = "Rescheduled"
    STATUS_CANCELLED = "Cancelled"
    STATUS_DOCTOR_UNAVAILABLE = "Doctor Unavailable"

    STATUS_CHOICES = [
        (STATUS_BOOKED, "Booked"),
        (STATUS_CHECKED_IN, "Checked In"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_RESCHEDULED, "Rescheduled"),
        (STATUS_CANCELLED, "Cancelled"),
        (STATUS_DOCTOR_UNAVAILABLE, "Doctor Unavailable"),
    ]

    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="patient_appointments")
    doctor = models.ForeignKey(User, on_delete=models.CASCADE, related_name="doctor_appointments")
    department = models.CharField(max_length=120)
    date = models.DateField()
    time = models.TimeField()
    duration = models.PositiveSmallIntegerField(default=20)
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default=STATUS_BOOKED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "time"]

    def start_minutes(self):
        return self.time.hour * 60 + self.time.minute

    def end_minutes(self):
        return self.start_minutes() + self.duration

    def start_datetime(self):
        return datetime.combine(self.date, self.time)

    def __str__(self):
        return f"{self.patient.username} - {self.doctor.username} @ {self.date} {self.time}"


class DoctorUnavailabilityEvent(models.Model):
    doctor = models.ForeignKey(User, on_delete=models.CASCADE, related_name="unavailability_events")
    date = models.DateField()
    is_full_day = models.BooleanField(default=False)
    start = models.TimeField(blank=True, null=True)
    duration = models.PositiveSmallIntegerField(default=30)
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def start_minutes(self):
        if self.is_full_day:
            return 0
        return self.start.hour * 60 + self.start.minute if self.start else 0

    def end_minutes(self):
        if self.is_full_day:
            return 24 * 60
        return self.start_minutes() + self.duration


class PatientAlert(models.Model):
    PRIORITY_NORMAL = "normal"
    PRIORITY_HIGH = "high"
    PRIORITY_URGENT = "urgent"

    PRIORITY_CHOICES = [
        (PRIORITY_NORMAL, "Normal"),
        (PRIORITY_HIGH, "High"),
        (PRIORITY_URGENT, "Urgent"),
    ]

    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="alerts")
    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name="alerts")
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default=PRIORITY_NORMAL)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Prescription(models.Model):
    doctor = models.ForeignKey(User, on_delete=models.CASCADE, related_name="prescriptions")
    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_prescriptions", blank=True, null=True)
    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.CASCADE,
        related_name="prescriptions",
        blank=True,
        null=True,
    )
    patient_name = models.CharField(max_length=120)
    file = models.FileField(upload_to="prescriptions/")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        patient_label = self.patient.username if self.patient else self.patient_name
        return f"Prescription by {self.doctor.username} for {patient_label}"
