"""User-confirmed, local-only follow-up drafts; never sends or schedules communications."""
import jdatetime
from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods
from .auth_service import normalize_phone
from .models import Cheque, FollowupDraft
from .followup_policy import eligible_q, allowed

CHANNELS={'sms':'پیامکی','call':'تلفنی'}

def message_for(cheque, purpose, *, confirmed_count=0, site_url=""):
    # A preview is not a delivery. A future integration must supply its own
    # confirmed event count for (cheque, purpose, channel).
    if not isinstance(confirmed_count,int) or confirmed_count < 0:raise ValueError("Invalid confirmed count")
    name=(cheque.issuer or cheque.counterparty or '').strip() or 'نامشخص'
    due=jdatetime.date.fromgregorian(date=cheque.due_date).strftime('%Y/%m/%d') if cheque.due_date else 'نامشخص'
    amount=f'{cheque.amount:,}'
    sayad=cheque.sayad_id or 'نامشخص';bank=cheque.bank or 'نامشخص'
    status='برگشت خورده است' if purpose=='due' else 'ثبت نشده است'
    body=f'اطلاعیه شماره {confirmed_count+1}\nشرکت/جناب آقای {name} چک شما با تاریخ سررسید {due} با مبلغ {amount} تومان با شناسه صیادی {sayad} بانک {bank} {status}. لطفا هرچه سریع تر پیگیری بفرمائید. سامانه راس چک پیشگام در پیگیری های شما'
    return body+('\n'+site_url if site_url else '')

def attach_display_messages(page, site_url):
    for draft in page:
        draft.display_message=message_for(draft.cheque,draft.purpose)
        draft.site_url=site_url


def invalidate_draft(cheque,purpose=None):
    qs=FollowupDraft.objects.filter(cheque=cheque,state='draft')
    if purpose:qs=qs.filter(purpose=purpose)
    qs.update(state='invalidated',updated_at=timezone.now())

class DraftForm(forms.Form):
    recipient_phone=forms.CharField(label='شماره مقصد', max_length=20, widget=forms.TextInput(attrs={'inputmode':'numeric','autocomplete':'tel','placeholder':'۰۹۱۲۳۴۵۶۷۸۹','list':'cheque-phones'}))
    authorized=forms.BooleanField(label='تأیید می‌کنم شماره را بررسی کرده‌ام و مجاز به درخواست این پیگیری هستم.')
    def clean_recipient_phone(self):
        phone=normalize_phone(self.cleaned_data.get('recipient_phone'))
        if not phone:raise forms.ValidationError('شماره موبایل معتبر ایرانی وارد کنید.')
        return phone

@login_required
@require_GET
def index(request):
    return render(request,'core/followup_index.html')

@login_required
@require_GET
def listing(request,channel):
    if channel not in CHANNELS:raise Http404
    query=request.GET.get('q','').strip()[:100]
    if channel=='sms':return sms_listing(request,query)
    eligible=Cheque.objects.filter(deleted_at__isnull=True,owner=request.user,kind='received').filter(eligible_q(channel,'due')|eligible_q(channel,'registration')).select_related('party')
    if query:eligible=eligible.filter(Q(issuer__icontains=query)|Q(serial__icontains=query)|Q(sayad_id__icontains=query))
    page=Paginator(eligible.order_by('due_date','pk'),10).get_page(request.GET.get('page'))
    for c in page:
        c.due_jalali=jdatetime.date.fromgregorian(date=c.due_date).strftime('%Y/%m/%d')
        c.safe_party=c.party if c.party_id and c.party.owner_id==request.user.pk else None
        c.can_follow_due=allowed(c,'due',channel);c.can_follow_registration=allowed(c,'registration',channel)
    drafts=FollowupDraft.objects.filter(cheque__deleted_at__isnull=True,cheque__owner=request.user,channel=channel,state='draft').filter((Q(purpose='due') & eligible_q(channel,'due',prefix='cheque__')) | (Q(purpose='registration') & eligible_q(channel,'registration',prefix='cheque__'))).select_related('cheque').order_by('-updated_at','-pk')
    due_page=Paginator(drafts.filter(purpose='due'),10).get_page(request.GET.get('due_page'))
    reg_page=Paginator(drafts.filter(purpose='registration'),10).get_page(request.GET.get('reg_page'))
    attach_display_messages(due_page,request.build_absolute_uri('/'));attach_display_messages(reg_page,request.build_absolute_uri('/'))
    from urllib.parse import urlencode
    base_query=urlencode({'q':query}) if query else ''
    return render(request,'core/followup_list.html',{'channel':channel,'channel_label':CHANNELS[channel],'page_obj':page,'due_drafts':due_page,'registration_drafts':reg_page,'query':query,'base_query':base_query})

@login_required
@require_http_methods(['GET','POST'])
def prepare(request,channel,pk):
    if channel not in CHANNELS:raise Http404
    cheque=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).filter(eligible_q(channel,'due')).select_related('party'),pk=pk,owner=request.user,kind='received')
    party=cheque.party if cheque.party_id and cheque.party.owner_id==request.user.pk else None
    callback=normalize_phone(request.user.username)
    existing=FollowupDraft.objects.filter(cheque=cheque,purpose='due',channel=channel,state='draft').first()
    cheque_phones = [p for p in cheque.receiving_phones if normalize_phone(p)] if not party and cheque.receiving_source == 'other' and isinstance(cheque.receiving_phones,list) else []
    cheque_phone = cheque_phones[0] if cheque_phones else ''
    suggested=existing.recipient_phone if existing else ((party.mobile if party and party.mobile else '') or cheque_phone)
    form=DraftForm(request.POST if request.method=='POST' else None,initial={'recipient_phone':suggested})
    if request.method=='POST' and form.is_valid() and callback:
        with transaction.atomic():
            locked=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).filter(eligible_q(channel,'due')).select_for_update(),pk=pk,owner=request.user,kind='received')
            locked.followup_choice='service';locked.save(update_fields=['followup_choice'])
            from .reminder_views import cancel_self_reminder
            cancel_self_reminder(locked)
            FollowupDraft.objects.update_or_create(cheque=locked,purpose='due',channel=channel,defaults={'due_date':locked.due_date,'recipient_phone':form.cleaned_data['recipient_phone'],'callback_phone':callback,'message':message_for(locked,'due',site_url=request.build_absolute_uri('/')),'state':'draft','confirmed_at':timezone.now()})
        messages.success(request,'پیش‌نویس آزمایشی ذخیره شد؛ هیچ پیامک یا تماسی ارسال نشده است.')
        return redirect(reverse('followup_list',args=[channel])+'#followup-drafts')
    return render(request,'core/followup_prepare.html',{'form':form,'cheque':cheque,'party':party,'channel':channel,'channel_label':CHANNELS[channel],'callback':callback,'message_text':message_for(cheque,'due'), 'site_url':request.build_absolute_uri('/'), 'existing':existing, 'cheque_phone':cheque_phone, 'cheque_phones':cheque_phones})


@login_required
@require_GET
def sms_listing(request,query):
    from .forms import normalize
    name=request.GET.get('name','').strip()[:100]
    amount=normalize(request.GET.get('amount','')).replace(',','').replace('٬','').replace(' ','').strip()
    qs=Cheque.objects.filter(deleted_at__isnull=True,owner=request.user,kind='received',sms_hidden_at__isnull=True).filter(eligible_q('sms','due')|eligible_q('sms','registration'))
    if query:qs=qs.filter(Q(issuer__icontains=query)|Q(serial__icontains=query)|Q(sayad_id__icontains=normalize(query)))
    if name:qs=qs.filter(issuer__icontains=name)
    amount_error=''
    if amount:
        if not amount.isascii() or not amount.isdigit() or len(amount)>16:amount_error='مبلغ معتبر وارد کنید.';qs=qs.none()
        else:qs=qs.filter(amount=int(amount))
    page=Paginator(qs.order_by('due_date','pk'),10).get_page(request.GET.get('page'))
    for c in page:
        c.due_jalali=jdatetime.date.fromgregorian(date=c.due_date).strftime('%Y/%m/%d')
        c.can_follow_due=allowed(c,'due','sms');c.can_follow_registration=allowed(c,'registration','sms')
    drafts=FollowupDraft.objects.filter(cheque__deleted_at__isnull=True,cheque__owner=request.user,cheque__sms_hidden_at__isnull=True,channel='sms',state='draft').filter((Q(purpose='due') & eligible_q('sms','due',prefix='cheque__')) | (Q(purpose='registration') & eligible_q('sms','registration',prefix='cheque__'))).select_related('cheque').order_by('-updated_at','-pk')
    if query:drafts=drafts.filter(Q(cheque__issuer__icontains=query)|Q(cheque__serial__icontains=query)|Q(cheque__sayad_id__icontains=normalize(query)))
    if name:drafts=drafts.filter(cheque__issuer__icontains=name)
    if amount_error:drafts=drafts.none()
    elif amount:drafts=drafts.filter(cheque__amount=int(amount))
    due_page=Paginator(drafts.filter(purpose='due'),10).get_page(request.GET.get('due_page'))
    reg_page=Paginator(drafts.filter(purpose='registration'),10).get_page(request.GET.get('reg_page'))
    attach_display_messages(due_page,request.build_absolute_uri('/'));attach_display_messages(reg_page,request.build_absolute_uri('/'))
    params=request.GET.copy()
    for key in ('page','due_page','reg_page'):params.pop(key,None)
    return render(request,'core/followup_sms.html',{'page_obj':page,'due_drafts':due_page,'registration_drafts':reg_page,'query':query,'name':name,'amount':amount,'amount_error':amount_error,'base_query':params.urlencode()})

@login_required
@require_http_methods(['POST'])
def hide_sms(request,pk):
    with transaction.atomic():
        c=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).select_for_update(),pk=pk,owner=request.user,kind='received')
        c.sms_hidden_at=timezone.now();c.save(update_fields=['sms_hidden_at'])
    messages.success(request,'چک فقط از صفحه پیامکی پنهان شد؛ خود چک و سابقه حفظ شدند.')
    return redirect('followup_sms')

@login_required
@require_http_methods(['POST'])
def restore_sms(request,pk):
    with transaction.atomic():
        c=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).select_for_update(),pk=pk,owner=request.user,kind='received')
        c.sms_hidden_at=None;c.save(update_fields=['sms_hidden_at'])
    return redirect(reverse('blacklist')+'?focus='+str(pk)+'#blacklist-people')

@login_required
@require_http_methods(['GET','POST'])
def prepare_registration(request,pk,channel='sms'):
    if channel not in CHANNELS:raise Http404
    cheque=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).filter(eligible_q(channel,'registration')).select_related('party'),pk=pk,owner=request.user,kind='received')
    party=cheque.party if cheque.party_id and cheque.party.owner_id==request.user.pk else None
    callback=normalize_phone(request.user.username)
    existing=FollowupDraft.objects.filter(cheque=cheque,purpose='registration',channel=channel,state='draft').first()
    phones=[p for p in cheque.receiving_phones if normalize_phone(p)] if not party and cheque.receiving_source=='other' and isinstance(cheque.receiving_phones,list) else []
    suggested=existing.recipient_phone if existing else ((party.mobile if party and party.mobile else '') or (phones[0] if phones else ''))
    text=message_for(cheque,'registration')
    form=DraftForm(request.POST if request.method=='POST' else None,initial={'recipient_phone':suggested})
    if request.method=='POST' and form.is_valid() and callback:
        with transaction.atomic():
            locked=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).filter(eligible_q(channel,'registration')).select_for_update(),pk=pk,owner=request.user,kind='received')
            FollowupDraft.objects.update_or_create(cheque=locked,purpose='registration',channel=channel,defaults={'due_date':locked.due_date,'recipient_phone':form.cleaned_data['recipient_phone'],'callback_phone':callback,'message':message_for(locked,'registration',site_url=request.build_absolute_uri('/')),'state':'draft','confirmed_at':timezone.now()})
        messages.success(request,'پیش‌نویس آزمایشی ثبت چک ذخیره شد؛ هیچ پیامی ارسال نشده است.')
        return redirect(reverse('followup_list',args=[channel])+'#registration-drafts')
    return render(request,'core/followup_prepare.html',{'form':form,'cheque':cheque,'party':party,'channel':channel,'channel_label':CHANNELS[channel]+' ثبت چک','callback':callback,'message_text':text,'site_url':request.build_absolute_uri('/'),'existing':existing,'cheque_phone':phones[0] if phones else '', 'cheque_phones':phones})
