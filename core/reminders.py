"""On-site reminders, computed in the user's site timezone; no outbound messages."""
from datetime import datetime, time, timedelta
import jdatetime
from django.db.models import BooleanField, Case, Exists, IntegerField, OuterRef, Q, Value, When, F
from django.utils import timezone
from .models import Cheque, ReminderRead, SelfFollowupReminder

STAGES = (7, 3, 0)
OPEN_STATUSES = ('pending', 'bounced')


def stage_for(days):
    return days if days in STAGES else None


def reminders_query(user, today=None):
    """Unacknowledged informational notifications, exactly seven or three days before due."""
    today = today or timezone.localdate()
    stage = Case(When(due_date=today+timedelta(days=7),then=Value(7)),
                 When(due_date=today+timedelta(days=3),then=Value(3)),
                 default=Value(0),output_field=IntegerField())
    reads=ReminderRead.objects.filter(cheque_id=OuterRef('pk'),due_date=OuterRef('due_date'),stage=OuterRef('reminder_stage'))
    return (Cheque.objects.filter(deleted_at__isnull=True,owner=user,kind='received',status__in=OPEN_STATUSES,
                                  due_date__in=[today+timedelta(days=7),today+timedelta(days=3)])
            .annotate(reminder_stage=stage).annotate(reminder_read=Exists(reads,output_field=BooleanField()))
            .filter(reminder_read=False).order_by('due_date','pk'))


def due_reminders(user, today=None):
    today=today or timezone.localdate()
    return (Cheque.objects.filter(deleted_at__isnull=True,owner=user,kind='received',status__in=OPEN_STATUSES,due_date__lte=today)
            .exclude(Q(due_reminder_answered_on=today) & ~Q(followup_choice='service',due_followup_channels='pending')).order_by('due_date','pk'))


def registration_reminders(user, today=None):
    today=today or timezone.localdate()
    midnight=timezone.make_aware(datetime.combine(today,time.min),timezone.get_current_timezone())
    return (Cheque.objects.filter(deleted_at__isnull=True,owner=user,kind='received',registered_checked=False,
                                  created_at__lt=midnight,due_date__gt=today)
            .exclude(status__in=('paid','void'))
            .exclude(Q(registration_followup_choice='self') & (Q(registration_answered_on__lt=today)|Q(registration_answered_on__isnull=True)))
            .exclude(Q(registration_answered_on=today) & (Q(registration_followup_choice='self')|
                      (Q(registration_followup_choice='service') & ~Q(registration_followup_channels='pending'))))
            .order_by('created_at','pk'))


def spending_reminders(user, today=None):
    today=today or timezone.localdate()
    midnight=timezone.make_aware(datetime.combine(today,time.min),timezone.get_current_timezone())
    return (Cheque.objects.filter(deleted_at__isnull=True,owner=user,kind='received',spending_destination='undecided',
                                  created_at__lt=midnight,due_date__gte=today)
            .exclude(status__in=('void','paid')).exclude(spending_reminder_answered_on=today).order_by('created_at','pk'))


def reminder_context(request):
    if not request.user.is_authenticated:return {'unread_reminder_count':0}
    today=timezone.localdate()
    spending=spending_reminders(request.user,today)
    legacy_self=SelfFollowupReminder.objects.filter(cheque__deleted_at__isnull=True,cheque__owner=request.user,
        cheque__kind='received',cheque__status__in=OPEN_STATUSES,cheque__unpaid_reported=True,
        cheque__followup_choice='self',due_date=F('cheque__due_date'),cancelled_at__isnull=True,
        read_at__isnull=True,scheduled_for__lte=timezone.now()).count()
    return {'unread_reminder_count':reminders_query(request.user,today).count()+due_reminders(request.user,today).count()+
            registration_reminders(request.user,today).count()+spending.count()+legacy_self,
            'spending_reminders':spending,'spending_open':request.GET.get('spending','')}


def home_reminders(user, opened=None):
    today=timezone.localdate();items=list(reminders_query(user,today))
    for c in items:
        c.reminder_days=(c.due_date-today).days
        c.due_jalali=jdatetime.date.fromgregorian(date=c.due_date).strftime('%Y/%m/%d')
        c.reminder_open=False
    return items


def home_self_reminders(user):
    # Preserve already scheduled legacy on-site reminders; new self choices do not schedule one.
    now=timezone.now()
    items=SelfFollowupReminder.objects.filter(cheque__deleted_at__isnull=True,cheque__owner=user,cheque__kind='received',
        cheque__status__in=OPEN_STATUSES,cheque__unpaid_reported=True,cheque__followup_choice='self',due_date=F('cheque__due_date'),
        cancelled_at__isnull=True,scheduled_for__lte=now,read_at__isnull=True).select_related('cheque').order_by('scheduled_for','pk')
    for item in items:
        item.scheduled_jalali=jdatetime.datetime.fromgregorian(datetime=timezone.localtime(item.scheduled_for)).strftime('%Y/%m/%d %H:%M')
        item.ready=True
    return items
