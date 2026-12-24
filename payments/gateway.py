"""Sandbox-only adapter. Never fall back to real gateways."""
import re, uuid
from urllib.parse import urlparse
import requests
from django.conf import settings
from django.urls import reverse

BASE='https://sandbox.zarinpal.com'
class GatewayUnknown(Exception): pass
class ConfigurationError(Exception): pass

def config():
    if not getattr(settings,'RASCHECK_SANDBOX_PAYMENTS_ENABLED',False):raise ConfigurationError('درگاه آزمایشی غیرفعال است.')
    merchant=getattr(settings,'RASCHECK_SANDBOX_MERCHANT_ID','')
    try: uuid.UUID(merchant)
    except (TypeError,ValueError,AttributeError):raise ConfigurationError('شناسه آزمایشی معتبر تنظیم نشده است.')
    origin=getattr(settings,'RASCHECK_PAYMENT_CALLBACK_ORIGIN','')
    u=urlparse(origin)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.path not in ('','/') or u.query or u.fragment:
        raise ConfigurationError('نشانی بازگشت آزمایشی HTTPS معتبر تنظیم نشده است.')
    return merchant,origin.rstrip('/')+reverse('payments:callback')

def post(path,body):
    try:
        response=requests.post(BASE+path,json=body,timeout=(5,15),allow_redirects=False)
        response.raise_for_status()
        obj=response.json()
        if not isinstance(obj,dict):raise ValueError
        return obj
    except (requests.RequestException,ValueError,TypeError):raise GatewayUnknown('خطای ارتباط یا پاسخ نامشخص درگاه آزمایشی')

def create(amount,order_id):
    merchant,callback=config()
    result=post('/pg/v4/payment/request.json',{'merchant_id':merchant,'amount':amount,'currency':'IRR','description':'RasCheck sandbox payment','callback_url':callback,'metadata':{'order_id':str(order_id)}})
    data=result.get('data')
    if not isinstance(data,dict) or data.get('code')!=100:raise GatewayUnknown('نتیجه درخواست آزمایشی نامشخص است')
    a=data.get('authority')
    if not isinstance(a,str) or not re.fullmatch(r'S[A-Za-z0-9]{15,127}',a):raise GatewayUnknown('شناسه درگاه آزمایشی نامعتبر است')
    return a

def verify(authority,amount):
    merchant,_=config();result=post('/pg/v4/payment/verify.json',{'merchant_id':merchant,'amount':amount,'authority':authority})
    data=result.get('data')
    if isinstance(data,dict) and data.get('code') in (100,101):
        ref=data.get('ref_id')
        if not isinstance(ref,(str,int)) or isinstance(ref,bool) or not str(ref).isdigit() or len(str(ref))>100:raise GatewayUnknown('کد پیگیری معتبر نیست')
        return str(ref)
    raise GatewayUnknown('وضعیت پرداخت نیازمند بررسی است')

def inquire(authority):
    merchant,_=config();result=post('/pg/v4/payment/inquiry.json',{'merchant_id':merchant,'authority':authority})
    data=result.get('data')
    if not isinstance(data,dict) or data.get('code')!=100:raise GatewayUnknown('استعلام نامشخص')
    status=data.get('status')
    if status not in ('PAID','VERIFIED','IN_BANK','FAILED','REVERSED'):raise GatewayUnknown('وضعیت استعلام نامشخص')
    return status
