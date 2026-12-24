"""Read-only exports of the filtered cheque-book, without page-size truncation."""
import io
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, PatternFill, Side
from openpyxl.utils import get_column_letter
from django.utils import timezone
from .calculator_views import _excel_display_width, cheque_pdf
from .ras_views import to_jalali
from .export_headers import add_excel_header

HEADERS=['ردیف','شناسه چک','تاریخ دریافت','تاریخ سررسید','مانده تا سررسید','از کی گرفتی','به کی می‌خوای خرجش کنی','شماره سریال','شناسه صیادی','مبلغ (تومان)','بانک','شرح چک','وضعیت ثبت','وضعیت سررسید','وضعیت پیگیری ثبت','وضعیت پیگیری سررسید']


def row_for(c,index,today):
    days=(c.due_date-today).days
    remaining=f'{days} روز' if days>0 else ('امروز' if days==0 else f'{abs(days)} روز گذشته')
    reg='ثبت شده · اعلام شما' if c.registered_checked else 'ثبت نشده / بررسی نشده'
    due='پاس شده' if c.status=='paid' else ('پاس نشده · اعلام شما' if c.unpaid_reported else c.get_status_display())
    reg_follow='ثبت شده' if c.registered_checked else (c.get_registration_followup_choice_display() if c.registration_followup_choice else 'انتخاب نشده')
    due_follow=(c.get_followup_choice_display() if c.followup_choice else 'انتخاب نشده') if c.unpaid_reported and c.status=='pending' else 'پس از اعلام پاس‌نشدن'
    amount=c.amount if c.amount<=999_999_999_999_999 else str(c.amount)
    return [index,str(c.pk),to_jalali(c.received_date) or '—',to_jalali(c.due_date),remaining,c.issuer,c.beneficiary,c.serial,c.sayad_id,amount,c.bank,c.notes or '—',reg,due,reg_follow,due_follow]


def dashboard_excel(records):
    wb=Workbook();ws=wb.active;ws.title='دفتر چک';ws.sheet_view.rightToLeft=True
    ws.append(HEADERS)
    edge=Side(style='thin',color='8294A0');frame=Border(left=edge,right=edge,top=edge,bottom=edge)
    heading=PatternFill('solid',fgColor='A6D4F4');stripe=PatternFill('solid',fgColor='F0F7FC')
    align=Alignment(horizontal='center',vertical='center',wrap_text=True)
    today=timezone.localdate()
    for index,c in enumerate(records,1):
        ws.append(row_for(c,index,today))
        for cell in ws[ws.max_row]:
            if isinstance(cell.value,str):cell.data_type='s'
    last=ws.max_row
    for row in ws.iter_rows(min_row=1,max_row=last,min_col=1,max_col=len(HEADERS)):
        for cell in row:
            cell.border=frame;cell.alignment=align
            if cell.row==1:cell.fill=heading
            elif cell.row%2==1:cell.fill=stripe
    # A separate summary box, not part of the filterable records table.
    total_row=last+2;total=sum(c.amount for c in records)
    ws.cell(total_row,9,'جمع مبالغ (تومان)')
    amount=ws.cell(total_row,10,total if total<=999_999_999_999_999 else str(total))
    if isinstance(amount.value,str):amount.data_type='s'
    for col in (9,10):
        cell=ws.cell(total_row,col);cell.border=frame;cell.alignment=align;cell.fill=heading if col==9 else stripe
    for col in range(1,len(HEADERS)+1):
        width=max((_excel_display_width(ws.cell(row,col).value) for row in list(range(1,last+1))+[total_row]),default=0)
        ws.column_dimensions[get_column_letter(col)].width=min(255,max(8,width+3))
    for row in range(1,last+1):
        lines=1
        for col in range(1,len(HEADERS)+1):
            width=max(1,ws.column_dimensions[get_column_letter(col)].width-3)
            lines=max(lines,sum(max(1,int((_excel_display_width(part)+width-1)//width)) for part in str(ws.cell(row,col).value or '').split('\n')))
        if lines>1:ws.row_dimensions[row].height=min(409,15*lines)
    ws.auto_filter.ref=f'A1:P{last}';ws.freeze_panes='A2';ws.print_title_rows='1:1'
    ws.sheet_properties.pageSetUpPr.fitToPage=True;ws.page_setup.fitToWidth=1;ws.page_setup.fitToHeight=0;ws.page_setup.orientation='landscape'
    out=io.BytesIO();wb.save(out)
    return add_excel_header(out.getvalue(),'دفتر چک')


def dashboard_pdf(records):
    return cheque_pdf(records,page_name='دفتر چک',dashboard=True)
