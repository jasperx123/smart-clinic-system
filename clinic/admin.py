from django.contrib import admin

from .models import (
    Appointment,
    DoctorAvailability,
    DoctorUnavailabilityEvent,
    PatientAlert,
    Prescription,
    UserProfile,
)

admin.site.register(UserProfile)
admin.site.register(DoctorAvailability)
admin.site.register(Appointment)
admin.site.register(DoctorUnavailabilityEvent)
admin.site.register(PatientAlert)
admin.site.register(Prescription)
