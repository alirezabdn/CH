import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

class Order(models.Model):
    class State(models.TextChoices):
        PENDING='pending','در انتظار نتیجه'
        PAID='paid','پرداخت آزمایشی تأییدشده'
        REVIEW='review','نیازمند بررسی'
        FAILED='failed','پرداخت ناموفق'
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='sandbox_orders')
    idempotency_key=models.UUIDField()
    amount_rial=models.PositiveBigIntegerField()
    title=models.CharField(max_length=150,default='پرداخت آزمایشی راس‌چک')
    state=models.CharField(max_length=15,choices=State.choices,default=State.PENDING)
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['user','idempotency_key'],name='pay_order_user_idempotency_unique'), models.CheckConstraint(condition=Q(amount_rial__gt=0),name='pay_order_amount_positive')]
        ordering=['-created_at']
    def __str__(self):return f'سفارش آزمایشی {self.pk}'

class Attempt(models.Model):
    class State(models.TextChoices):
        CREATED='created','ایجاد شده'
        REQUESTING='requesting','درخواست در حال ارسال'
        PENDING='pending','در انتظار پرداخت'
        UNKNOWN='unknown','نتیجه نامشخص'
        VERIFIED='verified','تأیید آزمایشی'
        EXTRA='extra','پرداخت اضافه برای بررسی'
        FAILED='failed','ناموفق تأییدشده'
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    order=models.ForeignKey(Order,on_delete=models.PROTECT,related_name='attempts')
    state=models.CharField(max_length=15,choices=State.choices,default=State.CREATED,db_index=True)
    # All values in this app are SANDBOX. Never accept live credentials or endpoints.
    authority=models.CharField(max_length=128,null=True,blank=True,unique=True)
    ref_id=models.CharField(max_length=100,null=True,blank=True,unique=True)
    failure_code=models.CharField(max_length=40,blank=True)
    lease= models.UUIDField(null=True,blank=True,editable=False)
    leased_until=models.DateTimeField(null=True,blank=True,editable=False)
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    verified_at=models.DateTimeField(null=True,blank=True)
    last_checked_at=models.DateTimeField(null=True,blank=True,editable=False)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['order'],condition=Q(state__in=['created','requesting','pending','unknown']),name='pay_one_unresolved_attempt')]
        ordering=['-created_at']
    def __str__(self):return f'تلاش آزمایشی {self.pk}'

class MobileToken(models.Model):
    user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='payment_mobile_tokens')
    token_hash=models.CharField(max_length=64,unique=True,editable=False)
    created_at=models.DateTimeField(auto_now_add=True)
    expires_at=models.DateTimeField(db_index=True)
    revoked_at=models.DateTimeField(null=True,blank=True)
