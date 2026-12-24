"""Sandbox-only domain service. Network calls run outside database transactions."""
import uuid
from datetime import timedelta
from django.db import IntegrityError,transaction
from django.utils import timezone
from . import gateway
from .models import Order,Attempt

AMOUNT_RIAL=20_000_000  # Sandbox-only mock order: 2,000,000 Toman; no subscription.
LEASE=timedelta(minutes=2)

def create_order(user,key):
    gateway.config()
    order,_=Order.objects.get_or_create(user=user,idempotency_key=key,defaults={'amount_rial':AMOUNT_RIAL})
    with transaction.atomic():
        locked=Order.objects.select_for_update().get(pk=order.pk)
        if locked.state!=Order.State.PENDING:return locked
        active=locked.attempts.filter(state__in=[Attempt.State.CREATED,Attempt.State.REQUESTING,Attempt.State.PENDING,Attempt.State.UNKNOWN]).first()
        if active:return locked
        # First version intentionally does not create a second attempt automatically.
        if locked.attempts.exists():return locked
        token=uuid.uuid4();attempt=Attempt.objects.create(order=locked,state=Attempt.State.REQUESTING,lease=token,leased_until=timezone.now()+LEASE)
    try:authority=gateway.create(locked.amount_rial,locked.pk)
    except (gateway.GatewayUnknown,gateway.ConfigurationError):
        Attempt.objects.filter(pk=attempt.pk,lease=token,state=Attempt.State.REQUESTING).update(state=Attempt.State.UNKNOWN,failure_code='request_unknown',lease=None,leased_until=None,updated_at=timezone.now())
        return Order.objects.get(pk=order.pk)
    try:
        with transaction.atomic():
            row=Attempt.objects.select_for_update().get(pk=attempt.pk)
            if row.lease==token and row.state==Attempt.State.REQUESTING:
                row.authority=authority;row.state=Attempt.State.PENDING;row.lease=None;row.leased_until=None;row.save()
    except IntegrityError:
        Attempt.objects.filter(pk=attempt.pk,lease=token).update(state=Attempt.State.UNKNOWN,failure_code='authority_conflict',lease=None,leased_until=None,updated_at=timezone.now())
    return Order.objects.get(pk=order.pk)

def _claim(attempt_id):
    now=timezone.now()
    with transaction.atomic():
        row=Attempt.objects.select_for_update().get(pk=attempt_id)
        if row.state in (Attempt.State.VERIFIED,Attempt.State.EXTRA,Attempt.State.FAILED):return None
        if not row.authority:return None
        if row.leased_until and row.leased_until>now:return None
        if row.last_checked_at and row.last_checked_at>now-timedelta(seconds=10):return None
        token=uuid.uuid4();row.lease=token;row.leased_until=now+LEASE;row.last_checked_at=now;row.save(update_fields=['lease','leased_until','last_checked_at','updated_at'])
        return token,row.authority,row.order.amount_rial

def _release_unknown(pk,token,code):
    Attempt.objects.filter(pk=pk,lease=token).update(state=Attempt.State.UNKNOWN,lease=None,leased_until=None,failure_code=code,updated_at=timezone.now())

def check_attempt(pk, *, inquiry_first=True):
    claim=_claim(pk)
    if not claim:return
    token,authority,amount=claim
    try:
        status=gateway.inquire(authority) if inquiry_first else 'PAID'
        if status=='IN_BANK':
            Attempt.objects.filter(pk=pk,lease=token).update(state=Attempt.State.PENDING,lease=None,leased_until=None,updated_at=timezone.now());return
        if status in ('FAILED','REVERSED'):
            with transaction.atomic():
                row=Attempt.objects.select_for_update().get(pk=pk)
                if row.lease!=token:return
                order=Order.objects.select_for_update().get(pk=row.order_id)
                row.state=Attempt.State.FAILED;row.lease=None;row.leased_until=None;row.failure_code=status;row.save()
                if order.state==Order.State.PENDING:
                    order.state=Order.State.FAILED;order.save(update_fields=['state','updated_at'])
            return
        ref=gateway.verify(authority,amount)
    except (gateway.GatewayUnknown,gateway.ConfigurationError):
        _release_unknown(pk,token,'verify_unknown');return
    try:
        with transaction.atomic():
            row=Attempt.objects.select_for_update().get(pk=pk)
            if row.lease!=token:return
            order=Order.objects.select_for_update().get(pk=row.order_id)
            if order.state==Order.State.PENDING:
                row.state=Attempt.State.VERIFIED;order.state=Order.State.PAID
            else:
                row.state=Attempt.State.EXTRA;order.state=Order.State.REVIEW
            row.ref_id=ref;row.verified_at=timezone.now();row.lease=None;row.leased_until=None;row.failure_code='';row.save();order.save(update_fields=['state','updated_at'])
    except IntegrityError:
        _release_unknown(pk,token,'reference_conflict')

def recover_stale_requests():
    # If authority was never persisted, never create a replacement automatically.
    return Attempt.objects.filter(state=Attempt.State.REQUESTING,leased_until__lt=timezone.now(),authority__isnull=True).update(state=Attempt.State.UNKNOWN,failure_code='request_unknown',lease=None,leased_until=None,updated_at=timezone.now())
