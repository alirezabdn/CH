"""Personal, self-reported cheque risk list; not a banking or credit inquiry."""
import io
import jdatetime
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from .forms import PartyAssignmentForm, PartyDetailsForm, normalize
from .models import Cheque, Party
from .followup_policy import allowed

def blacklist_rows(user):
    qs=(Cheque.objects.filter(deleted_at__isnull=True,owner=user,kind='received').exclude(status__in=('paid','void'))
        .filter(Q(registered_checked=False,registration_followup_choice='service') | Q(unpaid_reported=True,followup_choice='service'))
        .select_related('party').order_by('party_id','pk'))
    groups={}
    for cheque in qs.iterator(chunk_size=1000):
        # Treat a broken cross-account relation as unassigned; never disclose its party.
        party=cheque.party if cheque.party_id and cheque.party.owner_id==user.pk else None
        key=('party',party.pk) if party else ('unlinked',cheque.pk)
        if key not in groups:
            groups[key]={'party':party,'name':party.name if party else (cheque.issuer or cheque.counterparty or 'نام ثبت نشده'),
                         'mobile':party.mobile if party else next((p for p in cheque.receiving_phones if p), ''), 'items':[], 'unlinked':party is None}
        reasons=[]
        if cheque.status=='bounced': reasons.append('چک برگشتی (اعلام کاربر)')
        if cheque.unpaid_reported: reasons.append('پاس نشده در سررسید (اعلام کاربر)')
        if cheque.due_registration_answer=='no': reasons.append('ثبت نشده به نام من (اعلام کاربر)')
        elif not cheque.registered_checked: reasons.append('ثبت به نام من تأیید نشده / بررسی نشده')
        if cheque.due_registration_answer=='no' and cheque.registration_reason_recorded and cheque.registration_reason:
            reasons.append('علت اعلام‌شده: '+cheque.registration_reason)
        groups[key]['items'].append({'id':cheque.pk,'reasons':reasons,'amount':cheque.amount,'due_date':cheque.due_date,'bank':cheque.bank,'sayad_id':cheque.sayad_id, 'unpaid':cheque.unpaid_reported and cheque.status=='pending','service':cheque.followup_choice=='service','sms_hidden':bool(cheque.sms_hidden_at),'registration_service':cheque.registration_followup_choice=='service','reg_sms':allowed(cheque,'registration','sms'),'reg_call':allowed(cheque,'registration','call'),'due_sms':allowed(cheque,'due','sms'),'due_call':allowed(cheque,'due','call'),'reg_pending':cheque.registration_followup_choice=='service' and cheque.registration_followup_channels=='pending','due_pending':cheque.followup_choice=='service' and cheque.due_followup_channels=='pending'})
    return sorted(groups.values(),key=lambda row:(row['unlinked'],row['name'],row['items'][0]['id']))

def page_context(request):
    records=Cheque.objects.filter(deleted_at__isnull=True,owner=request.user,kind='received').exclude(status__in=('paid','void'))
    query=request.GET.get('q','').strip()[:100]
    kind=request.GET.get('filter','all')
    if kind not in ('all','bounced','unregistered'):kind='all'
    if kind=='bounced': records=records.filter(status='bounced')
    elif kind=='unregistered': records=records.filter(registered_checked=False)
    if query:
        records=records.filter(Q(issuer__icontains=query)|Q(beneficiary__icontains=query)|Q(serial__icontains=query)|Q(sayad_id__icontains=normalize(query)))
    page=Paginator(records.order_by('-created_at','-pk'),10).get_page(request.GET.get('page'))
    for cheque in page:
        cheque.received_jalali=jdatetime.date.fromgregorian(date=cheque.received_date).strftime('%Y/%m/%d') if cheque.received_date else '—'
        cheque.due_jalali=jdatetime.date.fromgregorian(date=cheque.due_date).strftime('%Y/%m/%d')
    rows=blacklist_rows(request.user)
    focus=request.GET.get('focus','')
    focus_page=None
    if focus.isdigit():
        for i,row in enumerate(rows):
            if any(str(item['id'])==focus for item in row['items']):focus_page=i//20+1;break
    black_page=Paginator(rows,20).get_page(request.GET.get('black_page') or focus_page)
    params=request.GET.copy();params.pop('page',None);params.pop('black_page',None)
    next_steps=[]
    purpose=request.GET.get('purpose','')
    if purpose in ('due','registration') and focus.isascii() and focus.isdigit() and len(focus)<=18:
        c=Cheque.objects.filter(pk=int(focus),owner=request.user,deleted_at__isnull=True).first()
        if c:
            for ch,label in (('sms','پیگیری پیامکی'),('call','پیگیری تلفنی')):
                if allowed(c,purpose,ch):next_steps.append({'url':reverse('followup_'+ch),'label':label})
    return {'next_steps':next_steps,'cheques':page,'page_obj':page,'query':query,'filter_mode':kind,'filtered_count':page.paginator.count,
            'black_page':black_page,'person_count':sum(not row['unlinked'] for row in rows),
            'unlinked_count':sum(row['unlinked'] for row in rows),'base_query':params.urlencode()}

@login_required
@require_GET
def blacklist(request):
    return render(request,'core/blacklist.html',page_context(request))

@login_required
@require_GET
def blacklist_excel(request):
    from openpyxl.styles import Border, Side
    from .calculator_views import _excel_display_width
    rows=blacklist_rows(request.user)
    wb=Workbook();ws=wb.active;ws.title='فهرست شخصی';ws.sheet_view.rightToLeft=True;ws.freeze_panes='A2'
    headers=['ردیف','نام شخص یا شرکت','شماره همراه','شماره یکتای چک','مبلغ (تومان)','تاریخ سررسید','بانک','شناسه صیادی','علت ثبت']
    ws.append(headers)
    edge=Side(style='thin',color='8294A0');frame=Border(left=edge,right=edge,top=edge,bottom=edge)
    heading=PatternFill('solid',fgColor='A6D4F4');stripe=PatternFill('solid',fgColor='F0F7FC')
    centered=Alignment(horizontal='center',vertical='center',wrap_text=True)
    for cell in ws[1]:cell.fill=heading;cell.border=frame;cell.alignment=centered
    index=0
    for row in rows:
        for item in row['items']:
            index+=1;amount=item['amount'];amount=amount if amount<=999_999_999_999_999 else str(amount)
            due=jdatetime.date.fromgregorian(date=item['due_date']).strftime('%Y/%m/%d') if item['due_date'] else '—'
            reason=' ؛ '.join(item['reasons'])
            ws.append([index,row['name'],row['mobile'] or '—',str(item['id']),amount,due,item['bank'] or '—',item['sayad_id'] or '—',reason])
            for cell in ws[ws.max_row]:
                cell.border=frame;cell.alignment=centered
                if index%2==0:cell.fill=stripe
                if isinstance(cell.value,str):cell.data_type='s'
    for col in range(1,10):
        max_width=max((_excel_display_width(ws.cell(row,col).value) for row in range(1,ws.max_row+1)),default=0)
        ws.column_dimensions[get_column_letter(col)].width=min(255,max(8,max_width+3))
    for row in range(1,ws.max_row+1):
        lines=1
        for col in range(1,10):
            text=str(ws.cell(row,col).value or '')
            available=max(1,ws.column_dimensions[get_column_letter(col)].width-3)
            wrapped=sum(max(1,int((_excel_display_width(part)+available-1)//available)) for part in text.split('\n'))
            lines=max(lines,wrapped)
        if lines>1:ws.row_dimensions[row].height=min(409,15*lines)
    ws.auto_filter.ref=f'A1:I{ws.max_row}';ws.print_title_rows='1:1';ws.sheet_properties.pageSetUpPr.fitToPage=True
    ws.page_setup.fitToWidth=1;ws.page_setup.fitToHeight=0;ws.page_setup.orientation='landscape'
    output=io.BytesIO();wb.save(output)
    from .export_headers import add_excel_header
    response=HttpResponse(add_excel_header(output.getvalue(),'لیست سیاه'),content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition']='attachment; filename="rascheck-personal-list.xlsx"';response['Cache-Control']='private, no-store';return response

@login_required
@require_http_methods(['GET','POST'])
def assign_party(request,pk):
    cheque=get_object_or_404(Cheque,deleted_at__isnull=True,pk=pk,owner=request.user,kind='received')
    if request.method=='POST':
        form=PartyAssignmentForm(request.POST,user=request.user)
        if form.is_valid():
            with transaction.atomic():
                locked=get_object_or_404(Cheque.objects.filter(deleted_at__isnull=True).select_for_update(),pk=pk,owner=request.user,kind='received')
                choice=form.cleaned_data['party_choice']
                party=Party.objects.create(owner=request.user,name=form.cleaned_data['name'],mobile=form.cleaned_data['mobile']) if choice=='new' else form.party_map[choice]
                if locked.party_id != party.pk:
                    from .followup_views import invalidate_draft
                    invalidate_draft(locked)
                    from .reminder_views import cancel_self_reminder
                    cancel_self_reminder(locked)
                    locked.followup_choice=''
                locked.party=party;locked.save(update_fields=['party','followup_choice'])
            return redirect(reverse('blacklist')+'#blacklist-people')
    else:
        form=PartyAssignmentForm(user=request.user,initial={'name':cheque.issuer or cheque.counterparty,'party_choice':str(cheque.party_id) if cheque.party_id and cheque.party.owner_id==request.user.pk else ''})
    return render(request,'core/party_form.html',{'form':form,'cheque':cheque,'action':'assign'})

@login_required
@require_http_methods(['GET','POST'])
def edit_party(request,pk):
    party=get_object_or_404(Party,pk=pk,owner=request.user)
    form=PartyDetailsForm(request.POST if request.method=='POST' else None,initial={'name':party.name,'mobile':party.mobile})
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            party=get_object_or_404(Party.objects.select_for_update(),pk=pk,owner=request.user)
            changed=party.name!=form.cleaned_data['name'] or party.mobile!=form.cleaned_data['mobile']
            party.name=form.cleaned_data['name'];party.mobile=form.cleaned_data['mobile'];party.save(update_fields=['name','mobile'])
            if changed:
                from .models import FollowupDraft
                from django.utils import timezone
                FollowupDraft.objects.filter(cheque__deleted_at__isnull=True,cheque__owner=request.user,cheque__party=party,state='draft').update(state='invalidated',updated_at=timezone.now())
        return redirect(reverse('blacklist')+'#blacklist-people')
    return render(request,'core/party_form.html',{'form':form,'party':party,'action':'edit'})
