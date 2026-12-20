"""Rate limited, single-use phone challenges. Requires transactional production DB."""
from datetime import timedelta
import hashlib, hmac, re, secrets
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from .forms import normalize
from .models import LoginOTP, AuthThrottle
from .sms_backend import sms_backend

TTL=timedelta(minutes=3)
COOLDOWN=timedelta(seconds=60)
WINDOW=timedelta(hours=1)
MAX_ATTEMPTS=5
SEND_PHONE_LIMIT=5
SEND_IP_LIMIT=20
VERIFY_PHONE_LIMIT=20
VERIFY_IP_LIMIT=60

def normalize_phone(raw):
    value=normalize(raw).replace(' ','').replace('-','')
    return value if re.fullmatch(r'09[0-9]{9}',value) else None

def digest(scope,value):
    return hmac.new(settings.SECRET_KEY.encode(),(scope+'\0'+value).encode(),hashlib.sha256).hexdigest()

def code_digest(phone,salt,code):
    return digest('login-otp',phone+'\0'+salt+'\0'+code)

def consume_limit(operation,phone,ip,now):
    """Atomic shared DB buckets, not dependent on session or untrusted forwarded headers."""
    specs=[(operation+'_phone',phone,SEND_PHONE_LIMIT if operation=='send' else VERIFY_PHONE_LIMIT),
           (operation+'_ip',ip or 'unknown',SEND_IP_LIMIT if operation=='send' else VERIFY_IP_LIMIT)]
    with transaction.atomic():
        rows=[]
        # Same scope order for all callers to avoid reverse-order lock contention.
        for scope,value,limit in sorted(specs):
            key=digest('limit:'+scope,value)
            AuthThrottle.objects.get_or_create(scope=scope,identifier_hash=key,defaults={'window_started_at':now,'count':0})
            row=AuthThrottle.objects.select_for_update().get(scope=scope,identifier_hash=key)
            if now-row.window_started_at>=WINDOW:
                row.window_started_at=now;row.count=0
                row.save(update_fields=['window_started_at','count'])
            # Check IP first; after exhaustion do not create arbitrary phone buckets.
            if row.count>=limit:return False
            rows.append((row,limit))
        for row,limit in rows:
            row.count+=1
            row.save(update_fields=['window_started_at','count'])
        return True

def send_code(phone,ip):
    backend=sms_backend()
    if not getattr(backend,'available',False):return 'unavailable',None
    now=timezone.now()
    if not consume_limit('send',phone,ip,now):return 'rate',None
    with transaction.atomic():
        LoginOTP.objects.get_or_create(phone=phone)
        challenge=LoginOTP.objects.select_for_update().get(phone=phone)
        if challenge.issued_at and now-challenge.issued_at<COOLDOWN:return 'cooldown',None
        code=f'{secrets.randbelow(1000000):06d}'
        while challenge.code_hash and hmac.compare_digest(challenge.code_hash,code_digest(phone,challenge.salt,code)):
            code=f'{secrets.randbelow(1000000):06d}'
        salt=secrets.token_hex(16)
        try:
            delivered=backend.send_login_code(phone,code) is True
        except Exception:
            # Do not log exception text, provider arguments, phone or code.
            delivered=False
        if not delivered:return 'unavailable',None
        challenge.salt=salt;challenge.code_hash=code_digest(phone,salt,code)
        challenge.issued_at=now;challenge.expires_at=now+TTL;challenge.consumed_at=None
        challenge.attempts=0;challenge.demo=bool(getattr(backend,'demo',False))
        challenge.save()
    return 'ok', code if challenge.demo else None

def verify_code(phone,code,ip):
    now=timezone.now()
    if not consume_limit('verify',phone,ip,now):return 'rate',None
    code=normalize(code)
    with transaction.atomic():
        challenge=LoginOTP.objects.select_for_update().filter(phone=phone).first()
        valid_challenge=(challenge and challenge.code_hash and challenge.expires_at and now<challenge.expires_at and not challenge.consumed_at and challenge.attempts<MAX_ATTEMPTS)
        if not valid_challenge:return 'invalid',None
        if challenge.demo and not (settings.DEBUG and settings.DEMO_OTP): return 'invalid',None
        if not re.fullmatch(r'[0-9]{6}',code) or not hmac.compare_digest(challenge.code_hash,code_digest(phone,challenge.salt,code)):
            challenge.attempts+=1;challenge.save(update_fields=['attempts'])
            return 'invalid',None
        challenge.consumed_at=now;challenge.save(update_fields=['consumed_at'])
        User=get_user_model()
        user,created=User.objects.get_or_create(username=phone)
        if created:
            user.set_unusable_password();user.save(update_fields=['password'])
        if not user.is_active:return 'invalid',None
        return 'ok',user
