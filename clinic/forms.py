from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.core.validators import RegexValidator
from django.utils import timezone

from .models import Appointment, DoctorUnavailabilityEvent, Prescription


def validate_clinic_slot(value):
    mins = value.hour * 60 + value.minute
    if mins < (9 * 60) or mins > (17 * 60 + 50):
        raise forms.ValidationError("Please select a time between 09:00 and 17:50.")
    if value.minute % 10 != 0:
        raise forms.ValidationError("Please select time in 10-minute intervals.")


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "Invalid login details. Please check username, password, and entered credential.",
        "inactive": "This account is inactive.",
    }

    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput)
    extra = forms.CharField(
        max_length=120,
        label="Mobile Number / Medical ID",
        required=False,
        widget=forms.TextInput(attrs={"inputmode": "text", "maxlength": "120"}),
    )


class PatientRegistrationForm(UserCreationForm):
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    mobile_number = forms.CharField(
        max_length=10,
        validators=[
            RegexValidator(regex=r"^\d{10}$", message="Enter a valid 10-digit mobile number."),
            RegexValidator(regex=r"^[6-9]\d{9}$", message="Mobile number must start with 6, 7, 8, or 9.")
        ],
        widget=forms.TextInput(attrs={"inputmode": "numeric", "pattern": "[0-9]{10}", "maxlength": "10"}),
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "password1", "password2")
    
    def clean_username(self):
        username = self.cleaned_data.get('username')
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already taken. Please choose a different one.")
        return username
    
    def clean_mobile_number(self):
        mobile_number = self.cleaned_data.get('mobile_number')
        if UserProfile.objects.filter(mobile_number=mobile_number).exists():
            raise forms.ValidationError("This mobile number is already registered. Please use a different number.")
        return mobile_number


class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ["doctor", "date", "time", "duration", "reason"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TextInput(
                attrs={
                    "class": "smart-time-field",
                    "placeholder": "Select time",
                    "autocomplete": "off",
                    "inputmode": "numeric",
                }
            ),
            "duration": forms.Select(choices=[(10, "10 minutes"), (20, "20 minutes"), (30, "30 minutes"), (40, "40 minutes")]),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["doctor"].queryset = User.objects.filter(profile__role="doctor").order_by("first_name", "username")
        self.fields["date"].widget.attrs["min"] = timezone.localdate().isoformat()

    def clean(self):
        cleaned_data = super().clean()
        date_value = cleaned_data.get("date")
        time_value = cleaned_data.get("time")

        if date_value and date_value < timezone.localdate():
            self.add_error("date", "Please select today or a future date.")

        if time_value:
            try:
                validate_clinic_slot(time_value)
            except forms.ValidationError as exc:
                self.add_error("time", exc)

        if date_value and time_value and date_value == timezone.localdate() and time_value <= timezone.localtime().time():
            self.add_error("time", "Please select a future time for today.")

        return cleaned_data


class RescheduleForm(forms.Form):
    date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    time = forms.TimeField(
        widget=forms.TextInput(
            attrs={
                "class": "smart-time-field",
                "placeholder": "Select time",
                "autocomplete": "off",
                "inputmode": "numeric",
            }
        )
    )
    duration = forms.ChoiceField(choices=[("10", "10 minutes"), ("20", "20 minutes"), ("30", "30 minutes"), ("40", "40 minutes")])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["date"].widget.attrs["min"] = timezone.localdate().isoformat()

    def clean(self):
        cleaned_data = super().clean()
        date_value = cleaned_data.get("date")
        time_value = cleaned_data.get("time")

        if date_value and date_value < timezone.localdate():
            self.add_error("date", "Please select today or a future date.")

        if time_value:
            try:
                validate_clinic_slot(time_value)
            except forms.ValidationError as exc:
                self.add_error("time", exc)

        if date_value and time_value and date_value == timezone.localdate() and time_value <= timezone.localtime().time():
            self.add_error("time", "Please select a future time for today.")

        return cleaned_data

class DoctorAvailabilityForm(forms.Form):
    lunch_start = forms.TimeField(required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    lunch_end = forms.TimeField(required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    tomorrow_available = forms.ChoiceField(choices=[("yes", "Yes, available tomorrow"), ("no", "No, on holiday tomorrow")])


class DoctorUnavailabilityForm(forms.ModelForm):
    is_full_day = forms.BooleanField(required=False, label="Full day unavailability", 
                                   help_text="Check this to mark the entire day as unavailable")

    class Meta:
        model = DoctorUnavailabilityEvent
        fields = ["date", "is_full_day", "start", "duration", "reason"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "start": forms.TimeInput(attrs={"type": "time"}),
            "duration": forms.Select(choices=[(10, "10"), (20, "20"), (30, "30"), (40, "40")]),
            "reason": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["date"].widget.attrs["min"] = timezone.localdate().isoformat()

    def clean(self):
        cleaned_data = super().clean()
        is_full_day = cleaned_data.get("is_full_day")
        start = cleaned_data.get("start")
        
        if is_full_day:
            if "start" in self.errors:
                del self.errors["start"]
            cleaned_data["start"] = None
        elif not start:
            self.add_error("start", "Start time is required unless marking full day unavailable")
        
        return cleaned_data


class PrescriptionForm(forms.ModelForm):
    appointment = forms.ModelChoiceField(queryset=Appointment.objects.none())

    class Meta:
        model = Prescription
        fields = ["appointment", "file", "notes"]

    def __init__(self, *args, doctor=None, **kwargs):
        super().__init__(*args, **kwargs)
        queryset = Appointment.objects.none()
        if doctor is not None:
            queryset = (
                Appointment.objects.filter(doctor=doctor)
                .exclude(status=Appointment.STATUS_CANCELLED)
                .select_related("patient")
                .order_by("-date", "-time")
            )
        self.fields["appointment"].queryset = queryset
        self.fields["appointment"].label_from_instance = (
            lambda obj: f"{obj.patient.get_full_name() or obj.patient.username} - {obj.date} {obj.time.strftime('%I:%M %p')}"
        )


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")


class AccountPasswordChangeForm(PasswordChangeForm):
    pass
