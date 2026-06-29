import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_clinic.settings')
django.setup()

from clinic.models import UserProfile

doctor_reg_ids = {
    'dr_aisha': 'MED-2024-0001',
    'dr_neel': 'MED-2024-0002',
    'dr_kavya': 'MED-2024-0003',
    'dr_rohit': 'MED-2024-0004',
}

print("Adding medical registration IDs to doctors...")

for username, reg_id in doctor_reg_ids.items():
    try:
        profile = UserProfile.objects.get(user__username=username, role=UserProfile.ROLE_DOCTOR)
        profile.medical_registration_id = reg_id
        profile.save()
        doctor_name = profile.user.get_full_name()
        print(f"Updated {doctor_name} ({username}): {reg_id}")
    except UserProfile.DoesNotExist:
        print(f"Doctor profile not found for: {username}")

print("\nDone! Registration IDs have been assigned.")
print("\nDoctor Login Credentials:")
print("-" * 40)
for username, reg_id in doctor_reg_ids.items():
    print(f"Username: {username}")
    print(f"Password: doctor123")
    print(f"Medical Reg ID: {reg_id}")
    print("-" * 40)
