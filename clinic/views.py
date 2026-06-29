from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.validators import RegexValidator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import (
    AppointmentForm,
    DoctorAvailabilityForm,
    DoctorUnavailabilityForm,
    AccountPasswordChangeForm,
    LoginForm,
    PatientRegistrationForm,
    ProfileUpdateForm,
    PrescriptionForm,
    RescheduleForm,
)
from .models import (
    Appointment,
    DoctorAvailability,
    DoctorUnavailabilityEvent,
    PatientAlert,
    Prescription,
    UserProfile,
)

def configure_login_extra_field(form, role):
    form.fields["extra"].validators = []
    
    if role == "doctor":
        form.fields["extra"].label = "Medical Registration ID"
        form.fields["extra"].required = True
        form.fields["extra"].widget.attrs.update({
            "inputmode": "text", 
            "maxlength": "120",
            "placeholder": "e.g. MED-2024-0001"
        })
        if "pattern" in form.fields["extra"].widget.attrs:
            del form.fields["extra"].widget.attrs["pattern"]
    else:
        form.fields["extra"].label = "Mobile Number"
        form.fields["extra"].required = True
        form.fields["extra"].widget.attrs.update({
            "inputmode": "numeric", 
            "pattern": "[0-9]{10}", 
            "maxlength": "10",
            "placeholder": "10-digit mobile number"
        })


def role_of(user):
    if not user.is_authenticated:
        return None
    try:
        return user.profile.role
    except UserProfile.DoesNotExist:
        return None


def get_doctor_availability(doctor_username):
    """Get doctor's availability settings"""
    try:
        return DoctorAvailability.objects.get(doctor__username=doctor_username)
    except DoctorAvailability.DoesNotExist:
        return type('DefaultAvailability', (), {
            'lunch_start': None,
            'lunch_end': None,
            'tomorrow_available': True
        })()


def is_doctor_on_lunch_now(doctor_username):
    """Check if doctor is currently on lunch break"""
    try:
        availability = DoctorAvailability.objects.get(doctor__username=doctor_username)
        if not availability.lunch_start or not availability.lunch_end:
            return False
        
        now = nowMinutes()
        lunch_start = time_to_minutes(availability.lunch_start)
        lunch_end = time_to_minutes(availability.lunch_end)
        
        return lunch_start <= now < lunch_end
    except DoctorAvailability.DoesNotExist:
        return False


def time_to_minutes(value):
    return value.hour * 60 + value.minute


def overlaps(start_a, end_a, start_b, end_b):
    return start_a < end_b and start_b < end_a


def appointment_conflict(doctor, date, time_obj, duration, ignore_id=None):
    candidate_start = time_to_minutes(time_obj)
    candidate_end = candidate_start + int(duration)

    queryset = Appointment.objects.filter(doctor=doctor, date=date).exclude(status=Appointment.STATUS_CANCELLED)
    if ignore_id:
        queryset = queryset.exclude(id=ignore_id)

    for item in queryset:
        start = item.start_minutes()
        end = item.end_minutes()
        if overlaps(candidate_start, candidate_end, start, end):
            return True
    return False


def patient_conflict(patient, date, time_obj, duration, ignore_id=None):
    candidate_start = time_to_minutes(time_obj)
    candidate_end = candidate_start + int(duration)

    queryset = Appointment.objects.filter(patient=patient, date=date).exclude(status=Appointment.STATUS_CANCELLED)
    if ignore_id:
        queryset = queryset.exclude(id=ignore_id)

    for item in queryset:
        start = item.start_minutes()
        end = item.end_minutes()
        if overlaps(candidate_start, candidate_end, start, end):
            return True
    return False


def available_slots_for_day(doctor, date, duration, ignore_id=None, patient=None):
    full_day_events = DoctorUnavailabilityEvent.objects.filter(
        doctor=doctor, date=date, is_full_day=True
    )
    if full_day_events.exists():
        return []
    
    slots = []
    clinic_open_mins = 9 * 60
    clinic_close_mins = 18 * 60
    step = 10
    duration = int(duration)

    for mins in range(clinic_open_mins, clinic_close_mins, step):
        end = mins + duration
        if end > clinic_close_mins:
            break
        hour = mins // 60
        minute = mins % 60
        candidate = datetime.strptime(f"{hour:02d}:{minute:02d}", "%H:%M").time()

        ok, _ = check_doctor_availability(doctor, date, candidate, duration)
        if not ok:
            continue
        if appointment_conflict(doctor, date, candidate, duration, ignore_id=ignore_id):
            continue
        if patient and patient_conflict(patient, date, candidate, duration, ignore_id=ignore_id):
            continue
        slots.append(candidate.strftime("%I:%M %p"))
    return slots


def check_doctor_availability(doctor, date, time_obj, duration):
    availability, _ = DoctorAvailability.objects.get_or_create(doctor=doctor)
    start = time_to_minutes(time_obj)
    end = start + int(duration)

    tomorrow = timezone.localdate() + timedelta(days=1)
    if date == tomorrow and not availability.tomorrow_available:
        return False, "Doctor is marked unavailable for tomorrow."

    if availability.lunch_start and availability.lunch_end and date == timezone.localdate():
        lunch_start = time_to_minutes(availability.lunch_start)
        lunch_end = time_to_minutes(availability.lunch_end)
        if overlaps(start, end, lunch_start, lunch_end):
            return False, "Doctor is on lunch break at selected time."

    events = DoctorUnavailabilityEvent.objects.filter(doctor=doctor, date=date)
    for event in events:
        if event.is_full_day:
            return False, f"Doctor is unavailable for the entire day. Reason: {event.reason}"
        elif overlaps(start, end, event.start_minutes(), event.end_minutes()):
            return False, "Doctor unavailable in selected slot."

    return True, ""


def home(request):
    doctors = User.objects.filter(profile__role=UserProfile.ROLE_DOCTOR).select_related("profile")
    doctor_cards = []

    for doctor in doctors:
        availability, _ = DoctorAvailability.objects.get_or_create(doctor=doctor)
        on_lunch = False
        if availability.lunch_start and availability.lunch_end:
            current = timezone.localtime().time()
            on_lunch = availability.lunch_start <= current < availability.lunch_end

        tomorrow = timezone.localdate() + timezone.timedelta(days=1)
        tomorrow_unavailable = DoctorUnavailabilityEvent.objects.filter(
            doctor=doctor, date=tomorrow, is_full_day=True
        ).exists()

        doctor_cards.append(
            {
                "username": doctor.username,
                "name": doctor.get_full_name() or doctor.username,
                "specialty": getattr(doctor.profile, "specialty", "General"),
                "status": "Unavailable (Lunch Break)" if on_lunch else "Available",
                "is_available": not on_lunch,
                "tomorrow": "On leave tomorrow" if not availability.tomorrow_available or tomorrow_unavailable else "Available tomorrow",
            }
        )

    return render(request, "clinic/home.html", {"doctor_cards": doctor_cards})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("clinic:home")

    role = request.GET.get("role", "patient")
    if role not in ["patient", "doctor"]:
        role = "patient"
    return_to = request.GET.get("returnTo", "home")

    if request.method == "POST":
        form = LoginForm(request, data=request.POST)
        configure_login_extra_field(form, role)
        
        if form.is_valid():
            user = form.get_user()
            user_role = role_of(user)
            
            if user.is_superuser:
                allowed = True
            elif role == "doctor":
                allowed = user_role == UserProfile.ROLE_DOCTOR
            else:
                allowed = user_role == UserProfile.ROLE_PATIENT

            if not allowed:
                form.add_error(None, "This account is not allowed for the selected login role.")
                return render(request, "clinic/login.html", {"form": form, "role": role, "return_to": return_to})

            profile = user.profile
            entered_extra = request.POST.get("extra", "").strip()

            if role == "patient":
                if not entered_extra.isdigit() or len(entered_extra) != 10:
                    form.add_error("extra", "Enter a valid 10-digit mobile number.")
                    return render(request, "clinic/login.html", {"form": form, "role": role, "return_to": return_to})
                if not profile.mobile_number:
                    form.add_error(None, "This patient account has no mobile number saved. Please contact admin.")
                    return render(request, "clinic/login.html", {"form": form, "role": role, "return_to": return_to})
                if entered_extra != profile.mobile_number:
                    form.add_error("extra", "Mobile number does not match this account.")
                    return render(request, "clinic/login.html", {"form": form, "role": role, "return_to": return_to})
            else:
                if not entered_extra:
                    form.add_error("extra", "Enter medical registration ID.")
                    return render(request, "clinic/login.html", {"form": form, "role": role, "return_to": return_to})
                if not profile.medical_registration_id:
                    form.add_error(None, "This doctor account has no medical ID saved. Please contact admin.")
                    return render(request, "clinic/login.html", {"form": form, "role": role, "return_to": return_to})
                if entered_extra.lower() != profile.medical_registration_id.lower():
                    form.add_error("extra", "Medical registration ID does not match this account.")
                    return render(request, "clinic/login.html", {"form": form, "role": role, "return_to": return_to})

            login(request, user)
            if return_to in ["appointments", "patient", "doctor", "dashboard"]:
                return redirect(f"clinic:{return_to}")
            return redirect("clinic:home")
    else:
        form = LoginForm(request)
        configure_login_extra_field(form, role)

    return render(request, "clinic/login.html", {"form": form, "role": role, "return_to": return_to})


def register_view(request):
    if request.user.is_authenticated:
        return redirect("clinic:home")

    if request.method == "POST":
        form = PatientRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = UserProfile.ROLE_PATIENT
            profile.mobile_number = form.cleaned_data["mobile_number"].strip()
            profile.save()
            login(request, user)
            return redirect("clinic:appointments")
    else:
        form = PatientRegistrationForm()

    return render(request, "clinic/register.html", {"form": form})


@login_required
def logout_view(request):
    logout(request)
    return redirect("clinic:home")


@login_required
def appointments(request):
    if not request.user.is_superuser and role_of(request.user) != UserProfile.ROLE_PATIENT:
        messages.error(request, "Only patient account can book appointments.")
        return redirect("clinic:home")

    available_doctors = []
    doctors = User.objects.filter(profile__role=UserProfile.ROLE_DOCTOR).select_related('profile')
    
    for doctor in doctors:
        availability = get_doctor_availability(doctor.username)
        on_lunch = is_doctor_on_lunch_now(doctor.username)
        
        doctor_info = {
            'id': doctor.id,
            'username': doctor.username,
            'name': doctor.get_full_name() or doctor.username,
            'specialty': doctor.profile.specialty or 'General Medicine',
            'is_available': not on_lunch,
            'status': 'Available' if not on_lunch else 'On Lunch Break',
            'tomorrow': 'Available tomorrow' if availability.tomorrow_available else 'On leave tomorrow'
        }
        available_doctors.append(doctor_info)

    initial = {}
    doctor_param = request.GET.get("doctor")
    if doctor_param:
        try:
            initial["doctor"] = User.objects.get(username=doctor_param, profile__role=UserProfile.ROLE_DOCTOR)
        except User.DoesNotExist:
            pass

    suggested_slots = []
    suggestion_date = None

    if request.method == "POST":
        form = AppointmentForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.patient = request.user
            obj.department = obj.doctor.profile.specialty or "General Medicine"

            ok, reason = check_doctor_availability(obj.doctor, obj.date, obj.time, obj.duration)
            if not ok:
                form.add_error(None, reason)
                suggested_slots = available_slots_for_day(obj.doctor, obj.date, obj.duration, patient=request.user)
                suggestion_date = obj.date
            elif appointment_conflict(obj.doctor, obj.date, obj.time, obj.duration):
                form.add_error(None, "Conflict detected for selected doctor and time window.")
                suggested_slots = available_slots_for_day(obj.doctor, obj.date, obj.duration, patient=request.user)
                suggestion_date = obj.date
            elif patient_conflict(request.user, obj.date, obj.time, obj.duration):
                form.add_error(None, "You already have another appointment in this time window.")
                suggested_slots = available_slots_for_day(obj.doctor, obj.date, obj.duration, patient=request.user)
                suggestion_date = obj.date
            else:
                obj.save()
                messages.success(request, "Appointment booked successfully.")
                return redirect("clinic:appointments")
    else:
        form = AppointmentForm(initial=initial)

    items = Appointment.objects.filter(patient=request.user).select_related("doctor")
    return render(
        request,
        "clinic/appointments.html",
        {
            "form": form,
            "items": items,
            "reschedule_form": RescheduleForm(),
            "suggested_slots": suggested_slots,
            "suggestion_date": suggestion_date,
            "available_doctors": available_doctors,
        },
    )


@login_required
def appointment_action(request, pk):
    appt = get_object_or_404(Appointment, id=pk, patient=request.user)

    action = request.POST.get("action")
    if action == "cancel":
        appt.status = Appointment.STATUS_CANCELLED
        appt.save(update_fields=["status"])
        messages.success(request, "Appointment cancelled.")
        return redirect("clinic:appointments")

    form = RescheduleForm(request.POST)
    if form.is_valid():
        date = form.cleaned_data["date"]
        time_obj = form.cleaned_data["time"]
        duration = int(form.cleaned_data["duration"])

        ok, reason = check_doctor_availability(appt.doctor, date, time_obj, duration)
        if not ok:
            booking_form = AppointmentForm()
            messages.error(request, reason)
            suggested_slots = available_slots_for_day(
                appt.doctor,
                date,
                duration,
                ignore_id=appt.id,
                patient=request.user,
            )
            items = Appointment.objects.filter(patient=request.user).select_related("doctor")
            return render(
                request,
                "clinic/appointments.html",
                {
                    "form": booking_form,
                    "items": items,
                    "reschedule_form": RescheduleForm(),
                    "suggested_slots": suggested_slots,
                    "suggestion_date": date,
                },
            )
        elif appointment_conflict(appt.doctor, date, time_obj, duration, ignore_id=appt.id):
            booking_form = AppointmentForm()
            messages.error(request, "Conflict detected for selected reschedule slot.")
            suggested_slots = available_slots_for_day(
                appt.doctor,
                date,
                duration,
                ignore_id=appt.id,
                patient=request.user,
            )
            items = Appointment.objects.filter(patient=request.user).select_related("doctor")
            return render(
                request,
                "clinic/appointments.html",
                {
                    "form": booking_form,
                    "items": items,
                    "reschedule_form": RescheduleForm(),
                    "suggested_slots": suggested_slots,
                    "suggestion_date": date,
                },
            )
        elif patient_conflict(request.user, date, time_obj, duration, ignore_id=appt.id):
            booking_form = AppointmentForm()
            messages.error(request, "You already have another appointment in this time window.")
            suggested_slots = available_slots_for_day(
                appt.doctor,
                date,
                duration,
                ignore_id=appt.id,
                patient=request.user,
            )
            items = Appointment.objects.filter(patient=request.user).select_related("doctor")
            return render(
                request,
                "clinic/appointments.html",
                {
                    "form": booking_form,
                    "items": items,
                    "reschedule_form": RescheduleForm(),
                    "suggested_slots": suggested_slots,
                    "suggestion_date": date,
                },
            )
        else:
            appt.date = date
            appt.time = time_obj
            appt.duration = duration
            appt.status = Appointment.STATUS_RESCHEDULED
            appt.save()
            messages.success(request, "Appointment rescheduled.")
    else:
        first_error = None
        if form.errors:
            for field_errors in form.errors.values():
                if field_errors:
                    first_error = field_errors[0]
                    break
        booking_form = AppointmentForm()
        messages.error(request, first_error or "Please select proper future date and time for reschedule.")
        items = Appointment.objects.filter(patient=request.user).select_related("doctor")
        return render(
            request,
            "clinic/appointments.html",
            {
                "form": booking_form,
                "items": items,
                "reschedule_form": RescheduleForm(),
                "suggested_slots": [],
                "suggestion_date": None,
            },
        )

    return redirect("clinic:appointments")


@login_required
def patient_page(request):
    if not request.user.is_superuser and role_of(request.user) != UserProfile.ROLE_PATIENT:
        messages.error(request, "Patient login required.")
        return redirect("clinic:home")

    items = Appointment.objects.filter(patient=request.user).select_related("doctor")
    alerts = PatientAlert.objects.filter(patient=request.user).select_related("appointment")
    prescriptions = (
        Prescription.objects.filter(patient=request.user)
        .select_related("doctor", "appointment")
        .order_by("-created_at")
    )
    return render(request, "clinic/patient.html", {"items": items, "alerts": alerts, "prescriptions": prescriptions})


@login_required
def doctor_page(request):
    if not request.user.is_superuser and role_of(request.user) != UserProfile.ROLE_DOCTOR:
        messages.error(request, "Doctor login required.")
        return redirect("clinic:home")

    availability, _ = DoctorAvailability.objects.get_or_create(doctor=request.user)

    availability_form = DoctorAvailabilityForm(
        initial={
            "lunch_start": availability.lunch_start,
            "lunch_end": availability.lunch_end,
            "tomorrow_available": "yes" if availability.tomorrow_available else "no",
        }
    )
    unavailability_form = DoctorUnavailabilityForm(initial={"date": timezone.localdate()})
    prescription_form = PrescriptionForm(doctor=request.user)

    if request.method == "POST":
        form_type = request.POST.get("form_type")

        if form_type == "availability":
            availability_form = DoctorAvailabilityForm(request.POST)
            if availability_form.is_valid():
                availability.lunch_start = availability_form.cleaned_data["lunch_start"]
                availability.lunch_end = availability_form.cleaned_data["lunch_end"]
                availability.tomorrow_available = availability_form.cleaned_data["tomorrow_available"] == "yes"
                availability.save()
                messages.success(request, "Availability updated.")
                return redirect("clinic:doctor")

        elif form_type == "unavailability":
            unavailability_form = DoctorUnavailabilityForm(request.POST)
            if unavailability_form.is_valid():
                event = unavailability_form.save(commit=False)
                event.doctor = request.user
                event.save()

                affected = []
                start = event.start_minutes()
                end = event.end_minutes()

                for appt in Appointment.objects.filter(doctor=request.user, date=event.date).exclude(status=Appointment.STATUS_CANCELLED):
                    if overlaps(start, end, appt.start_minutes(), appt.end_minutes()):
                        aware_dt = timezone.make_aware(datetime.combine(appt.date, appt.time), timezone.get_current_timezone())
                        mins = int((aware_dt - timezone.now()).total_seconds() / 60)
                        if mins < 120:
                            priority = PatientAlert.PRIORITY_URGENT
                        elif mins < 1440:
                            priority = PatientAlert.PRIORITY_HIGH
                        else:
                            priority = PatientAlert.PRIORITY_NORMAL

                        doctor_name = request.user.get_full_name() or request.user.username
                        PatientAlert.objects.create(
                            patient=appt.patient,
                            appointment=appt,
                            priority=priority,
                            message=(
                                f"Dr. {doctor_name} is unavailable for your {appt.date} {appt.time.strftime('%I:%M %p')} "
                                f"appointment. Reason: {event.reason}. Please reschedule."
                            ),
                        )
                        appt.status = Appointment.STATUS_DOCTOR_UNAVAILABLE
                        appt.save(update_fields=["status"])
                        affected.append(appt.id)

                messages.success(request, f"Unavailability saved. {len(affected)} patient(s) notified.")
                return redirect("clinic:doctor")

        elif form_type == "prescription":
            prescription_form = PrescriptionForm(request.POST, request.FILES, doctor=request.user)
            if prescription_form.is_valid():
                item = prescription_form.save(commit=False)
                appointment = prescription_form.cleaned_data["appointment"]
                item.doctor = request.user
                item.patient = appointment.patient
                item.appointment = appointment
                item.patient_name = appointment.patient.get_full_name() or appointment.patient.username
                item.save()
                messages.success(request, "Prescription uploaded.")
                return redirect("clinic:doctor")

    today = timezone.localdate()
    today_appointments = (
        Appointment.objects.filter(doctor=request.user, date=today)
        .select_related("patient")
        .order_by("time")
    )
    other_day_appointments = (
        Appointment.objects.filter(doctor=request.user)
        .exclude(date=today)
        .select_related("patient")
        .order_by("date", "time")
    )
    uploads = Prescription.objects.filter(doctor=request.user)
    return render(
        request,
        "clinic/doctor.html",
        {
            "today": today,
            "availability": availability,
            "availability_form": availability_form,
            "unavailability_form": unavailability_form,
            "prescription_form": prescription_form,
            "today_appointments": today_appointments,
            "other_day_appointments": other_day_appointments,
            "uploads": uploads,
        },
    )


@login_required
def doctor_appointment_status(request, pk):
    if not request.user.is_superuser and role_of(request.user) != UserProfile.ROLE_DOCTOR:
        messages.error(request, "Doctor login required.")
        return redirect("clinic:home")

    appt = get_object_or_404(Appointment, id=pk, doctor=request.user)
    action = request.POST.get("action")

    if action == "check_in":
        if appt.status in [Appointment.STATUS_BOOKED, Appointment.STATUS_RESCHEDULED]:
            appt.status = Appointment.STATUS_CHECKED_IN
            appt.save(update_fields=["status"])
            messages.success(request, "Patient marked as checked in.")
        else:
            messages.error(request, "Check-in is allowed only for booked/rescheduled appointments.")
    elif action == "complete":
        if appt.status == Appointment.STATUS_CHECKED_IN:
            appt.status = Appointment.STATUS_COMPLETED
            appt.save(update_fields=["status"])
            messages.success(request, "Appointment marked as completed.")
        else:
            messages.error(request, "Completion is allowed only after check-in.")
    else:
        messages.error(request, "Invalid action.")

    return redirect("clinic:doctor")


@login_required
def account_view(request):
    profile_form = ProfileUpdateForm(instance=request.user)
    password_form = AccountPasswordChangeForm(request.user)

    if request.method == "POST":
        form_type = request.POST.get("form_type")
        if form_type == "profile":
            profile_form = ProfileUpdateForm(request.POST, instance=request.user)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, "Profile updated successfully.")
                return redirect("clinic:account")
        elif form_type == "password":
            password_form = AccountPasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Password updated successfully.")
                return redirect("clinic:account")

    return render(
        request,
        "clinic/account.html",
        {
            "profile_form": profile_form,
            "password_form": password_form,
        },
    )


def dashboard(request):
    today = timezone.localdate()
    items = Appointment.objects.filter(date=today).select_related("patient", "doctor")
    total = items.count()
    booked = items.filter(status=Appointment.STATUS_BOOKED).count()
    active_doctors = items.values("doctor").distinct().count()
    return render(
        request,
        "clinic/dashboard.html",
        {
            "items": items,
            "today": today,
            "total": total,
            "booked": booked,
            "active_doctors": active_doctors,
        },
    )
