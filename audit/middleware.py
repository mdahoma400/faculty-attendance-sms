"""Thread-local request context so background-safe code can resolve the actor."""
import threading

_thread_locals = threading.local()


def get_current_user():
    """Return the user bound to the active request, or ``None``."""
    return getattr(_thread_locals, "user", None)


def get_current_ip():
    """Return the client IP bound to the active request, or ``None``."""
    return getattr(_thread_locals, "ip", None)


def _client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class AuditContextMiddleware:
    """Bind the acting user and client IP to thread-local storage.

    This allows the audit utilities and signal handlers - which do not
    receive the ``request`` object directly - to attribute changes correctly.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        _thread_locals.user = user if (user and user.is_authenticated) else None
        _thread_locals.ip = _client_ip(request)
        try:
            response = self.get_response(request)
        finally:
            _thread_locals.user = None
            _thread_locals.ip = None
        return response
