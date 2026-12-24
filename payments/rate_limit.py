"""Atomic bounded, shared user+direct-peer creation limits; never trust forwarded headers."""
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from core.auth_service import digest
from core.models import AuthThrottle

def allow_create(user,request):
    now=timezone.now();pairs=[('pay_start_ip',request.META.get('REMOTE_ADDR','')[:64] or 'unknown',1000),('pay_start_user',str(user.pk),20)]
    with transaction.atomic():
        rows=[]
        for scope,value,limit in sorted(pairs):
            key=digest('limit:'+scope,value)
            AuthThrottle.objects.get_or_create(scope=scope,identifier_hash=key,defaults={'window_started_at':now,'count':0})
            row=AuthThrottle.objects.select_for_update().get(scope=scope,identifier_hash=key)
            if now-row.window_started_at>=timedelta(minutes=1):row.window_started_at=now;row.count=0;row.save(update_fields=['window_started_at','count'])
            if row.count>=limit:return False
            rows.append(row)
        for row in rows:row.count+=1;row.save(update_fields=['count'])
    return True
