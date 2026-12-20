from django.conf import settings
from django.db import models

class Party(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='parties')
    name = models.CharField(max_length=150, verbose_name='نام شخص یا شرکت')
    mobile = models.CharField(max_length=11, blank=True, verbose_name='شماره همراه')
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['name','pk']
        verbose_name = 'شخص یا شرکت'
        verbose_name_plural = 'اشخاص و شرکت‌ها'
    def __str__(self): return self.name

class Cheque(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='cheques')
    party = models.ForeignKey(Party, null=True, blank=True, on_delete=models.SET_NULL, related_name='cheques', verbose_name='شخص مرتبط')
    kind = models.CharField(max_length=10, choices=[('received','دریافتی'),('paid','پرداختی')])
    counterparty = models.CharField(max_length=150, verbose_name='طرف مقابل')
    amount = models.PositiveBigIntegerField(verbose_name='مبلغ (تومان)')
    due_date = models.DateField(verbose_name='تاریخ سررسید')
    received_date = models.DateField(null=True, blank=True, verbose_name='تاریخ دریافت چک')
    bank = models.CharField(max_length=100, blank=True, verbose_name='بانک')
    sayad_id = models.CharField(max_length=16, blank=True, verbose_name='شناسه صیادی')
    serial = models.CharField(max_length=80, blank=True, verbose_name='شماره سریال چک')
    issuer = models.CharField(max_length=150, blank=True, verbose_name='از چه کسی دریافت شده')
    beneficiary = models.CharField(max_length=150, blank=True, verbose_name='به چه کسی واگذار شده')
    notes = models.TextField(blank=True, verbose_name='شرح چک')
    receiving_source = models.CharField(max_length=8, blank=True, choices=[('self','چک برای خودم می‌باشد'),('other','شخص / شرکت دیگر')])
    receiving_phones = models.JSONField(default=list, blank=True)
    spending_destination = models.CharField(max_length=12, blank=True, choices=[('self','به خودم خرج می‌کنم'),('other','شخص / شرکت دیگر'),('undecided','هنوز تصمیم نگرفتم')])
    spending_owner_phone = models.CharField(max_length=11, blank=True, verbose_name='شماره خود کاربر برای چک با مقصد نامشخص')
    spending_reminder_read_on = models.DateField(null=True, blank=True)
    spending_reminder_answered_on = models.DateField(null=True, blank=True)
    color_checked = models.BooleanField(default=False)
    credit_checked = models.BooleanField(default=False)
    registered_checked = models.BooleanField(default=False)
    unpaid_reported = models.BooleanField(default=False, verbose_name='پاس نشدن اعلام‌شده توسط کاربر')
    due_registration_answer = models.CharField(max_length=3, blank=True, choices=[('yes','ثبت شده (اعلام کاربر)'),('no','ثبت نشده (اعلام کاربر)')])
    registration_reason = models.TextField(blank=True)
    registration_reason_recorded = models.BooleanField(default=False)
    followup_choice = models.CharField(max_length=10, blank=True, choices=[('self','پیگیری توسط کاربر'),('service','پیگیری توسط سامانه')])
    status = models.CharField(max_length=20, default='pending', choices=[('pending','در انتظار سررسید'),('paid','پاس‌شده'),('bounced','برگشتی'),('transferred','واگذارشده'),('void','باطل‌شده')])
    registration_followup_choice = models.CharField(max_length=10, blank=True, choices=[('self','پیگیری توسط کاربر'),('service','پیگیری توسط سامانه')])
    registration_answered_on = models.DateField(null=True, blank=True)
    registration_reminder_read_on = models.DateField(null=True, blank=True)
    due_reminder_answered_on = models.DateField(null=True, blank=True)
    due_followup_channels = models.CharField(max_length=8, blank=True, default='')
    registration_followup_channels = models.CharField(max_length=8, blank=True, default='')
    sms_hidden_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']

class ChequeDeletion(models.Model):
    cheque = models.ForeignKey(Cheque, on_delete=models.PROTECT, related_name='deletion_events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    deleted_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-deleted_at']

class ChequeStatusChange(models.Model):
    cheque = models.ForeignKey(Cheque, on_delete=models.CASCADE, related_name='status_history')
    old_status = models.CharField(max_length=20)
    new_status = models.CharField(max_length=20)
    changed_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-changed_at']

class RasCalculation(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='ras_calculations')
    rows = models.JSONField()
    result_days = models.DecimalField(max_digits=12, decimal_places=2)
    total_amount = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']

class HolidayCoverage(models.Model):
    year = models.PositiveSmallIntegerField(unique=True, verbose_name='سال شمسی')
    source_name = models.CharField(max_length=200, verbose_name='منبع')
    source_url = models.URLField(blank=True, verbose_name='پیوند منبع')
    note = models.CharField(max_length=255, blank=True, verbose_name='توضیح منبع')
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        verbose_name = 'پوشش سال تقویم'
        verbose_name_plural = 'پوشش سال‌های تقویم'
        ordering = ['-year']
    def __str__(self): return f'{self.year} — {self.source_name}'

class IranianHoliday(models.Model):
    date = models.DateField(unique=True, verbose_name='تاریخ میلادی')
    title = models.CharField(max_length=255, verbose_name='نام مناسبت')
    category = models.CharField(max_length=15, choices=[('national','ملی'),('religious','مذهبی'),('mixed','ملی و مذهبی'),('observance','مناسبت')], verbose_name='نوع')
    is_public_holiday = models.BooleanField(default=True, verbose_name='تعطیل مناسبتی رسمی')
    source_url = models.URLField(blank=True, verbose_name='پیوند منبع')
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        verbose_name='مناسبت / تعطیلی ایران'
        verbose_name_plural='مناسبت‌ها و تعطیلی‌های ایران'
        ordering=['date']
    def __str__(self): return f'{self.date}: {self.title}'

class ReminderRead(models.Model):
    """A read receipt for one cheque, its due date, and one reminder stage."""
    cheque = models.ForeignKey(Cheque, on_delete=models.CASCADE, related_name='reminder_reads')
    due_date = models.DateField()
    stage = models.PositiveSmallIntegerField()
    read_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['cheque','due_date','stage'], name='unique_cheque_reminder_read')]

class LoginOTP(models.Model):
    phone = models.CharField(max_length=11, unique=True)
    salt = models.CharField(max_length=32, blank=True)
    code_hash = models.CharField(max_length=64, blank=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    consumed_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    demo = models.BooleanField(default=False)

class AuthThrottle(models.Model):
    scope = models.CharField(max_length=24)
    identifier_hash = models.CharField(max_length=64)
    window_started_at = models.DateTimeField()
    count = models.PositiveIntegerField(default=0)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['scope','identifier_hash'],name='unique_auth_throttle_scope_key')]

class FollowupDraft(models.Model):
    """Local-only draft; never a queue or evidence of communication/payment."""
    cheque = models.ForeignKey(Cheque, on_delete=models.CASCADE, related_name='followup_drafts')
    purpose = models.CharField(max_length=12, default='due', choices=[('due','سررسید'),('registration','ثبت چک')])
    due_date = models.DateField()
    channel = models.CharField(max_length=8, choices=[('sms','پیامکی'),('call','تلفنی')])
    recipient_phone = models.CharField(max_length=11)
    callback_phone = models.CharField(max_length=11)
    message = models.TextField()
    state = models.CharField(max_length=12, choices=[('draft','پیش‌نویس، ارسال نشده'),('invalidated','باطل‌شده، ارسال نشده')], default='draft')
    confirmed_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['cheque','purpose','channel'],name='unique_cheque_purpose_channel')]

class SelfFollowupReminder(models.Model):
    """Private on-site reminder only. No outbound SMS task is created."""
    cheque = models.OneToOneField(Cheque, on_delete=models.CASCADE, related_name='self_reminder')
    due_date = models.DateField()
    scheduled_for = models.DateTimeField()
    read_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
