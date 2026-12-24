import hashlib,json,uuid
from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase,TransactionTestCase,override_settings
from django.urls import reverse
from django.utils import timezone
from .models import Order,Attempt,MobileToken
from . import gateway,services

@override_settings(RASCHECK_SANDBOX_PAYMENTS_ENABLED=True,RASCHECK_SANDBOX_MERCHANT_ID='123e4567-e89b-42d3-a456-426614174000',RASCHECK_PAYMENT_CALLBACK_ORIGIN='https://example.test')
class PaymentTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='09121234567');self.other=get_user_model().objects.create_user(username='09121234568')
        self.key=uuid.uuid4();self.authority='S'+'a'*35
    @patch('payments.gateway.create')
    def test_creation_idempotent_and_price_server_only(self,create):
        create.return_value=self.authority
        a=services.create_order(self.user,self.key);b=services.create_order(self.user,self.key)
        self.assertEqual(a.pk,b.pk);self.assertEqual(a.amount_rial,20_000_000);self.assertEqual(a.attempts.count(),1);create.assert_called_once()
    @patch('payments.gateway.create',side_effect=gateway.GatewayUnknown())
    def test_unknown_creation_never_retries_or_fakes_authority(self,create):
        a=services.create_order(self.user,self.key);services.create_order(self.user,self.key)
        self.assertEqual(a.attempts.first().state,'unknown');self.assertIsNone(a.attempts.first().authority);create.assert_called_once()
    @patch('payments.gateway.verify',return_value='1234')
    @patch('payments.gateway.create')
    def test_callback_verified_once(self,create,verify):
        create.return_value=self.authority;order=services.create_order(self.user,self.key);a=order.attempts.first()
        for _ in range(2):self.client.get(reverse('payments:callback'),{'Authority':self.authority,'Status':'OK'})
        a.refresh_from_db();order.refresh_from_db();self.assertEqual(a.state,'verified');self.assertEqual(order.state,'paid');verify.assert_called_once_with(self.authority,20_000_000)
    @patch('payments.gateway.verify')
    @patch('payments.gateway.create')
    def test_nok_is_not_trusted_and_cannot_close_order(self,create,verify):
        create.return_value=self.authority;o=services.create_order(self.user,self.key)
        self.client.get(reverse('payments:callback'),{'Authority':self.authority,'Status':'NOK'});o.refresh_from_db();self.assertEqual(o.state,'pending');self.assertEqual(o.attempts.first().state,'pending');verify.assert_not_called()
    @patch('payments.gateway.verify',side_effect=gateway.GatewayUnknown())
    @patch('payments.gateway.create')
    def test_verify_timeout_is_unknown(self,create,verify):
        create.return_value=self.authority;o=services.create_order(self.user,self.key);a=o.attempts.first();services.check_attempt(a.pk,inquiry_first=False);a.refresh_from_db();self.assertEqual(a.state,'unknown');self.assertEqual(Order.objects.get(pk=o.pk).state,'pending')
    @patch('payments.gateway.verify',return_value='778899')
    @patch('payments.gateway.inquire',return_value='VERIFIED')
    @patch('payments.gateway.create')
    def test_reconcile_recovers(self,create,inquire,verify):
        create.return_value=self.authority;o=services.create_order(self.user,self.key);a=o.attempts.first();services.check_attempt(a.pk);a.refresh_from_db();self.assertEqual(a.state,'verified')
    @patch('payments.gateway.verify',side_effect=['111','222'])
    def test_two_verified_attempts_second_is_extra(self,verify):
        o=Order.objects.create(user=self.user,idempotency_key=self.key,amount_rial=20_000_000)
        a=Attempt.objects.create(order=o,authority=self.authority,state='pending');services.check_attempt(a.pk,inquiry_first=False)
        b=Attempt.objects.create(order=o,authority='S'+'b'*35,state='pending');services.check_attempt(b.pk,inquiry_first=False)
        o.refresh_from_db();b.refresh_from_db();self.assertEqual(o.state,'review');self.assertEqual(b.state,'extra')
    def test_manual_review_requesting_stale(self):
        o=Order.objects.create(user=self.user,idempotency_key=self.key,amount_rial=20_000_000)
        a=Attempt.objects.create(order=o,state='requesting',lease=uuid.uuid4(),leased_until=timezone.now()-timedelta(seconds=1))
        services.recover_stale_requests();a.refresh_from_db();self.assertEqual(a.state,'unknown');self.assertEqual(a.failure_code,'request_unknown')
    def token(self,user):
        raw='a'*43;MobileToken.objects.create(user=user,token_hash=hashlib.sha256(raw.encode()).hexdigest(),expires_at=timezone.now()+timedelta(hours=1));return {'HTTP_AUTHORIZATION':'Bearer '+raw,'secure':True}
    @patch('payments.gateway.create')
    def test_api_rejects_user_amount(self,create):
        header=self.token(self.user);header['HTTP_IDEMPOTENCY_KEY']=str(self.key)
        response=self.client.post(reverse('payments:api_create'),data=json.dumps({'product':'sandbox_test','amount':1}),content_type='application/json',**header)
        self.assertEqual(response.status_code,400);create.assert_not_called()
    def test_api_owner_isolation(self):
        o=Order.objects.create(user=self.other,idempotency_key=self.key,amount_rial=20_000_000);h=self.token(self.user)
        self.assertEqual(self.client.get(reverse('payments:api_order',args=[o.pk]),**h).status_code,404)
    def test_http_token_is_rejected(self):
        self.assertEqual(self.client.get(reverse('payments:api_history')).status_code,400)
    @override_settings(RASCHECK_SANDBOX_PAYMENTS_ENABLED=False)
    @patch('payments.gateway.create')
    def test_disabled_no_order_no_network(self,create):
        with self.assertRaises(gateway.ConfigurationError):services.create_order(self.user,self.key)
        self.assertEqual(Order.objects.count(),0);create.assert_not_called()
    @patch('payments.gateway.create')
    def test_web_visible_to_all_authenticated_users(self,create):
        create.return_value=self.authority;self.client.force_login(self.user)
        r=self.client.post(reverse('payments:page'),{'key':str(self.key)});self.assertEqual(r.status_code,302)
        self.assertContains(self.client.get(r.url),'هیچ پرداخت واقعی')
    def test_expired_or_revoked_token_cannot_read(self):
        header=self.token(self.user);record=MobileToken.objects.get(user=self.user);record.expires_at=timezone.now()-timedelta(seconds=1);record.save()
        self.assertEqual(self.client.get(reverse('payments:api_history'),**header).status_code,401)
    def test_bad_authority_does_not_call_provider(self):
        with patch('payments.services.check_attempt') as verify:
            self.assertEqual(self.client.get(reverse('payments:callback'),{'Authority':'A'+'x'*35,'Status':'OK'}).status_code,400);verify.assert_not_called()
    @patch('payments.gateway.requests.post')
    def test_gateway_request_is_pinned_to_sandbox_irr(self,post):
        post.return_value.json.return_value={'data':{'code':100,'authority':self.authority},'errors':[]}
        post.return_value.raise_for_status.return_value=None
        self.assertEqual(gateway.create(20_000_000,uuid.uuid4()),self.authority)
        args,kwargs=post.call_args;self.assertEqual(args[0],'https://sandbox.zarinpal.com/pg/v4/payment/request.json');self.assertEqual(kwargs['json']['currency'],'IRR');self.assertFalse(kwargs['allow_redirects'])
    @patch('payments.gateway.requests.post')
    def test_verify_101_accepted_only_with_ref_id(self,post):
        post.return_value.raise_for_status.return_value=None;post.return_value.json.return_value={'data':{'code':101,'ref_id':789}}
        self.assertEqual(gateway.verify(self.authority,20_000_000),'789')
        post.return_value.json.return_value={'data':{'code':101}}
        with self.assertRaises(gateway.GatewayUnknown):gateway.verify(self.authority,20_000_000)
    @patch('payments.gateway.inquire',return_value='FAILED')
    @patch('payments.gateway.create')
    def test_provider_confirmed_failure_updates_order(self,create,inquire):
        create.return_value=self.authority;o=services.create_order(self.user,self.key);a=o.attempts.first();services.check_attempt(a.pk);a.refresh_from_db();o.refresh_from_db();self.assertEqual(a.state,'failed');self.assertEqual(o.state,'failed')
    @patch('core.sms_backend.sms_backend')
    @patch('core.auth_service.verify_code')
    def test_token_issue_and_revoke(self,verify,sms):
        sms.return_value.demo=False;verify.return_value=('ok',self.user)
        payload={'phone':self.user.username,'code':'123456'}
        response=self.client.post(reverse('payments:api_token'),json.dumps(payload),content_type='application/json',secure=True)
        self.assertEqual(response.status_code,200);raw=response.json()['access_token'];self.assertNotIn(raw,MobileToken.objects.get().token_hash)
        auth={'HTTP_AUTHORIZATION':'Bearer '+raw,'secure':True};self.assertEqual(self.client.get(reverse('payments:api_history'),**auth).status_code,200)
        self.assertEqual(self.client.post(reverse('payments:api_logout'),**auth).status_code,200);self.assertEqual(self.client.get(reverse('payments:api_history'),**auth).status_code,401)
    @patch('payments.gateway.requests.post')
    def test_gateway_never_trusts_bad_or_non_sandbox_authority(self,post):
        post.return_value.raise_for_status.return_value=None;post.return_value.json.return_value={'data':{'code':100,'authority':'A'+'x'*35}}
        with self.assertRaises(gateway.GatewayUnknown):gateway.create(20_000_000,uuid.uuid4())
    def test_duplicate_callback_parameter_rejected(self):
        response=self.client.get(reverse('payments:callback')+'?Authority='+self.authority+'&Authority='+self.authority+'&Status=OK')
        self.assertEqual(response.status_code,400)

@override_settings(RASCHECK_SANDBOX_PAYMENTS_ENABLED=True,RASCHECK_SANDBOX_MERCHANT_ID='123e4567-e89b-42d3-a456-426614174000',RASCHECK_PAYMENT_CALLBACK_ORIGIN='https://example.test')
class ConcurrentTests(TransactionTestCase):
    reset_sequences=True
    def setUp(self):self.user=get_user_model().objects.create_user(username='09121111111')
    def test_two_creates_same_key_during_slow_network_one_request(self):
        from threading import Event,Thread
        from django.db import close_old_connections,connections
        key=uuid.uuid4();started=Event();finish=Event();results=[];errors=[]
        def fake_create(*args):
            started.set();assert finish.wait(10);return 'S'+'c'*35
        def worker():
            close_old_connections()
            try:results.append(services.create_order(get_user_model().objects.get(pk=self.user.pk),key).pk)
            except Exception as exc:errors.append(str(exc))
            finally:connections.close_all()
        with patch('payments.gateway.create',side_effect=fake_create) as mock:
            t1=Thread(target=worker);t1.start();self.assertTrue(started.wait(10));t2=Thread(target=worker);t2.start();t2.join(8);self.assertFalse(t2.is_alive(),'network call held the database lock');finish.set();t1.join(8)
            self.assertFalse(errors,errors);self.assertEqual(len(set(results)),1);self.assertEqual(mock.call_count,1);self.assertEqual(Attempt.objects.count(),1)
    def test_two_callbacks_only_one_verification(self):
        from threading import Event,Thread
        from django.db import close_old_connections,connections
        o=Order.objects.create(user=self.user,idempotency_key=uuid.uuid4(),amount_rial=20_000_000)
        a=Attempt.objects.create(order=o,state='pending',authority='S'+'d'*35)
        started=Event();finish=Event();errors=[]
        def fake_verify(*args):started.set();assert finish.wait(10);return '525252'
        def worker():
            close_old_connections()
            try:services.check_attempt(a.pk,inquiry_first=False)
            except Exception as exc:errors.append(str(exc))
            finally:connections.close_all()
        with patch('payments.gateway.verify',side_effect=fake_verify) as mock:
            t1=Thread(target=worker);t1.start();self.assertTrue(started.wait(10));t2=Thread(target=worker);t2.start();t2.join(8);self.assertFalse(t2.is_alive());finish.set();t1.join(8)
            a.refresh_from_db();o.refresh_from_db();self.assertFalse(errors,errors);self.assertEqual(mock.call_count,1);self.assertEqual(a.state,'verified');self.assertEqual(o.state,'paid')
