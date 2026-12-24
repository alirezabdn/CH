from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods
from django import forms
from datetime import datetime
import re
import jdatetime
from .forms import normalize
from .models import Cheque, ReminderRead, SelfFollowupReminder
from .reminders import stage_for

@login_required
@require_POST
def open_reminder(request, pk):
    """Acknowledge an informational notification, or open the due question."""
    with transaction.atomic():
        cheque=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).select_for_update(),pk=pk,owner=request.user,kind='received',status__in=('pending','bounced'))
        stage=stage_for((cheque.due_date-timezone.localdate()).days)
        if stage in (7,3):
            ReminderRead.objects.get_or_create(cheque=cheque,due_date=cheque.due_date,stage=stage)
            return redirect(reverse('home')+'#due-reminders')
        if cheque.due_date>timezone.localdate():raise Http404('Reminder not available')
    return redirect(reverse('home')+'?reminder='+str(pk)+'#due-reminders')

@login_required
@require_POST
def due_response(request,pk):
    from .models import ChequeStatusChange
    from .followup_views import invalidate_draft
    answer=request.POST.get('answer')
    if answer not in ('yes','no'):raise Http404
    with transaction.atomic():
        c=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).select_for_update(),pk=pk,owner=request.user,kind='received',due_date__lte=timezone.localdate())
        if c.status=='paid' and answer=='yes':return redirect(reverse('home')+'#due-reminders')
        if c.status not in ('pending','bounced'):raise Http404
        if answer=='yes':
            previous=c.status;c.status='paid';c.unpaid_reported=False;c.followup_choice='';c.due_followup_channels='';c.due_reminder_answered_on=timezone.localdate()
            c.save(update_fields=['status','unpaid_reported','followup_choice','due_followup_channels','due_reminder_answered_on'])
            cancel_self_reminder(c);ChequeStatusChange.objects.create(cheque=c,old_status=previous,new_status='paid')
            # Payment removes this cheque from both follow-up lists, without deleting history.
            invalidate_draft(c)
            return redirect(reverse('home')+'#due-reminders')
        c.unpaid_reported=True
        if c.followup_choice=='self' or (c.followup_choice=='service' and c.due_followup_channels!='pending'):
            c.due_reminder_answered_on=timezone.localdate()
        c.save(update_fields=['unpaid_reported','due_reminder_answered_on'])
    return redirect(reverse('home')+'?reminder='+str(pk)+'#due-reminders')

@login_required
@require_POST
def choose_followup(request,pk):
    from .followup_views import invalidate_draft
    choice=request.POST.get('choice')
    if choice not in ('self','service'):raise Http404
    with transaction.atomic():
        c=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).select_for_update(),pk=pk,owner=request.user,kind='received',status__in=('pending','bounced'),unpaid_reported=True)
        c.followup_choice=choice
        if choice=='self':
            c.due_followup_channels='';c.due_reminder_answered_on=timezone.localdate()
            invalidate_draft(c,purpose='due');cancel_self_reminder(c)
        else:
            c.due_followup_channels='pending';cancel_self_reminder(c)
        c.save(update_fields=['followup_choice','due_followup_channels','due_reminder_answered_on'])
    if choice=='service':return redirect('select_followup_channels',pk=pk,purpose='due')
    if request.POST.get('source')=='dashboard':
        from django.contrib import messages
        messages.success(request,'روش پیگیری سررسید ذخیره شد؛ ارسال پیامک و تماس واقعی فعال نیست.')
        query=request.POST.get('return_query','')[:2000]
        return redirect(reverse('panel')+('?' + query if query else ''))
    return redirect(reverse('home')+'#due-reminders')

@login_required
@require_http_methods(['GET','POST'])
def select_followup_channels(request,pk,purpose):
    from django.shortcuts import render
    from .followup_views import invalidate_draft
    if purpose not in ('due','registration'):raise Http404
    with transaction.atomic():
        qs=Cheque.objects.filter(deleted_at__isnull=True,owner=request.user,kind='received').exclude(status__in=('paid','void'))
        if purpose=='due':qs=qs.filter(status__in=('pending','bounced'),unpaid_reported=True,followup_choice='service')
        else:qs=qs.filter(registered_checked=False,registration_followup_choice='service')
        c=get_object_or_404(qs.select_for_update(),pk=pk)
        if request.method=='POST':
            channels=request.POST.get('channels')
            if channels not in ('sms','call','both'):raise Http404
            field='due_followup_channels' if purpose=='due' else 'registration_followup_channels'
            setattr(c,field,channels);fields=[field]
            if purpose=='due':c.due_reminder_answered_on=timezone.localdate();fields.append('due_reminder_answered_on')
            c.save(update_fields=fields)
            # Never delete prior drafts; unselected active drafts cannot be sent later.
            if channels!='both':
                from .models import FollowupDraft
                FollowupDraft.objects.filter(cheque=c,purpose=purpose,state='draft').exclude(channel=channels).update(state='invalidated',updated_at=timezone.now())
            return redirect(reverse('blacklist')+'?focus='+str(pk)+'&purpose='+purpose+'#blacklist-people')
    return render(request,'core/select_followup_channels.html',{'cheque':c,'purpose':purpose})


def cancel_self_reminder(cheque):
    SelfFollowupReminder.objects.filter(cheque=cheque,cancelled_at__isnull=True).update(cancelled_at=timezone.now(),updated_at=timezone.now())

def flow_return(cheque):
    if cheque.due_date==timezone.localdate():return redirect(reverse('home')+'?reminder='+str(cheque.pk)+'#due-reminders')
    return redirect('unpaid_review',pk=cheque.pk)

@login_required
@require_POST
def registration_response(request,pk):
    answer=request.POST.get('answer')
    if answer not in ('yes','no'):raise Http404
    with transaction.atomic():
        c=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).select_for_update(),pk=pk,owner=request.user,kind='received',status='pending',due_date__lte=timezone.localdate())
        if not c.unpaid_reported and c.due_date != timezone.localdate(): raise Http404
        c.registration_answered_on=timezone.localdate();c.registration_reminder_read_on=timezone.localdate()
        if c.due_registration_answer!=answer:
            c.due_registration_answer=answer;c.registration_reason='';c.registration_reason_recorded=False
        c.registered_checked=(answer=='yes')
        if answer=='yes':
            c.registration_followup_choice=''
            from .followup_views import invalidate_draft
            invalidate_draft(c,purpose='registration')
        c.save(update_fields=['due_registration_answer','registered_checked','registration_reason','registration_reason_recorded','registration_followup_choice','registration_answered_on','registration_reminder_read_on'])
        if c.due_date==timezone.localdate():
            ReminderRead.objects.get_or_create(cheque=c,due_date=c.due_date,stage=0)
    return flow_return(c)

@login_required
@require_POST
def registration_reason(request,pk):
    reason=request.POST.get('reason','').strip()
    if len(reason)>1000:
        from django.contrib import messages
        messages.error(request,'علت نباید بیشتر از ۱۰۰۰ حرف باشد.')
        return redirect('unpaid_review',pk=pk)
    with transaction.atomic():
        c=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).select_for_update(),pk=pk,owner=request.user,kind='received',status='pending',unpaid_reported=True,due_registration_answer='no',due_date__lte=timezone.localdate())
        c.registration_reason=reason;c.registration_reason_recorded=True;c.save(update_fields=['registration_reason','registration_reason_recorded'])
    return flow_return(c)

@login_required
@require_http_methods(['GET'])
def unpaid_review(request,pk):
    from django.shortcuts import render
    c=get_object_or_404(Cheque,deleted_at__isnull=True,pk=pk,owner=request.user,kind='received',status__in=('pending','bounced'),unpaid_reported=True,due_date__lte=timezone.localdate())
    return render(request,'core/unpaid_review.html',{'cheque':c})

class ScheduleForm(forms.Form):
    date=forms.CharField(label='تاریخ یادآوری شمسی',max_length=20,widget=forms.TextInput(attrs={'placeholder':'۱۴۰۵/۰۹/۰۱','inputmode':'numeric','autocomplete':'off'}))
    time=forms.CharField(label='ساعت یادآوری',max_length=5,widget=forms.TimeInput(format='%H:%M',attrs={'type':'time'}))
    def clean(self):
        data=super().clean();date=normalize(data.get('date'));time=normalize(data.get('time'))
        try:
            parts=date.replace('-','/').split('/')
            if len(parts)!=3 or any(not re.fullmatch(r'[0-9]+',x) for x in parts):raise ValueError
            y,m,d=map(int,parts)
            if not 1300<=y<=1500:raise ValueError
            gregorian=jdatetime.date(y,m,d).togregorian()
        except ValueError:
            self.add_error('date','تاریخ شمسی معتبر به صورت سال/ماه/روز وارد کنید.');return data
        try:
            if not re.fullmatch(r'[0-9]{1,2}:[0-9]{2}',time):raise ValueError
            hh,mm=map(int,time.split(':'));naive=datetime(gregorian.year,gregorian.month,gregorian.day,hh,mm)
            aware=timezone.make_aware(naive,timezone.get_current_timezone())
        except ValueError:
            self.add_error('time','ساعت معتبر وارد کنید.');return data
        if aware<=timezone.now():self.add_error('date','زمان یادآوری باید در آینده باشد.')
        else:data['scheduled_for']=aware
        return data

@login_required
@require_http_methods(['GET','POST'])
def schedule_self_followup(request,pk):
    from django.shortcuts import render
    from django.contrib import messages
    c=get_object_or_404(Cheque,deleted_at__isnull=True,pk=pk,owner=request.user,kind='received',status='pending',unpaid_reported=True,followup_choice='self',due_date__lte=timezone.localdate())
    current=SelfFollowupReminder.objects.filter(cheque=c,cancelled_at__isnull=True).first()
    initial={}
    if current:
        dt=timezone.localtime(current.scheduled_for);initial={'date':jdatetime.date.fromgregorian(date=dt.date()).strftime('%Y/%m/%d'),'time':dt.strftime('%H:%M')}
    form=ScheduleForm(request.POST if request.method=='POST' else None,initial=initial)
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            locked=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).select_for_update(),pk=pk,owner=request.user,kind='received',status='pending',unpaid_reported=True,followup_choice='self',due_date__lte=timezone.localdate())
            existing=SelfFollowupReminder.objects.filter(cheque=locked).first();when=form.cleaned_data['scheduled_for']
            if not existing:
                SelfFollowupReminder.objects.create(cheque=locked,due_date=locked.due_date,scheduled_for=when)
            elif existing.scheduled_for!=when or existing.cancelled_at is not None or existing.due_date!=locked.due_date:
                existing.due_date=locked.due_date;existing.scheduled_for=when;existing.read_at=None;existing.cancelled_at=None;existing.save()
        messages.success(request,'یادآوری درون سایت ثبت شد؛ ارسال پیامک واقعی هنوز فعال نیست.')
        return redirect(reverse('home')+'#due-reminders')
    return render(request,'core/schedule_followup.html',{'cheque':c,'form':form,'current':current})

@login_required
@require_POST
def open_self_reminder(request,pk):
    with transaction.atomic():
        c=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).select_for_update(),pk=pk,owner=request.user,kind='received',status__in=('pending','bounced'),unpaid_reported=True,followup_choice='self')
        reminder=get_object_or_404(SelfFollowupReminder.objects.select_for_update(),cheque=c,due_date=c.due_date,cancelled_at__isnull=True,scheduled_for__lte=timezone.now())
        if reminder.read_at is None:reminder.read_at=timezone.now();reminder.save(update_fields=['read_at','updated_at'])
    return redirect(reverse('unpaid_review',args=[pk]))

@login_required
@require_POST
def open_registration_reminder(request,pk):
    from .reminders import registration_reminders
    with transaction.atomic():
        c=get_object_or_404(registration_reminders(request.user).select_for_update(),pk=pk)
        c.registration_reminder_read_on=timezone.localdate();c.save(update_fields=['registration_reminder_read_on'])
    return redirect(reverse('home')+'?registration='+str(pk)+'#due-reminders')

@login_required
@require_POST
def daily_registration_response(request,pk):
    from .reminders import registration_reminders
    answer=request.POST.get('answer')
    if answer not in ('yes','no'):raise Http404
    with transaction.atomic():
        c=get_object_or_404(registration_reminders(request.user).select_for_update(),pk=pk)
        c.registration_reminder_read_on=timezone.localdate();c.registration_answered_on=timezone.localdate()
        if answer=='yes':
            from .followup_views import invalidate_draft
            invalidate_draft(c,purpose='registration')
            c.registered_checked=True;c.due_registration_answer='yes';c.registration_reason='';c.registration_reason_recorded=False;c.registration_followup_choice='';c.registration_followup_channels=''
        else:c.due_registration_answer='no'
        c.save(update_fields=['registration_reminder_read_on','registration_answered_on','registered_checked','due_registration_answer','registration_reason','registration_reason_recorded','registration_followup_choice','registration_followup_channels'])
        due_question=c.status in ('pending','bounced') and c.due_date==timezone.localdate() and c.due_reminder_answered_on!=timezone.localdate()
    if due_question:return redirect(reverse('home')+'?reminder='+str(pk)+'#due-reminders')
    return redirect(reverse('home')+ ('?registration='+str(pk) if answer=='no' else '')+'#due-reminders')

@login_required
@require_POST
def registration_followup(request,pk):
    choice=request.POST.get('choice')
    if choice not in ('self','service'):raise Http404
    with transaction.atomic():
        c=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).exclude(status__in=('paid','void')).select_for_update(),pk=pk,owner=request.user,kind='received',registered_checked=False)
        c.registration_followup_choice=choice
        if choice=='self':
            c.registration_answered_on=timezone.localdate();c.registration_followup_channels=''
            from .followup_views import invalidate_draft
            invalidate_draft(c,purpose='registration')
        else:c.registration_followup_channels='pending'
        c.save(update_fields=['registration_followup_choice','registration_answered_on','registration_followup_channels'])
    if choice=='service':return redirect('select_followup_channels',pk=pk,purpose='registration')
    return redirect(reverse('home')+'#due-reminders')


@login_required
@require_POST
def spending_reminder_open(request,pk):
    from .reminders import spending_reminders
    with transaction.atomic():
        c=get_object_or_404(spending_reminders(request.user).select_for_update(),pk=pk)
        c.spending_reminder_read_on=timezone.localdate();c.save(update_fields=['spending_reminder_read_on'])
    return redirect(reverse('home')+'?spending='+str(pk)+'#due-reminders')

@login_required
@require_POST
def spending_reminder_response(request,pk):
    from .reminders import spending_reminders
    from django.contrib import messages
    choice=request.POST.get('choice','');name=request.POST.get('beneficiary','').strip()
    if choice not in ('not_yet','self','other'):raise Http404
    with transaction.atomic():
        c=get_object_or_404(spending_reminders(request.user).select_for_update(),pk=pk)
        if choice=='other' and (not name or len(name)>150):
            messages.error(request,'برای شخص / شرکت دیگر، نام معتبر تا ۱۵۰ حرف را وارد کنید.')
            return redirect(reverse('home')+'?spending='+str(pk)+'#due-reminders')
        c.spending_reminder_read_on=timezone.localdate();c.spending_reminder_answered_on=timezone.localdate()
        if choice=='self':c.spending_destination='self';c.beneficiary='به خودم خرج می‌کنم'
        elif choice=='other':c.spending_destination='other';c.beneficiary=name
        c.save(update_fields=['spending_reminder_read_on','spending_reminder_answered_on','spending_destination','beneficiary'])
    if choice=='not_yet':
        if c.due_date==timezone.localdate():messages.success(request,'پاسخ شما ذخیره شد؛ یادآوری تعیین مقصد تا پایان امروز است.')
        else:messages.success(request,'پاسخ شما ذخیره شد؛ فردا دوباره در سایت یادآوری می‌شود.')
    else:messages.success(request,'مقصد خرج ذخیره شد و یادآوری مقصد برای این چک متوقف شد.')
    return redirect(reverse('home')+'#due-reminders')
