import io, re
from decimal import Decimal, ROUND_HALF_UP
import jdatetime
from bidi.algorithm import get_display
import arabic_reshaper
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.colors import HexColor
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.urls import reverse
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from .forms import normalize
from .models import Cheque, RasCalculation
MAX_ROWS=100
MAX_AMOUNT=9_000_000_000_000_000

def empty_row(): return {'received':'','due':'','amount':'','bank':'','source':''}
def posted_rows(request):
    rec=request.POST.getlist('received'); due=request.POST.getlist('due'); amounts=request.POST.getlist('amount'); sources=request.POST.getlist('source'); banks=request.POST.getlist('bank')
    # Compatibility for drafts and older forms that predate the optional bank column.
    if not banks: banks=['']*len(rec)
    if max(map(len,[rec,due,amounts,sources,banks]),default=0)>MAX_ROWS: raise ValueError('حداکثر ۱۰۰ ردیف مجاز است.')
    if not len(rec)==len(due)==len(amounts)==len(sources)==len(banks): raise ValueError('اطلاعات جدول ناقص است.')
    if any(len(v)>limit for values,limit in [(rec,20),(due,20),(amounts,30),(sources,20),(banks,100)] for v in values): raise ValueError('یکی از ورودی‌ها بیش از حد طولانی است.')
    return [{'received':r, 'due':d, 'amount':a, 'bank':b.strip(), 'source':s} for r,d,a,b,s in zip(rec,due,amounts,banks,sources)] or [empty_row()]

def jalali_date(value):
    pieces=normalize(value).replace('-','/').split('/')
    if len(pieces)!=3 or not all(re.fullmatch('[0-9]+',i) for i in pieces): raise ValueError
    year,month,day=map(int,pieces)
    if not 1300<=year<=1500: raise ValueError
    return jdatetime.date(year,month,day).togregorian()

def calculate(rows):
    valid=[];errors=[]
    for index,row in enumerate(rows,1):
        if not any(str(row.get(k,'')).strip() for k in ('received','due','amount','bank')): continue
        try:
            rd=jalali_date(row['received']);dd=jalali_date(row['due'])
            amount=normalize(row['amount']).replace(',','').replace('٬','').replace(' ','')
            if not re.fullmatch('[0-9]+',amount) or not 0<int(amount)<=MAX_AMOUNT: raise ValueError
            valid.append({'received':row['received'], 'due':row['due'],'amount':int(amount),'days':(dd-rd).days,'bank':row.get('bank','')})
        except (ValueError,KeyError,TypeError): errors.append(f'ردیف {index}: تاریخ شمسی و مبلغ مثبت معتبر وارد کنید.')
    if errors: return None,errors
    if not valid: return None,['حداقل یک ردیف کامل با مبلغ و دو تاریخ معتبر وارد کنید.']
    total=sum(r['amount'] for r in valid)
    weighted=sum(r['amount']*r['days'] for r in valid)
    days=(Decimal(weighted)/Decimal(total)).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
    return {'rows':valid,'total':total,'days':days},[]

def to_jalali(date): return jdatetime.date.fromgregorian(date=date).strftime('%Y/%m/%d') if date else ''
def fa(value): return str(value).translate(str.maketrans('0123456789.,','۰۱۲۳۴۵۶۷۸۹٫٬'))
def visual(text): return get_display(arabic_reshaper.reshape(str(text)))

def ensure_pdf_font():
    if 'Vazirmatn' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont('Vazirmatn',str(settings.BASE_DIR/'static/fonts/Vazirmatn-Regular.ttf')))

def pdf_wrap(text, width, size=9):
    """Wrap by rendered width, including long unbroken user-controlled text."""
    lines=[]
    for paragraph in str(text or '—').splitlines() or ['—']:
        current=''
        for char in paragraph:
            candidate=current+char
            if current and pdfmetrics.stringWidth(visual(candidate),'Vazirmatn',size)>width:
                lines.append(current.rstrip());current=char.lstrip()
            else:current=candidate
        lines.append(current or ' ')
    return lines

def pdf_receipt(result):
    from .export_headers import export_stamp
    day,hour=export_stamp()
    ensure_pdf_font();stream=io.BytesIO();p=canvas.Canvas(stream,pagesize=landscape(A4));w,h=landscape(A4)
    p.setTitle('RasCheck - weighted cheque duration')
    ink=HexColor('#243442');line=HexColor('#8294A0');heading=HexColor('#A6D4F4');stripe=HexColor('#F0F7FC')
    left=36;right_edge=w-36;usable=right_edge-left
    widths=[44,110,110,75,158,usable-497]
    edges=[];x=right_edge
    for width in widths:edges.append(x);x-=width
    def centered(x,y,text,size=9):
        p.setFillColor(ink);p.setFont('Vazirmatn',size);p.drawCentredString(x,y,visual(str(text)))
    def rect(x,y,width,height,fill):
        p.setFillColor(fill);p.setStrokeColor(line);p.setLineWidth(.55);p.rect(x,y,width,height,fill=1,stroke=1)
    def header():
        centered((left+right_edge)/2,h-29,'سیستم رأس‌گیری',13)
        centered((left+right_edge)/2,h-48,'تاریخ دانلود: '+fa(day)+'    ساعت دانلود: '+fa(hour),9)
    def columns():
        top=h-72;height=30
        for edge,width,label in zip(edges,widths,['ردیف','تاریخ دریافت','تاریخ سررسید','مدت (روز)','مبلغ (تومان)','نام بانک']):
            rect(edge-width,top-height,width,height,heading);centered(edge-width/2,top-20,label,9)
        return top-height
    def footer():
        centered((left+right_edge)/2,19,'راس‌چک  |  صفحه '+fa(p.getPageNumber()),8)
    def next_page():
        footer();p.showPage();header();return columns()
    header();y=columns()
    for index,row in enumerate(result['rows'],1):
        values=[fa(index),fa(row['received']),fa(row['due']),fa(row['days']),fa(f"{row['amount']:,}"),row.get('bank','') or '—']
        wrapped=[pdf_wrap(value,width-12,9) for value,width in zip(values,widths)]
        row_h=max(28,14*max(len(parts) for parts in wrapped)+10)
        if y-row_h<72:y=next_page()
        fill=stripe if index%2==0 else HexColor('#FFFFFF')
        for edge,width,parts in zip(edges,widths,wrapped):
            rect(edge-width,y-row_h,width,row_h,fill)
            text_height=14*len(parts)
            baseline=y-(row_h-text_height)/2-11
            for i,part in enumerate(parts):centered(edge-width/2,baseline-i*14,part)
        y-=row_h
    # Separate, bordered result table after a visible gap, as in the workbook.
    if y<145:y=next_page()
    y-=18;summary_width=300;label_width=150;cell_h=30
    for label,value in [('جمع مبالغ (تومان)',fa(f"{result['total']:,}")),('میانگین موزون مدت',fa(result['days'])+' روز')]:
        rect(right_edge-label_width,y-cell_h,label_width,cell_h,heading);centered(right_edge-label_width/2,y-20,label,9)
        rect(right_edge-summary_width,y-cell_h,summary_width-label_width,cell_h,stripe);centered(right_edge-label_width-(summary_width-label_width)/2,y-20,value,9)
        y-=cell_h
    footer();p.showPage();p.save();return stream.getvalue()

@login_required
@require_http_methods(['GET','POST'])
def rasgiri(request):
    rows=request.session.get('ras_draft') or [empty_row() for _ in range(3)]
    result=None;errors=[];query='';page_number=1
    if request.method=='POST':
        try:
            rows=posted_rows(request);action=request.POST.get('action','')
        except ValueError as exc:
            errors=[str(exc)];action='invalid'
        query=request.POST.get('q','').strip()[:100]
        page_number=request.POST.get('page','1')
        if action=='addrow':
            if len(rows)<MAX_ROWS: rows.append(empty_row())
            else: errors.append('حداکثر ۱۰۰ ردیف مجاز است.')
        elif action.startswith('remove:'):
            try:
                i=int(action.split(':')[1]);assert 0<=i<len(rows);rows.pop(i)
            except (ValueError,AssertionError,IndexError): errors.append('ردیف انتخاب‌شده معتبر نیست.')
            if not rows: rows=[empty_row()]
        elif action=='reset': rows=[empty_row() for _ in range(3)];request.session.pop('ras_draft',None)
        elif action=='import':
            selected=request.POST.getlist('selected')
            if len(selected)>MAX_ROWS: errors.append('حداکثر ۱۰۰ چک مجاز است.')
            else:
                ids={int(i) for i in selected if i.isascii() and i.isdigit() and len(i)<18}
                existing={r['source'] for r in rows if r['source']}
                objects=list(Cheque.objects.filter(deleted_at__isnull=True,owner=request.user,pk__in=ids).order_by('-created_at','-pk'))
                if not ids: errors.append('ابتدا حداقل یک چک را انتخاب کنید.')
                elif len(objects)!=len(ids): errors.append('برخی چک‌های انتخاب‌شده در حساب شما یافت نشدند.')
                if objects: rows=[row for row in rows if any(row.get(k) for k in ('received','due','amount','bank','source'))]
                for cheque in objects:
                    if str(cheque.pk) not in existing:
                        if len(rows)>=MAX_ROWS: errors.append('حداکثر ۱۰۰ ردیف مجاز است.');break
                        rows.append({'received':to_jalali(cheque.received_date),'due':to_jalali(cheque.due_date),'amount':str(cheque.amount),'bank':cheque.bank or '', 'source':str(cheque.pk)})
                        existing.add(str(cheque.pk))
        elif action in ('calc','preview','download','save'):
            request.session['ras_draft']=rows
            result,errors=calculate(rows)
            if result and action=='download':
                response=HttpResponse(pdf_receipt(result),content_type='application/pdf')
                response['Content-Disposition']='attachment; filename="rascheck-receipt.pdf"';response['Cache-Control']='private, no-store';return response
            if result and action=='preview':
                request.session['ras_draft']=rows
                response=render(request,'core/ras_preview.html',{'result':result});response['Cache-Control']='private, no-store';return response
            if result and action=='save':
                if result['total']>9_000_000_000_000_000_000: errors.append('جمع مبالغ از سقف ذخیره‌سازی بیشتر است.')
                else:
                    RasCalculation.objects.create(owner=request.user,rows=result['rows'],result_days=result['days'],total_amount=result['total']);messages.success(request,'محاسبه در سابقه شما ذخیره شد.')
        if action not in ('reset','invalid'): request.session['ras_draft']=rows
    # Per-row calculated duration is display-only; the server recalculates on every submission.
    for row in rows:
        try: row['duration']=(jalali_date(row['due'])-jalali_date(row['received'])).days
        except (ValueError,TypeError,KeyError): row['duration']=None
    records=Cheque.objects.none();history=[]
    if request.user.is_authenticated:
        records=Cheque.objects.filter(deleted_at__isnull=True,owner=request.user)
        if query: records=records.filter(Q(issuer__icontains=query)|Q(beneficiary__icontains=query)|Q(serial__icontains=query)|Q(sayad_id__icontains=normalize(query)))
        history=list(RasCalculation.objects.filter(owner=request.user)[:5])
        for item in history:
            local=timezone.localtime(item.created_at)
            item.created_jalali=jdatetime.datetime.fromgregorian(datetime=local).strftime('%Y/%m/%d %H:%M')
    page=Paginator(records.order_by('-created_at','-pk'),10).get_page(page_number)
    for c in page: c.received_jalali=to_jalali(c.received_date);c.due_jalali=to_jalali(c.due_date)
    response=render(request,'core/rasgiri.html',{'rows':rows,'result':result,'errors':errors,'page_obj':page,'query':query,'history':history,'max_rows':MAX_ROWS})
    response['Cache-Control']='private, no-store'
    return response
