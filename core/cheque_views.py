from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render, get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_http_methods
from .forms import ChequeForm, ChequeCreateForm, ChequeEditForm, normalize
from .models import Cheque, ChequeStatusChange, ReminderRead, Party
import jdatetime
from django.utils import timezone
STEPS=[{'title':'بررسی چک','question':'آیا وضعیت رنگی چک را بررسی کردی؟','help':'لطفاً مشخص کنید وضعیت رنگی صادرکننده را بررسی کرده‌اید یا خیر.','key':'color_checked'},{'title':'وضعیت اعتباری','question':'وضعیت اعتباری صادرکننده چک را بررسی کردی؟','help':'بررسی اعتبار صادرکننده به کاهش ریسک دریافت چک کمک می‌کند.','key':'credit_checked'},{'title':'استعلام چک','question':'آیا چک به نامت ثبت شده؟','help':'مطمئن شوید وضعیت ثبت و انتقال چک را از طریق ابزارهای رسمی بررسی کرده‌اید.','key':'registered_checked'},{'title':'ثبت چک','key':'form'}]
@login_required
@require_http_methods(['GET','POST'])
def wizard(request):
    if request.method=='GET' and request.GET.get('continue') != '1':
        request.session.pop('cheque_wizard',None);request.session.pop('show_color_warning',None)
    state=request.session.get('cheque_wizard',{})
    step=max(1,min(int(state.get('step',1)),4))
    error=''; form=None
    if request.method=='POST':
        action=request.POST.get('action')
        if action=='dismiss_color_warning':
            request.session.pop('show_color_warning',None)
            return redirect(reverse('cheque_create')+'?continue=1')
        if action=='reset':
            request.session.pop('cheque_wizard',None);request.session.pop('show_color_warning',None);return redirect(reverse('cheque_create')+'?continue=1')
        if action=='back':
            if step == 4:
                state['form_data']={key: request.POST.get(key, '')[:2000] for key in ChequeCreateForm(user=request.user).fields}
            state['step']=max(1,step-1);request.session['cheque_wizard']=state;return redirect(reverse('cheque_create')+'?continue=1')
        if action=='choose' and step<4:
            choice=request.POST.get('choice')
            if choice in ('yes','no'):
                state[STEPS[step-1]['key']]=choice; request.session['cheque_wizard']=state
                if step in (1,2) and choice=='no': request.session['show_color_warning']=step
                else: request.session.pop('show_color_warning',None)
                return redirect(reverse('cheque_create')+'?continue=1')
            error='لطفاً یکی از گزینه‌ها را انتخاب کنید.'
        elif action=='next' and step<4:
            if state.get(STEPS[step-1]['key']) not in ('yes','no'): error='لطفاً یکی از گزینه‌ها را انتخاب کنید.'
            else:
                state['step']=step+1;request.session['cheque_wizard']=state;return redirect(reverse('cheque_create')+'?continue=1')
        elif action=='save' and step==4:
            if any(state.get(s['key']) not in ('yes','no') for s in STEPS[:3]):
                request.session.pop('cheque_wizard',None);return redirect(reverse('cheque_create')+'?continue=1')
            form=ChequeCreateForm(request.POST,user=request.user)
            if form.is_valid():
                from django.db import transaction
                with transaction.atomic():
                    obj=form.save(commit=False);obj.owner=request.user;obj.party=None
                    obj.receiving_source=form.cleaned_data['receiving_source']
                    obj.receiving_phones=form.cleaned_data.get('receiving_phones',[])
                    obj.spending_destination=form.cleaned_data['spending_destination']
                    obj.spending_owner_phone=form.cleaned_data.get('spending_owner_phone','')
                    obj.issuer=form.cleaned_data['issuer'];obj.beneficiary=form.cleaned_data['beneficiary']
                    obj.received_date=form.cleaned_data['received_date'];obj.due_date=form.cleaned_data['due_date']
                    obj.kind='received';obj.counterparty=form.cleaned_data['issuer']
                    for s in STEPS[:3]: setattr(obj,s['key'],state[s['key']]=='yes')
                    obj.save()
                request.session.pop('cheque_wizard',None)
                return redirect('cheque_success',pk=obj.pk)
    if step==4 and form is None: form=ChequeCreateForm(user=request.user,initial=state.get('form_data', {}))
    show_color_warning=request.session.pop('show_color_warning',False) if request.method=='GET' else False
    phones=[form[f'other_phone_{i}'] for i in range(1,11)] if form and step==4 else []
    return render(request,'core/wizard.html',{'step':step,'steps':STEPS,'current':STEPS[step-1],'choice':state.get(STEPS[step-1]['key']),'error':error,'form':form,'phone_fields':phones,'show_color_warning':show_color_warning==1 and step==1,'show_credit_warning':show_color_warning==2 and step==2})
@login_required
def success(request,pk):
    obj=get_object_or_404(Cheque,deleted_at__isnull=True,pk=pk,owner=request.user)
    return render(request,'core/cheque_success.html',{'cheque':obj,'due_jalali':jdatetime.date.fromgregorian(date=obj.due_date).strftime('%Y/%m/%d')})
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.contrib import messages

def list_context(request):
    query = request.GET.get('q', '').strip()[:100]
    status = request.GET.get('status', '')
    registered = request.GET.get('registered', '')
    records = Cheque.objects.filter(deleted_at__isnull=True,owner=request.user)
    due_date_text=normalize(request.GET.get('due_date','')).strip()
    due_date_error=''
    if due_date_text:
        try:
            pieces=due_date_text.replace('-','/').split('/')
            if len(pieces)!=3 or any(not part.isascii() or not part.isdigit() for part in pieces) or len(pieces[0])!=4 or any(len(part)>2 for part in pieces[1:]):raise ValueError
            y,m,d=map(int,pieces)
            if not 1300<=y<=1500:raise ValueError
            records=records.filter(due_date=jdatetime.date(y,m,d).togregorian())
        except ValueError:
            due_date_error='تاریخ سررسید شمسی معتبر وارد کنید؛ مثال ۱۴۰۵/۰۹/۱۵.'
            records=records.none()
    if query:
        q = normalize(query)
        records = records.filter(Q(issuer__icontains=query) | Q(beneficiary__icontains=query) | Q(serial__icontains=query) | Q(sayad_id__icontains=q) | Q(bank__icontains=query))
    if status in dict(Cheque._meta.get_field('status').choices): records=records.filter(status=status)
    else: status=''
    if registered in ('yes', 'no'): records=records.filter(registered_checked=(registered=='yes'))
    else: registered=''
    focus=request.GET.get('focus','')
    focus_page=None
    if focus.isascii() and focus.isdigit() and len(focus)<=18:
        target=records.filter(pk=int(focus)).first()
        if target:
            focus_page=records.filter(Q(created_at__gt=target.created_at)|Q(created_at=target.created_at,pk__gt=target.pk)).count()//15+1
    page = Paginator(records.order_by('-created_at', '-pk'), 15).get_page(request.GET.get('page') or focus_page)
    for cheque in page:
        cheque.days_remaining=(cheque.due_date-timezone.localdate()).days
        cheque.days_overdue=abs(cheque.days_remaining)
        cheque.due_jalali = jdatetime.date.fromgregorian(date=cheque.due_date).strftime('%Y/%m/%d')
        cheque.received_jalali = jdatetime.date.fromgregorian(date=cheque.received_date).strftime('%Y/%m/%d') if cheque.received_date else '—'
    params=request.GET.copy()
    page_params=params.copy();page_params.pop('page',None)
    return {'cheques':page, 'page_obj':page, 'query':query, 'status_filter':status, 'registered_filter':registered, 'statuses':Cheque._meta.get_field('status').choices, 'querystring':params.urlencode(), 'pagination_query':page_params.urlencode(), 'total':page.paginator.count, 'due_date_filter':due_date_text, 'due_date_error':due_date_error}

@login_required
@require_http_methods(['GET'])
def dashboard(request):
    return render(request, 'core/dashboard.html', list_context(request))

@login_required
@require_http_methods(['GET'])
def dashboard_export(request):
    from django.http import Http404, HttpResponse
    from .dashboard_exports import dashboard_excel, dashboard_pdf
    fmt=request.GET.get('format')
    if fmt not in ('excel','pdf'):raise Http404
    context=list_context(request)
    records=list(context['page_obj'].paginator.object_list)
    if fmt=='excel':
        data=dashboard_excel(records);content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';ext='xlsx'
    else:data=dashboard_pdf(records);content_type='application/pdf';ext='pdf'
    response=HttpResponse(data,content_type=content_type)
    response['Content-Disposition']=f'attachment; filename="rascheck-chequebook.{ext}"'
    response['Cache-Control']='private, no-store'
    return response

@login_required
@require_http_methods(['GET'])
def cheque_list(request):
    return render(request,'core/cheque_list.html',list_context(request))

@login_required
@require_http_methods(['GET','POST'])
def cheque_edit(request, pk):
    cheque=get_object_or_404(Cheque,deleted_at__isnull=True,pk=pk,owner=request.user)
    if request.method=='POST':
        form=ChequeEditForm(request.POST,instance=cheque)
        if form.is_valid():
            with transaction.atomic():
                locked=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).select_for_update(),pk=pk,owner=request.user)
                previous=locked.status
                old_due=locked.due_date
                old_issuer=locked.issuer
                old_beneficiary=locked.beneficiary
                old_registered=locked.registered_checked
                # Rebind to the locked row so unrelated fields are not overwritten by stale data.
                form=ChequeEditForm(request.POST, instance=locked)
                if form.is_valid():
                    obj=form.save(commit=False)
                    obj.received_date=form.cleaned_data['received_date'];obj.due_date=form.cleaned_data['due_date']
                    obj.counterparty=form.cleaned_data['issuer']
                    # A changed historical name may mean a different person. Do not silently keep the old association.
                    identity_changed=(obj.issuer != old_issuer)
                    if identity_changed:
                        obj.party = None
                        obj.receiving_source = ''
                        obj.receiving_phones = []
                        obj.followup_choice = ''
                    if obj.beneficiary != old_beneficiary:
                        obj.spending_destination = ''
                        obj.spending_reminder_answered_on = None
                    if obj.registered_checked != old_registered:
                        obj.registration_followup_choice = ''
                        obj.registration_followup_channels = ''
                        obj.due_registration_answer = ''
                        obj.registration_reason = ''
                        obj.registration_reason_recorded = False
                    if old_due != obj.due_date or previous != obj.status:
                        obj.unpaid_reported = False
                        obj.followup_choice = ''
                        obj.due_followup_channels = ''
                        obj.due_reminder_answered_on = None
                    obj.save()
                    if obj.registered_checked != old_registered:
                        from .followup_views import invalidate_draft
                        invalidate_draft(obj,purpose='registration')
                    if old_due != obj.due_date or previous != obj.status or identity_changed:
                        from .followup_views import invalidate_draft
                        # Payment removes both types from follow-up while retaining registration facts.
                        if old_due != obj.due_date or identity_changed or obj.status == 'paid':invalidate_draft(obj)
                        else:invalidate_draft(obj,purpose='due')
                        from .reminder_views import cancel_self_reminder
                        cancel_self_reminder(obj)
                    if old_due != obj.due_date or previous != obj.status:
                        ReminderRead.objects.filter(cheque=obj).delete()
                    if previous != obj.status: ChequeStatusChange.objects.create(cheque=obj,old_status=previous,new_status=obj.status)
                    messages.success(request,'تغییرات چک با موفقیت ذخیره شد.')
                    url=reverse('cheques')
                    if request.GET.urlencode(): url+='?'+request.GET.urlencode()
                    return redirect(url)
    else:
        form=ChequeEditForm(instance=cheque)
    context=list_context(request);context.update({'edit_form':form,'edit_cheque':cheque})
    return render(request,'core/cheque_list.html',context)


@login_required
@require_http_methods(['GET','POST'])
def cheque_delete(request,pk):
    from .models import ChequeDeletion
    c=get_object_or_404(Cheque,deleted_at__isnull=True,pk=pk,owner=request.user)
    if request.method=='POST':
        with transaction.atomic():
            c=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).select_for_update(),pk=pk,owner=request.user)
            c.deleted_at=timezone.now();c.save(update_fields=['deleted_at'])
            ChequeDeletion.objects.create(cheque=c,actor=request.user)
            from .followup_views import invalidate_draft
            from .reminder_views import cancel_self_reminder
            invalidate_draft(c);cancel_self_reminder(c)
        messages.success(request,'چک از فهرست‌های شما حذف شد؛ تاریخچه آن در مدیریت حفظ شده است.')
        return redirect('cheques')
    return render(request,'core/cheque_delete.html',{'cheque':c})
