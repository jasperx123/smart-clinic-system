from .models import UserProfile


def user_role(request):
    role = None
    if request.user.is_authenticated:
        try:
            role = request.user.profile.role
        except UserProfile.DoesNotExist:
            role = None
    return {"user_role": role}
