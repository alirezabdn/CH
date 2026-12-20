from urllib.parse import urlencode
from django.conf import settings
from django.contrib.auth import login, logout
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from .auth_service import normalize_phone, send_code, verify_code
from .sms_backend import sms_backend

SESSION_KEYS=('otp_phone','otp_stage','demo_code','otp_hash','otp_time','otp_attempts')

def clear_challenge_session(request):
    for key in SESSION_KEYS:request.session.pop(key,None)

def safe_next(request):
    target=request.POST.get('next') or request.GET.get('next') or reverse('home')
    return target if target.startswith('/') and not target.startswith('//') and url_has_allowed_host_and_scheme(target,allowed_hosts={request.get_host()},require_https=request.is_secure()) else reverse('home')

def client_ip(request):
    # REMOTE_ADDR only; X-Forwarded-For must never be trusted without a trusted proxy.
    return request.META.get('REMOTE_ADDR','')[:64]

@never_cache
@require_http_methods(['GET','POST'])
def login_view(request):
    target=safe_next(request)
    if request.user.is_authenticated:return redirect(target)
    error='';stage=request.session.get('otp_stage','phone')
    if stage not in ('phone','code'):stage='phone'
    backend=sms_backend()
    demo_enabled=bool(settings.DEBUG and settings.DEMO_OTP and getattr(backend,'demo',False) and getattr(backend,'available',False))
    service_available=bool(getattr(backend,'available',False))
    if request.method=='POST':
        action=request.POST.get('action')
        if action=='change':
            clear_challenge_session(request)
            return redirect(reverse('login')+'?'+urlencode({'next':target}))
        if action in ('send','resend'):
            phone=normalize_phone(request.POST.get('phone')) if action=='send' else normalize_phone(request.session.get('otp_phone'))
            if not phone:
                error='شماره موبایل معتبر ایرانی را وارد کنید.';stage='phone'
            else:
                result,demo_code=send_code(phone,client_ip(request))
                if result=='ok':
                    request.session['otp_phone']=phone;request.session['otp_stage']='code';stage='code'
                    if demo_enabled and demo_code:request.session['demo_code']=demo_code
                    else:request.session.pop('demo_code',None)
                elif result=='cooldown':error='برای دریافت مجدد کد، حداقل یک دقیقه صبر کنید.'
                elif result=='rate':error='تعداد درخواست‌ها بیش از حد مجاز است. لطفاً بعداً دوباره تلاش کنید.'
                else:error='ارسال کد پیامکی هنوز راه‌اندازی نشده یا در دسترس نیست. لطفاً بعداً تلاش کنید.'
        elif action=='verify':
            phone=normalize_phone(request.session.get('otp_phone'));stage='code' if phone else 'phone'
            if not phone:error='ابتدا شماره موبایل خود را وارد کنید.'
            else:
                result,user=verify_code(phone,request.POST.get('code',''),client_ip(request))
                if result=='ok':
                    login(request,user,backend='django.contrib.auth.backends.ModelBackend')
                    clear_challenge_session(request);request.session.set_expiry(30*24*60*60)
                    return redirect(target)
                error='تعداد تلاش‌ها بیش از حد مجاز است. لطفاً بعداً دوباره تلاش کنید.' if result=='rate' else 'کد نامعتبر، منقضی یا قبلاً استفاده شده است. کد را بررسی کنید یا کد جدید بگیرید.'
        else:error='درخواست معتبر نیست.'
    demo_code=request.session.get('demo_code') if demo_enabled and stage=='code' else None
    return render(request,'core/login.html',{'stage':stage,'error':error,'next':target,'demo_code':demo_code,'phone':request.session.get('otp_phone',''),'demo_enabled':demo_enabled,'service_available':service_available})

@never_cache
@require_POST
def logout_view(request):
    logout(request)
    return redirect('home')
