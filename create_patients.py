import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_clinic.settings')
django.setup()

from django.contrib.auth.models import User
from clinic.models import UserProfile

patients_data = [
    {
        'username': 'john_doe',
        'first_name': 'John',
        'last_name': 'Doe',
        'password': 'patient123',
        'mobile_number': '9876543210'
    },
    {
        'username': 'jane_smith',
        'first_name': 'Jane',
        'last_name': 'Smith',
        'password': 'patient123',
        'mobile_number': '9876543211'
    },
    {
        'username': 'sam_wilson',
        'first_name': 'Sam',
        'last_name': 'Wilson',
        'password': 'patient123',
        'mobile_number': '9876543212'
    }
]

print("Creating patients...")
for patient_data in patients_data:
    user, created = User.objects.get_or_create(
        username=patient_data['username'],
        defaults={
            'first_name': patient_data['first_name'],
            'last_name': patient_data['last_name']
        }
    )
    
    if created:
        user.set_password(patient_data['password'])
        user.save()
        print(f"Created patient: {user.username}")
    else:
        print(f"Patient already exists: {user.username}")
    
    profile, created = UserProfile.objects.get_or_create(user=user)
    profile.role = UserProfile.ROLE_PATIENT
    profile.mobile_number = patient_data['mobile_number']
    profile.save()

print("Patients created successfully!")
print("\nPatient login credentials:")
for patient in patients_data:
    print(f"{patient['username']}: {patient['password']}")
