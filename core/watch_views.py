from datetime import timedelta
from urllib.parse import urlencode
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Sum, Q
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET
import jdatetime
from .forms import normalize
from .models import Cheque, IranianHoliday, HolidayCoverage

MONTHS=['فروردین','اردیبهشت','خرداد','تیر','مرداد','شهریور','مهر','آبان','آذر','دی','بهمن','اسفند']
WEEKDAYS=['شنبه','یکشنبه','دوشنبه','سه‌شنبه','چهارشنبه','پنجشنبه','جمعه']

def int_param(value,default,low,high):
    s=normalize(value)
    if not s.isascii() or not s.isdigit(): return default
    n=int(s);return n if low<=n<=high else default

def jalali_parts(value):
    try:
        parts=normalize(value).replace('-','/').split('/')
        if len(parts)!=3 or not all(p.isascii() and p.isdigit() for p in parts): return None
        y,m,d=map(int,parts)
        if not 1300<=y<=1500: return None
        return jdatetime.date(y,m,d)
    except (ValueError,TypeError): return None

def month_start(y,m): return jdatetime.date(y,m,1).togregorian()
def following_month(y,m):
    if m==12: return y+1,1
    return y,m+1

def url_for(chart,anchor,mode='month',selected=None,query='',page=None,chart_month=0,category='received'):
    params={'chart_year':chart,'year':anchor.year,'month':anchor.month,'anchor_day':anchor.day,'mode':mode}
    params.update(chart_month=chart_month, category=category)
    if selected:params['day']=selected.strftime('%Y/%m/%d')
    if query:params['q']=query
    if page:params['page']=page
    return '?'+urlencode(params)

def shifted(anchor, delta, mode):
    if mode=='week':
        d=anchor.togregorian()+timedelta(days=7*delta);j=jdatetime.date.fromgregorian(date=d)
        return j if 1300<=j.year<=1500 else anchor
    if mode=='year':
        y=anchor.year+delta
        return jdatetime.date(y,1,1) if 1300<=y<=1500 else anchor
    absolute=anchor.year*12+(anchor.month-1)+delta;y,m0=divmod(absolute,12)
    return jdatetime.date(y,m0+1,1) if 1300<=y<=1500 else anchor

def month_days(year,month):
    first=month_start(year,month);y,m=following_month(year,month);end=month_start(y,m)
    offset=(first.weekday()+2)%7
    n=(end-first).days
    return [None]*offset+[first+timedelta(days=i) for i in range(n)]+[None]*((7-(offset+n)%7)%7)

@login_required
@require_GET
def watch(request):
    today=timezone.localdate();today_j=jdatetime.date.fromgregorian(date=today)
    chart_year=int_param(request.GET.get('chart_year'),today_j.year,1300,1500)
    chart_month=int_param(request.GET.get('chart_month'),0,0,12)
    category=request.GET.get('category','received')
    if category not in ('received','other','self','own'): category='received'
    labels={'received':'چک‌های دریافتی','other':'چک‌های پرداختی به شخص / شرکت','self':'چک‌هایی که به خودم خرج کردم','own':'دسته چک خودم'}
    y=int_param(request.GET.get('year'),today_j.year,1300,1500)
    m=int_param(request.GET.get('month'),today_j.month,1,12)
    d=int_param(request.GET.get('anchor_day'),today_j.day if (y,m)==(today_j.year,today_j.month) else 1,1,31)
    try: anchor=jdatetime.date(y,m,d)
    except ValueError: anchor=jdatetime.date(y,m,1)
    mode=request.GET.get('mode','month');mode=mode if mode in ('month','week','year') else 'month'
    selected=jalali_parts(request.GET.get('day',''))
    query=request.GET.get('q','').strip()[:100]
    base=Cheque.objects.filter(deleted_at__isnull=True,owner=request.user,kind='received')
    chart_base=base
    if category=='received': chart_base=base.filter(receiving_source='other')
    elif category=='other': chart_base=base.filter(spending_destination='other')
    elif category=='self': chart_base=base.filter(spending_destination='self')
    elif category=='own': chart_base=base.filter(receiving_source='self')
    # The shared yearly axes use all received records, a superset of the selectable form categories.
    # This keeps the same data on the same height when switching categories or month.
    start_year=month_start(chart_year,1);end_year=month_start(chart_year+1,1)
    totals={f'{kind}_{i}':0 for i in range(1,13) for kind in ('count','amount')}
    yearly_totals={f'{kind}_{i}':0 for i in range(1,13) for kind in ('count','amount')}
    for received, amount in base.filter(received_date__gte=start_year,received_date__lt=end_year).values_list('received_date','amount').iterator(chunk_size=2000):
        month=jdatetime.date.fromgregorian(date=received).month
        yearly_totals[f'count_{month}']+=1;yearly_totals[f'amount_{month}']+=amount
    for received, amount in chart_base.filter(received_date__gte=start_year,received_date__lt=end_year).values_list('received_date','amount').iterator(chunk_size=2000):
        month=jdatetime.date.fromgregorian(date=received).month
        totals[f'count_{month}']+=1;totals[f'amount_{month}']+=amount
    visible_months=[chart_month] if chart_month else list(range(1,13))
    max_count_actual=max(totals[f'count_{i}'] for i in visible_months)
    max_amount_actual=max(totals[f'amount_{i}'] for i in visible_months)
    def nice_step(maximum):
        target=max(1,(maximum+3)//4);power=10**(len(str(target))-1)
        return next(multiplier*power for multiplier in (1,2,5,10) if multiplier*power>=target)
    count_step=nice_step(max(yearly_totals[f'count_{i}'] for i in range(1,13)))
    amount_step=nice_step(max(yearly_totals[f'amount_{i}'] for i in range(1,13)))
    max_count=count_step*4;max_amount=amount_step*4
    ticks=[{'y':225-i*45,'count':count_step*i,'amount':amount_step*i} for i in range(5)]
    points=[];chart=[]
    for i in visible_months:
        name=MONTHS[i-1]
        x=690 if chart_month else 1180-(i-1)*88;count=totals[f'count_{i}'];amount=totals[f'amount_{i}']
        bar_height=round(180*count/max_count,2);line_y=round(225-180*amount/max_amount,2)
        points.append(f'{x},{line_y}')
        chart.append({'name':name,'count':count,'amount':amount,'x':x,'bar_x':x-18,'bar_height':bar_height,'bar_y':225-bar_height,'line_y':line_y})
    # Calendar is keyed by cheque due date, not receipt date.
    if mode=='week':
        date=anchor.togregorian();start=date-timedelta(days=(date.weekday()+2)%7);end=start+timedelta(days=7);raw_months=[('هفته انتخاب‌شده',[start+timedelta(days=i) for i in range(7)])]
    elif mode=='year':
        start=month_start(anchor.year,1);end=month_start(anchor.year+1,1)
        raw_months=[(MONTHS[i-1],month_days(anchor.year,i)) for i in range(1,13)]
    else:
        start=month_start(anchor.year,anchor.month);ny,nm=following_month(anchor.year,anchor.month);end=month_start(ny,nm)
        raw_months=[(MONTHS[anchor.month-1],month_days(anchor.year,anchor.month))]
    grouped=base.filter(due_date__gte=start,due_date__lt=end).values('due_date').annotate(total=Count('id'),pending=Count('id',filter=Q(status='pending')))
    events={r['due_date']:r for r in grouped}
    # Calendar baseline is independent of cheque ownership and is never used to move due dates.
    holidays={h.date:h for h in IranianHoliday.objects.filter(date__gte=start,date__lt=end)}
    visible_years=sorted({jdatetime.date.fromgregorian(date=day).year for _,days in raw_months for day in days if day} | ({selected.year} if selected else set()))
    coverage={item.year:item for item in HolidayCoverage.objects.filter(year__in=visible_years)}
    missing_years=[year for year in visible_years if year not in coverage]
    sources=[coverage[year] for year in visible_years if year in coverage]
    selected_holiday=None
    selected_friday=False
    if selected:
        selected_date=selected.togregorian()
        selected_holiday=holidays.get(selected_date) or IranianHoliday.objects.filter(date=selected_date).first()
        selected_friday=selected_date.weekday()==4
    calendars=[]
    for title,days in raw_months:
        cells=[]
        for day in days:
            if day is None:cells.append(None);continue
            jalali=jdatetime.date.fromgregorian(date=day);event=events.get(day,{'total':0,'pending':0})
            holiday=holidays.get(day)
            style='late' if event['pending'] and day<today else ('near' if event['pending'] and 0<=(day-today).days<=3 else 'normal')
            cells.append({'number':jalali.day,'date':jalali.strftime('%Y/%m/%d'),'gregorian':day.strftime('%Y/%m/%d'),'friday':day.weekday()==4,'holiday':holiday,'today':day==today,'event':event,'style':style,'selected':selected==jalali,'url':url_for(chart_year,jalali,mode,jalali,query,chart_month=chart_month,category=category)})
        holiday_entries=[cell for cell in cells if cell and cell['holiday']]
        calendars.append({'title':title,'cells':cells,'holiday_entries':holiday_entries})
    filtered=base
    if selected: filtered=filtered.filter(due_date=selected.togregorian())
    if query:filtered=filtered.filter(Q(issuer__icontains=query)|Q(beneficiary__icontains=query)|Q(serial__icontains=query)|Q(sayad_id__icontains=normalize(query)))
    page=Paginator(filtered.order_by('-created_at','-pk'),10).get_page(request.GET.get('page'))
    for cheque in page:
        cheque.due_jalali=jdatetime.date.fromgregorian(date=cheque.due_date).strftime('%Y/%m/%d')
        cheque.received_jalali=jdatetime.date.fromgregorian(date=cheque.received_date).strftime('%Y/%m/%d') if cheque.received_date else '—'
    years=range(max(1300,min(chart_year,today_j.year)-5),min(1500,max(chart_year,today_j.year)+5)+1)
    category_links=[]
    for key,label in labels.items():
        category_links.append({'key':key,'label':label,'url':url_for(chart_year,anchor,mode,selected,query,chart_month=chart_month,category=key)})
    context={'ticks':ticks,'axis_count_max':max_count,'axis_amount_max':max_amount,'chart_month':chart_month,'category':category,'category_label':labels[category],'category_links':category_links,'report_month':chart_month or today_j.month,'chart_year':chart_year,'years':years,'cal_years':range(max(1300,min(anchor.year,today_j.year)-5),min(1500,max(anchor.year,today_j.year)+5)+1),'months':MONTHS,'chart':chart,'points':' '.join(points),'max_count':max_count_actual,'max_amount':max_amount_actual,'anchor':anchor,'anchor_month':MONTHS[anchor.month-1],'mode':mode,'calendars':calendars,'weekdays':WEEKDAYS,'missing_years':missing_years,'holiday_sources':sources,'selected_holiday':selected_holiday,'selected_friday':selected_friday,'selected':selected,'selected_text':selected.strftime('%Y/%m/%d') if selected else '', 'query':query,'page_obj':page,'prev_url':url_for(chart_year,shifted(anchor,-1,mode),mode,None,query,chart_month=chart_month,category=category),'next_url':url_for(chart_year,shifted(anchor,1,mode),mode,None,query,chart_month=chart_month,category=category),'today_url':url_for(chart_year,today_j,mode,None,query,chart_month=chart_month,category=category),'month_url':url_for(chart_year,anchor,'month',selected,query,chart_month=chart_month,category=category),'week_url':url_for(chart_year,anchor,'week',selected,query,chart_month=chart_month,category=category),'year_url':url_for(chart_year,anchor,'year',selected,query,chart_month=chart_month,category=category),'clear_day_url':url_for(chart_year,anchor,mode,None,query,chart_month=chart_month,category=category),'prev_page_url':url_for(chart_year,anchor,mode,selected,query,page.previous_page_number(),chart_month=chart_month,category=category) if page.has_previous() else None,'next_page_url':url_for(chart_year,anchor,mode,selected,query,page.next_page_number(),chart_month=chart_month,category=category) if page.has_next() else None}
    response=render(request,'core/watch.html',context);response['Cache-Control']='private, no-store';return response


@login_required
@require_GET
def watch_report(request):
    from django.http import Http404, HttpResponse
    from .calculator_views import cheque_excel, cheque_pdf
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Font
    import io
    today=jdatetime.date.fromgregorian(date=timezone.localdate())
    year=int_param(request.GET.get('report_year'),today.year,1300,1500)
    month=int_param(request.GET.get('report_month'),today.month,1,12)
    period=request.GET.get('period');fmt=request.GET.get('format')
    if period not in ('month','year') or fmt not in ('excel','pdf'): raise Http404
    start=month_start(year,month if period=='month' else 1)
    ny,nm=following_month(year,month) if period=='month' else (year+1,1)
    end=month_start(ny,nm)
    records=list(Cheque.objects.filter(deleted_at__isnull=True,owner=request.user,kind='received',due_date__gte=start,due_date__lt=end).order_by('due_date','pk'))
    label=(MONTHS[month-1]+' '+str(year)) if period=='month' else str(year)
    title='گزارش چک‌های دریافتی بر اساس سررسید '+label
    if fmt=='excel':
        wb=load_workbook(io.BytesIO(cheque_excel(records)));ws=wb.active
        ws.insert_rows(1,2);ws.cell(1,1,title);ws.cell(2,1,'بر اساس سررسید؛ اطلاعات ثبت‌شده کاربر، نه استعلام بانکی')
        ws.cell(1,1).font=Font(name='Tahoma',bold=True,size=12);ws.cell(1,1).alignment=Alignment(horizontal='right');ws.freeze_panes='C4'
        from copy import copy
        ws.cell(3,12,'شرح چک');ws.cell(3,12)._style=copy(ws.cell(3,11)._style);ws.column_dimensions['L'].width=45
        ws.auto_filter.ref=f'A3:L{3+len(records)}';ws.print_title_rows='3:3'
        for row,c in enumerate(records,4):
            cell=ws.cell(row,12,c.notes or '—');cell._style=copy(ws.cell(row,11)._style);cell.data_type='s';cell.number_format='@';cell.alignment=Alignment(horizontal='right',vertical='center',wrap_text=True)
        stream=io.BytesIO();wb.save(stream)
        from .export_headers import add_excel_header
        data=add_excel_header(stream.getvalue(),'دیده‌بان');ctype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';ext='xlsx'
    else:
        data=cheque_pdf(records,title=title,page_name='دیده‌بان');ctype='application/pdf';ext='pdf'
    response=HttpResponse(data,content_type=ctype);response['Content-Disposition']=f'attachment; filename="rascheck-due-{period}-{year}-{month:02d}.{ext}"';response['Cache-Control']='private, no-store';return response
