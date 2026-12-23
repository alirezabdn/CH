import io
from django.contrib.auth.decorators import login_required
import re
import textwrap
import unicodedata
import jdatetime
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods
from .forms import normalize
from .models import Cheque
from .ras_views import fa, visual, to_jalali, ensure_pdf_font, pdf_wrap

MAX_SELECTED=100

def _excel_display_width(value):
    """Conservative character-width estimate; Excel widths depend on local fonts."""
    def width(line):
        count=0.0
        for char in line:
            if unicodedata.combining(char) or char in ('\u200c','\u200d'):continue
            if unicodedata.east_asian_width(char) in ('W','F'):count+=2
            elif char in 'MW@%#':count+=1.5
            elif '\u0600'<=char<='\u06ff':count+=1.2
            else:count+=1
        return count
    return max((width(line) for line in str(value if value is not None else '').splitlines()),default=0)

def raw_cheque_excel(cheques):
    """Calculator export with a bordered table and a separate total."""
    wb=Workbook();ws=wb.active;ws.title='گزارش چک‌ها';ws.sheet_view.rightToLeft=True
    ws.append(['ردیف','شناسه داخلی','تاریخ دریافت','تاریخ سررسید','از کی گرفتی','به کی می‌خوای خرجش کنی','شماره سریال','شناسه صیادی','بانک','مبلغ (تومان)','وضعیت چک'])
    for index,c in enumerate(cheques,1):
        amount=c.amount if c.amount<=999_999_999_999_999 else str(c.amount)
        ws.append([index,str(c.pk),to_jalali(c.received_date),to_jalali(c.due_date),c.issuer,c.beneficiary,c.serial,c.sayad_id,c.bank,amount,c.get_status_display()])
        for cell in ws[ws.max_row]:
            if isinstance(cell.value,str):cell.data_type='s'
    last_main=ws.max_row
    total=sum(c.amount for c in cheques)
    total_row=last_main+2
    ws.cell(total_row,9,'جمع مبالغ (تومان)')
    total_cell=ws.cell(total_row,10,total if total<=999_999_999_999_999 else str(total))
    if isinstance(total_cell.value,str):total_cell.data_type='s'
    edge=Side(style='thin',color='8294A0')
    frame=Border(left=edge,right=edge,top=edge,bottom=edge)
    heading=PatternFill('solid',fgColor='A6D4F4')
    stripe=PatternFill('solid',fgColor='F0F7FC')
    centered=Alignment(horizontal='center',vertical='center',wrap_text=True)
    for row in ws.iter_rows(min_row=1,max_row=last_main,min_col=1,max_col=11):
        for cell in row:
            cell.border=frame;cell.alignment=centered
            if cell.row==1:cell.fill=heading
            elif cell.row%2==1:cell.fill=stripe
    for column in (9,10):
        cell=ws.cell(total_row,column);cell.border=frame;cell.alignment=centered
        cell.fill=heading if column==9 else stripe
    # Estimate a readable width from header and contents including the total.
    # 255 is Excel's hard column-width limit; extra-long entries wrap instead.
    for column in range(1,12):
        widths=[_excel_display_width(ws.cell(row,column).value) for row in list(range(1,last_main+1))+[total_row]]
        ws.column_dimensions[get_column_letter(column)].width=min(255,max(8,max(widths,default=0)+3))
    for row in range(1,last_main+1):
        lines=1
        for column in range(1,12):
            cell=ws.cell(row,column)
            text=str(cell.value if cell.value is not None else '')
            available=max(1,ws.column_dimensions[get_column_letter(column)].width-3)
            wrapped=sum(max(1,int((_excel_display_width(part)+available-1)//available)) for part in text.split('\n'))
            lines=max(lines,wrapped)
        if lines>1:ws.row_dimensions[row].height=min(409,15*lines)
    out=io.BytesIO();wb.save(out);return out.getvalue()

def cheque_excel(cheques, *, formal_layout=False):
    if formal_layout:return raw_cheque_excel(cheques)
    wb=Workbook();ws=wb.active;ws.title='گزارش چک‌ها';ws.sheet_view.rightToLeft=True;ws.freeze_panes='C2';ws.sheet_view.showGridLines=False
    headers=['ردیف','شناسه داخلی','تاریخ دریافت','تاریخ سررسید','از کی گرفتی','به کی می‌خوای خرجش کنی','شماره سریال','شناسه صیادی','بانک','مبلغ (تومان)','وضعیت چک']
    ws.append(headers)
    for cell in ws[1]:
        cell.fill=PatternFill('solid',fgColor='17365C');cell.font=Font(name='Tahoma',bold=True,color='FFFFFF',size=10);cell.alignment=Alignment(horizontal='center',vertical='center',wrap_text=True)
    ws.row_dimensions[1].height=32
    border=Side(style='hair',color='DEE8F2')
    for index,c in enumerate(cheques,1):
        amount=c.amount if c.amount<=999_999_999_999_999 else str(c.amount)
        values=[index,str(c.pk),to_jalali(c.received_date),to_jalali(c.due_date),c.issuer,c.beneficiary,c.serial,c.sayad_id,c.bank,amount,c.get_status_display()]
        ws.append(values)
        for cell in ws[ws.max_row]:
            cell.alignment=Alignment(horizontal='right',vertical='center',wrap_text=True);cell.font=Font(name='Tahoma',size=10,color='1E3550')
            cell.fill=PatternFill('solid',fgColor='F1F6FC' if index%2==0 else 'FFFFFF');cell.border=Border(bottom=border)
            # Text is explicitly typed, including values that start with =,+,- or @.
            if isinstance(cell.value,str): cell.data_type='s';cell.number_format='@'
        ws.row_dimensions[ws.max_row].height=27
        ws.cell(ws.max_row,10).font=Font(name='Tahoma',bold=True,size=10,color='155B8F')
        if isinstance(amount,int): ws.cell(ws.max_row,10).number_format='#,##0'
    row=ws.max_row+2;total=sum(c.amount for c in cheques)
    ws.cell(row,9,'جمع مبالغ (تومان)')
    total_cell=ws.cell(row,10,total if total<=999_999_999_999_999 else str(total))
    if isinstance(total_cell.value,str): total_cell.data_type='s';total_cell.number_format='@'
    else: total_cell.number_format='#,##0'
    for cell in (ws.cell(row,9),total_cell):
        cell.fill=PatternFill('solid',fgColor='DCEBF8');cell.font=Font(name='Tahoma',bold=True,color='17365C',size=10);cell.alignment=Alignment(horizontal='right',vertical='center')
    ws.row_dimensions[row].height=30
    ws.auto_filter.ref=f'A1:K{len(cheques)+1}';ws.print_title_rows='1:1';ws.sheet_properties.pageSetUpPr.fitToPage=True;ws.page_setup.fitToWidth=1;ws.page_setup.fitToHeight=0;ws.page_setup.orientation='landscape'
    for i,width in enumerate([9,15,17,17,25,25,24,23,18,23,20],1): ws.column_dimensions[get_column_letter(i)].width=width
    out=io.BytesIO();wb.save(out);return out.getvalue()

def cheque_pdf(cheques, title=None, *, page_name="ماشین‌حساب", stamp=None, dashboard=False):
    from .export_headers import export_stamp
    day,hour=stamp or export_stamp()
    ensure_pdf_font();out=io.BytesIO();pdf=canvas.Canvas(out,pagesize=A4);width,height=A4
    pdf.setTitle('RasCheck - cheque report')
    ink=HexColor('#17365C');muted=HexColor('#5E7187');blue=HexColor('#2F78C4');line=HexColor('#DCE7F1')
    left=36;right_edge=width-36;usable=right_edge-left
    def draw(text,y,size=10,color=ink):
        pdf.setFillColor(color);pdf.setFont('Vazirmatn',size);pdf.drawRightString(right_edge-12,y,visual(str(text)))
    def header():
        pdf.setFillColor(ink);pdf.rect(0,height-100,width,100,fill=1,stroke=0)
        draw(page_name,height-25,13,HexColor('#FFFFFF'))
        draw('تاریخ دانلود: '+fa(day)+'    ساعت دانلود: '+fa(hour),height-46,9,HexColor('#C9DCEF'))
        draw(title or 'اطلاعات ثبت‌شده توسط کاربر؛ این گزارش استعلام بانکی نیست.',height-69,9,HexColor('#C9DCEF'))
    def footer():
        pdf.setStrokeColor(line);pdf.line(left,32,right_edge,32);draw('راس‌چک  |  صفحه '+fa(pdf.getPageNumber()),18,8,muted)
    def new_page():
        footer();pdf.showPage();header();return height-119
    header();y=height-119
    for index,c in enumerate(cheques,1):
        heading=f'چک شماره {fa(index)}  |  شناسه داخلی {fa(c.pk)}'
        fields=[f'مبلغ: {fa(f"{c.amount:,}")} تومان  |  وضعیت: {c.get_status_display()}',f'تاریخ دریافت: {fa(to_jalali(c.received_date) or "-")}  |  سررسید: {fa(to_jalali(c.due_date))}',f'شناسه صیادی: {fa(c.sayad_id or "-")}  |  شماره سریال: {fa(c.serial or "-")}',f'بانک: {c.bank or "-"}',f'دریافت از: {c.issuer or "-"}',f'واگذاری به: {c.beneficiary or "-"}',f'شرح چک: {c.notes or "-"}']
        if dashboard:
            from django.utils import timezone
            days=(c.due_date-timezone.localdate()).days
            remaining=(fa(days)+' روز') if days>0 else ('امروز' if days==0 else (fa(abs(days))+' روز گذشته'))
            fields.extend([f'مانده تا سررسید: {remaining}',f'وضعیت ثبت: {"ثبت شده · اعلام شما" if c.registered_checked else "ثبت نشده / بررسی نشده"}',f'پیگیری ثبت: {c.get_registration_followup_choice_display() if not c.registered_checked and c.registration_followup_choice else ("ثبت شده" if c.registered_checked else "انتخاب نشده")}',f'پیگیری سررسید: {c.get_followup_choice_display() if c.unpaid_reported and c.status=="pending" and c.followup_choice else ("انتخاب نشده" if c.unpaid_reported and c.status=="pending" else "پس از اعلام پاس‌نشدن")}'])
            if c.unpaid_reported and c.status!='paid':fields[0]=f'مبلغ: {fa(f"{c.amount:,}")} تومان  |  وضعیت: پاس نشده · اعلام شما'
        if y<125:y=new_page()
        pdf.setFillColor(HexColor('#E9F2FB'));pdf.roundRect(left,y-25,usable,25,5,fill=1,stroke=0);draw(heading,y-17,10,blue);y-=32
        for text in fields:
            for part in pdf_wrap(text,usable-24,9):
                if y<58:y=new_page()
                draw(part,y,9);y-=16
        pdf.setStrokeColor(line);pdf.line(left,y+5,right_edge,y+5);y-=12
    if y<95:y=new_page()
    pdf.setFillColor(HexColor('#EAF4FC'));pdf.roundRect(left,y-31,usable,30,6,fill=1,stroke=0)
    draw(f'جمع مبالغ: {fa(f"{sum(c.amount for c in cheques):,}")} تومان',y-20,11,ink)
    footer();pdf.showPage();pdf.save();return out.getvalue()

@login_required
@require_http_methods(['GET','POST'])
def calculator(request):
    query=request.GET.get('q','').strip()[:100];page_number=request.GET.get('page','1')
    selected=[];errors=[];initial_total='';chosen=[]
    records=Cheque.objects.none()
    if request.user.is_authenticated:
        records=Cheque.objects.filter(deleted_at__isnull=True,owner=request.user)
        if query: records=records.filter(Q(issuer__icontains=query)|Q(beneficiary__icontains=query)|Q(serial__icontains=query)|Q(sayad_id__icontains=normalize(query)))
    page=Paginator(records.order_by('-created_at','-pk'),10).get_page(page_number)
    if request.method=='POST':
        raw=request.POST.getlist('selected');action=request.POST.get('action')
        if not raw: errors.append('ابتدا حداقل یک چک را انتخاب کنید.')
        elif len(raw)>MAX_SELECTED or any(not re.fullmatch(r'[0-9]{1,18}',v) for v in raw): errors.append('انتخاب چک‌ها معتبر نیست.')
        else:
            ids={int(i) for i in raw};selected=list(ids)
            chosen=list(Cheque.objects.filter(deleted_at__isnull=True,owner=request.user,pk__in=ids).order_by('-created_at','-pk'))
            if len(chosen)!=len(ids): errors.append('یک یا چند چک انتخاب‌شده در حساب شما یافت نشد.')
            elif action=='add': initial_total=str(sum(c.amount for c in chosen))
            elif action in ('excel','pdf'):
                if action=='excel':
                    from .export_headers import add_excel_header
                    data=add_excel_header(cheque_excel(chosen,formal_layout=True),'ماشین‌حساب')
                else:data=cheque_pdf(chosen,page_name='ماشین‌حساب')
                ctype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' if action=='excel' else 'application/pdf'
                response=HttpResponse(data,content_type=ctype);response['Content-Disposition']=f'attachment; filename="rascheck-cheques.{"xlsx" if action=="excel" else "pdf"}"';response['Cache-Control']='private, no-store';return response
            else: errors.append('عملیات معتبر نیست.')
    for c in page:
        c.received_jalali=to_jalali(c.received_date);c.due_jalali=to_jalali(c.due_date);c.is_selected=c.pk in selected
    response=render(request,'core/calculator.html',{'page_obj':page,'query':query,'errors':errors,'initial_total':initial_total})
    response['Cache-Control']='private, no-store';return response
