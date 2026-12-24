"""Shared local download timestamp and first rows for workbook exports."""
import io
import jdatetime
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils.cell import range_boundaries, get_column_letter, coordinate_from_string
from django.utils import timezone


def export_stamp():
    local=timezone.localtime(timezone.now())
    return (jdatetime.date.fromgregorian(date=local.date()).strftime('%Y/%m/%d'), local.strftime('%H:%M:%S'))


def add_excel_header(data, title, stamp=None):
    wb=load_workbook(io.BytesIO(data));ws=wb.active
    # Keep worksheet semantics (freeze and filters) after inserting the two rows.
    freeze=ws.freeze_panes;auto=ws.auto_filter.ref;print_titles=ws.print_title_rows
    # openpyxl moves cells but not row dimensions such as wrapped row heights.
    from copy import copy
    old_dims=[(idx,copy(dim)) for idx,dim in ws.row_dimensions.items() if isinstance(idx,int)]
    for idx,_ in old_dims:del ws.row_dimensions[idx]
    ws.insert_rows(1,2)
    for idx,dim in old_dims:
        dim.index=idx+2;ws.row_dimensions[idx+2]=dim
    if freeze:
        col,row=coordinate_from_string(freeze);ws.freeze_panes=f'{col}{row+2}'
    if auto:
        a,b,c,d=range_boundaries(auto)
        ws.auto_filter.ref=f'{get_column_letter(a)}{b+2}:{get_column_letter(c)}{d+2}'
    if print_titles:
        # Excel may expose absolute row references such as $1:$1.
        import re
        match=re.fullmatch(r'\$?(\d+):\$?(\d+)',print_titles)
        if match:ws.print_title_rows=f'1:{int(match.group(2))+2}'
    day,hour=stamp or export_stamp()
    ws.cell(1,1,title);ws.cell(2,1,'تاریخ دانلود: '+day);ws.cell(2,2,'ساعت دانلود: '+hour)
    border=Side(style='thin',color='8294A0')
    for row in (1,2):
        for cell in ws[row]:
            cell.alignment=Alignment(horizontal='center',vertical='center',wrap_text=True)
            cell.border=Border(left=border,right=border,top=border,bottom=border)
            cell.fill=PatternFill('solid',fgColor='E8F3FB' if row==2 else 'A6D4F4')
            cell.font=Font(name='Tahoma',bold=True,size=10)
    # Keep metadata visible even where the original first columns were narrow.
    for col in ('A','B'):
        current=ws.column_dimensions[col].width or 0
        ws.column_dimensions[col].width=max(current,25)
    ws.row_dimensions[1].height=24;ws.row_dimensions[2].height=24
    out=io.BytesIO();wb.save(out);return out.getvalue()
