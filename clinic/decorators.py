from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import render


def role_required(*roles):
    """Restricts a view to staff users whose StaffProfile.role is in `roles`.

    Admin is always allowed through, since the spec gives Admin full access
    to every module. Anyone without a StaffProfile, or with a non-matching
    role, gets a clean 403 page instead of Django's default error page.
    """

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapped(request, *args, **kwargs):
            profile = getattr(request.user, 'staffprofile', None)
            if profile is None or not profile.is_active:
                return render(request, 'clinic/403.html', status=403)
            if profile.is_admin or profile.role in roles:
                return view_func(request, *args, **kwargs)
            return render(request, 'clinic/403.html', status=403)

        return wrapped

    return decorator
