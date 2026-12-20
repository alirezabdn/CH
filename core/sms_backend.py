"""Provider interface; production is disabled until a real provider is integrated.

Real implementations must explicitly return True after a successful delivery request,
use short timeouts, never log codes, and raise or return False on failure.
"""
from django.conf import settings
from django.utils.module_loading import import_string

class DisabledSMSBackend:
    available = False
    demo = False
    def send_login_code(self, phone, code): return False

class DemoSMSBackend:
    demo = True
    @property
    def available(self): return bool(settings.DEBUG and settings.DEMO_OTP)
    def send_login_code(self, phone, code): return self.available

def sms_backend():
    if settings.DEBUG and settings.DEMO_OTP:
        return DemoSMSBackend()
    path=getattr(settings,'RAS_CHECK_SMS_BACKEND','')
    if not path: return DisabledSMSBackend()
    try:
        backend=import_string(path)()
        # Even if configured directly, the demo backend is never allowed in production.
        if getattr(backend,'demo',False) and not (settings.DEBUG and settings.DEMO_OTP):
            return DisabledSMSBackend()
        return backend
    except (ImportError, AttributeError, TypeError):
        return DisabledSMSBackend()
