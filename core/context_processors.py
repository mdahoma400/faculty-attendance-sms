"""Template context processors."""
from django.conf import settings


def institution(request):
    """Expose institution branding to every template."""
    return {
        "INSTITUTION_NAME": settings.INSTITUTION_NAME,
        "INSTITUTION_SHORT": settings.INSTITUTION_SHORT,
    }
