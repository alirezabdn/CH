import json
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET

SERVICES = [
 {'title':'دفترچه','description':'نمایش خلاصه و یکپارچه وضعیت چک‌ها، شامل چک‌های پیش‌رو، مبالغ دریافتی و پرداختی و اطلاعات مهم مالی به صورت سریع و قابل فهم.','image':'dar_yek_neghah.png','route':'panel'},
 {'title':'راس‌گیری چک','description':'محاسبه میانگین موزون مدت چک‌ها از تاریخ دریافت تا سررسید، همراه با امکان دریافت رسید.','image':'Ras_ghiri.png','route':'rasgiri'},
 {'title':'ثبت چک','description':'امکان وارد کردن اطلاعات چک‌های صیادی شامل نام پرداخت‌کننده، نام دریافت‌کننده و جزئیات مربوط به چک.','image':'sabt_check.png','route':'cheque_create','edit':True},
 {'title':'دیده‌بان','description':'مشاهده و پایش وضعیت چک‌ها، آگاهی به‌موقع از سررسیدها و بررسی نمودار مبالغ دریافتی و پرداختی در هر ماه.','image':'Calculator.png','route':'watch'},
 {'title':'ماشین حساب','description':'ماشین‌حساب استاندارد و محاسبه مجموع چک‌های انتخاب‌شده، همراه با دریافت گزارش Excel و PDF.','image':'Calculator.png','route':'calculator'},
 {'title':'لیست سیاه','description':'مدیریت فهرست شخصی افراد بدحساب برای شناخت بهتر سوابق و کاهش ریسک در معاملات بعدی.','image':'Blacklist.png','route':'blacklist'},
]
SPECIAL = [
 {'title':'پیگیری چک پاس‌نشده (پیامکی)','description':'پس از اعلام پاس‌نشدن چک، پیش‌نویس پیامک برای پیگیری بسازید؛ ارسال واقعی هنوز فعال نیست.','image':'SMS.png','route':'followup_sms'},
 {'title':'پیگیری چک پاس‌نشده (تلفنی)','description':'پس از اعلام پاس‌نشدن چک، پیش‌نویس پیگیری تلفنی بسازید؛ تماس واقعی هنوز فعال نیست.','image':'Telephone.png','route':'followup_call'},
]
def context():
 return {'services':SERVICES, 'special':SPECIAL}
def home(request):
 data = context()
 data['sandbox_payment_enabled'] = settings.RASCHECK_SANDBOX_PAYMENTS_ENABLED
 if request.user.is_authenticated:
  from .reminders import home_reminders, home_self_reminders, registration_reminders, due_reminders
  data['home_reminders'] = home_reminders(request.user, request.GET.get('reminder'))
  data['home_self_reminders'] = home_self_reminders(request.user)
  data['due_reminders'] = due_reminders(request.user)
  data['due_open'] = request.GET.get('reminder','')
  data['registration_reminders'] = registration_reminders(request.user)
  data['registration_open'] = request.GET.get('registration','')
  from django.utils import timezone
  data['today_local'] = timezone.localdate()
 return render(request, 'core/home.html', data)
def about(request): return render(request, 'core/about.html')
@login_required
@require_GET
def coming_soon(request, title): return render(request, 'core/soon.html', {'title':title})
def manifest(request):
 return JsonResponse({'name':'راس‌چک | مدیریت چک','short_name':'راس‌چک','lang':'fa','dir':'rtl','start_url':'/','scope':'/','display':'standalone','background_color':'#f4f8fd','theme_color':'#3278c9','icons':[{'src':'/static/images/icon-192.png','sizes':'192x192','type':'image/png'},{'src':'/static/images/icon-512.png','sizes':'512x512','type':'image/png','purpose':'any maskable'}]}, content_type='application/manifest+json')
def serviceworker(request):
 response = HttpResponse((settings.BASE_DIR/'static/js/serviceworker.js').read_text(encoding='utf-8'), content_type='application/javascript')
 response['Service-Worker-Allowed'] = '/'
 return response
