import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_clinic.settings')
django.setup()

from django.contrib.auth.models import User
from clinic.models import UserProfile, DoctorAvailability

doctors_data = [
    {
        'username': 'dr_aisha',
        'first_name': 'Aisha',
        'last_name': 'Raman',
        'password': 'doctor123',
        'specialty': 'General Medicine'
    },
    {
        'username': 'dr_neel',
        'first_name': 'Neel',
        'last_name': 'Verma',
        'password': 'doctor123',
        'specialty': 'Pediatrics'
    },
    {
        'username': 'dr_kavya',
        'first_name': 'Kavya',
        'last_name': 'Menon',
        'password': 'doctor123',
        'specialty': 'Dermatology'
    },
    {
        'username': 'dr_rohit',
        'first_name': 'Rohit',
        'last_name': 'Sen',
        'password': 'doctor123',
        'specialty': 'Dental'
    }
]

print("Creating doctors...")
for doc_data in doctors_data:
    user, created = User.objects.get_or_create(
        username=doc_data['username'],
        defaults={
            'first_name': doc_data['first_name'],
            'last_name': doc_data['last_name'],
            'is_staff': True
        }
    )
    
    if created:
        user.set_password(doc_data['password'])
        user.save()
        print(f"Created user: {user.username}")
    else:
        print(f"User already exists: {user.username}")
    
    profile, created = UserProfile.objects.get_or_create(user=user)
    profile.role = UserProfile.ROLE_DOCTOR
    profile.specialty = doc_data['specialty']
    profile.save()
    
    availability, created = DoctorAvailability.objects.get_or_create(doctor=user)
    if created:
        print(f"Created availability for: {user.username}")

print("Doctors created successfully!")
print("\nLogin credentials:")
for doc in doctors_data:
    print(f"{doc['username']}: {doc['password']}")
