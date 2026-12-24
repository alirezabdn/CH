import hashlib,json,re,secrets,uuid
from datetime import timedelta
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse,HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET,require_POST,require_http_methods
from . import gateway,services
from .models import Order,Attempt,MobileToken
from .rate_limit import allow_create

def _serialize(order):
    attempts=order.attempts.all();a=attempts.first()
    url=gateway.BASE+'/pg/StartPay/'+a.authority if a and a.authority and a.state==Attempt.State.PENDING else None
    return {'id':str(order.pk),'state':order.state,'amount_rial':order.amount_rial,'currency':'IRR','sandbox':True,'created_at':order.created_at.isoformat(),'attempt':{'id':str(a.pk),'state':a.state,'payment_url':url,'ref_id':a.ref_id,'verified_at':a.verified_at.isoformat() if a.verified_at else None} if a else None}

@never_cache
@login_required
@require_http_methods(['GET','POST'])
def page(request):
    error=''
    if request.method=='POST':
        try:
            key=uuid.UUID(request.POST.get('key',''))
            if not allow_create(request.user,request):return HttpResponse('تعداد درخواست‌ها بیش از حد مجاز است.',status=429)
            order=services.create_order(request.user,key);return redirect('payments:order',pk=order.pk)
        except (ValueError,TypeError):error='درخواست معتبر نیست.'
        except gateway.ConfigurationError:error='درگاه آزمایشی در دسترس نیست.'
    return render(request,'payments/page.html',{'key':uuid.uuid4(),'error':error,'orders':Order.objects.filter(user=request.user)[:25]})

@never_cache
@login_required
@require_GET
def order_page(request,pk):
    order=get_object_or_404(Order,pk=pk,user=request.user);return render(request,'payments/order.html',{'order':order,'payment':_serialize(order)})

@never_cache
@login_required
@require_POST
def retry_check(request,pk):
    order=get_object_or_404(Order,pk=pk,user=request.user)
    attempt=order.attempts.first()
    if attempt:services.check_attempt(attempt.pk,inquiry_first=True)
    return redirect('payments:order',pk=order.pk)

@never_cache
@require_GET
def callback(request):
    # Public browser callback: no user session or CSRF dependency; do not trust Status or leak order details.
    authority=request.GET.get('Authority','');status=request.GET.get('Status','')
    if len(request.GET.getlist('Authority'))!=1 or not re.fullmatch(r'S[A-Za-z0-9]{15,127}',authority):return HttpResponse('درخواست آزمایشی معتبر نیست.',status=400)
    attempt=Attempt.objects.filter(authority=authority).first()
    if attempt and status=='OK':services.check_attempt(attempt.pk,inquiry_first=False)
    # A manipulated NOK must not finalize or cancel a payable order.
    return render(request,'payments/callback.html',{})

def body(request):
    if request.content_type!='application/json' or len(request.body)>4096:raise ValueError('invalid body')
    try:
        value=json.loads(request.body)
        if not isinstance(value,dict):raise ValueError
        return value
    except (UnicodeError,json.JSONDecodeError):raise ValueError

def bearer(request):
    header=request.headers.get('Authorization','')
    if not re.fullmatch(r'Bearer [A-Za-z0-9_-]{43}',header):return None
    digest=hashlib.sha256(header[7:].encode()).hexdigest()
    return MobileToken.objects.select_related('user').filter(token_hash=digest,expires_at__gt=timezone.now(),revoked_at__isnull=True,user__is_active=True).first()

def denied():return JsonResponse({'error':'unauthorized'},status=401)

@never_cache
@csrf_exempt
@require_POST
def api_send(request):
    if not request.is_secure():return JsonResponse({'error':'https_required'},status=400)
    from core.auth_service import normalize_phone,send_code
    from core.sms_backend import sms_backend
    try:data=body(request);phone=normalize_phone(data.get('phone'))
    except ValueError:return JsonResponse({'error':'invalid_request'},status=400)
    if not phone:return JsonResponse({'error':'invalid_request'},status=400)
    if getattr(sms_backend(),'demo',False):return JsonResponse({'error':'service_unavailable'},status=503)
    result,_=send_code(phone,request.META.get('REMOTE_ADDR','')[:64])
    if result!='ok':return JsonResponse({'error':'service_unavailable' if result=='unavailable' else 'rate_limited'},status=503 if result=='unavailable' else 429)
    return JsonResponse({'status':'sent'})

@never_cache
@csrf_exempt
@require_POST
def api_token(request):
    if not request.is_secure():return JsonResponse({'error':'https_required'},status=400)
    from core.auth_service import normalize_phone,verify_code
    from core.sms_backend import sms_backend
    try:data=body(request);phone=normalize_phone(data.get('phone'))
    except ValueError:return JsonResponse({'error':'invalid_request'},status=400)
    if not phone:return JsonResponse({'error':'invalid_request'},status=400)
    if getattr(sms_backend(),'demo',False):return JsonResponse({'error':'service_unavailable'},status=503)
    status,user=verify_code(phone,data.get('code',''),request.META.get('REMOTE_ADDR','')[:64])
    if status!='ok':return JsonResponse({'error':'invalid_credentials'},status=401)
    token=secrets.token_urlsafe(32);expires=timezone.now()+timedelta(hours=1)
    MobileToken.objects.create(user=user,token_hash=hashlib.sha256(token.encode()).hexdigest(),expires_at=expires)
    return JsonResponse({'access_token':token,'token_type':'Bearer','expires_at':expires.isoformat()})

@never_cache
@csrf_exempt
@require_POST
def api_logout(request):
    if not request.is_secure():return JsonResponse({'error':'https_required'},status=400)
    token=bearer(request)
    if not token:return denied()
    token.revoked_at=timezone.now();token.save(update_fields=['revoked_at']);return JsonResponse({'status':'revoked'})

@never_cache
@csrf_exempt
@require_POST
def api_create(request):
    if not request.is_secure():return JsonResponse({'error':'https_required'},status=400)
    token=bearer(request)
    if not token:return denied()
    try:
        data=body(request)
        if data!={'product':'sandbox_test'}:raise ValueError
        key=uuid.UUID(request.headers.get('Idempotency-Key',''))
    except (ValueError,TypeError):return JsonResponse({'error':'invalid_request'},status=400)
    if not allow_create(token.user,request):return JsonResponse({'error':'rate_limited'},status=429)
    try:order=services.create_order(token.user,key)
    except gateway.ConfigurationError:return JsonResponse({'error':'sandbox_unavailable'},status=503)
    return JsonResponse(_serialize(order),status=200)

@never_cache
@require_GET
def api_order(request,pk):
    if not request.is_secure():return JsonResponse({'error':'https_required'},status=400)
    token=bearer(request)
    if not token:return denied()
    order=get_object_or_404(Order,pk=pk,user=token.user)
    return JsonResponse(_serialize(order))

@never_cache
@require_GET
def api_history(request):
    if not request.is_secure():return JsonResponse({'error':'https_required'},status=400)
    token=bearer(request)
    if not token:return denied()
    return JsonResponse({'orders':[_serialize(o) for o in Order.objects.filter(user=token.user)[:50]]})

@never_cache
@csrf_exempt
@require_POST
def api_reconcile(request,pk):
    if not request.is_secure():return JsonResponse({'error':'https_required'},status=400)
    token=bearer(request)
    if not token:return denied()
    order=get_object_or_404(Order,pk=pk,user=token.user);attempt=order.attempts.first()
    if attempt:services.check_attempt(attempt.pk,inquiry_first=True)
    order.refresh_from_db();return JsonResponse(_serialize(order))
