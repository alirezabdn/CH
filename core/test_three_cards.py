from datetime import date, datetime, time, timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from .models import Cheque, FollowupDraft
from .reminders import registration_reminders, spending_reminders, due_reminders, reminders_query
from .blacklist_views import blacklist_rows

class ThreeCardsTests(TestCase):
    def setUp(self):
        self.today=date(2026,11,3)
        self.clock=patch('django.utils.timezone.localdate',return_value=self.today);self.mock=self.clock.start();self.addCleanup(self.clock.stop)
        self.user=get_user_model().objects.create_user(username='09123456780')
        self.other=get_user_model().objects.create_user(username='09123456781')
        self.client.force_login(self.user)
    def cheque(self,days=1,**kw):
        args=dict(owner=self.user,kind='received',counterparty='الف',issuer='الف',amount=10000,due_date=self.today+timedelta(days=days),registered_checked=False,spending_destination='undecided')
        args.update(kw);c=Cheque.objects.create(**args)
        Cheque.objects.filter(pk=c.pk).update(created_at=timezone.make_aware(datetime.combine(self.today-timedelta(days=1),time(12))))
        c.refresh_from_db();return c
    def post(self,name,c,**kw):return self.client.post(reverse(name,args=[c.pk]),kw)
    def test_registration_stops_at_due_spending_includes_due(self):
        c=self.cheque();self.assertTrue(registration_reminders(self.user).filter(pk=c.pk).exists())
        self.assertTrue(spending_reminders(self.user).filter(pk=c.pk).exists())
        self.mock.return_value=self.today+timedelta(days=1)
        self.assertFalse(registration_reminders(self.user).filter(pk=c.pk).exists())
        self.assertTrue(spending_reminders(self.user).filter(pk=c.pk).exists())
        self.assertTrue(due_reminders(self.user).filter(pk=c.pk).exists())
        self.mock.return_value=self.today+timedelta(days=2)
        self.assertFalse(spending_reminders(self.user).filter(pk=c.pk).exists())
        self.assertTrue(due_reminders(self.user).filter(pk=c.pk).exists())
    def test_independent_and_daily_spending(self):
        a=self.cheque(days=3);b=self.cheque(days=3)
        r=self.client.get('/');self.assertContains(r,'هنوز تصمیم نگرفتم');self.assertContains(r,'پیگیری چک')
        self.post('spending_reminder_response',a,choice='not_yet')
        self.assertFalse(spending_reminders(self.user).filter(pk=a.pk).exists());self.assertTrue(spending_reminders(self.user).filter(pk=b.pk).exists())
        self.assertTrue(registration_reminders(self.user).filter(pk=a.pk).exists())
        self.mock.return_value=self.today+timedelta(days=1)
        self.assertTrue(spending_reminders(self.user).filter(pk=a.pk).exists())
        self.post('spending_reminder_response',a,choice='other',beneficiary='شرکت')
        a.refresh_from_db();self.assertEqual(a.beneficiary,'شرکت');self.assertFalse(spending_reminders(self.user).filter(pk=a.pk).exists())
    def test_registration_self_and_service(self):
        a=self.cheque(days=4);b=self.cheque(days=4)
        for c in (a,b):self.assertEqual(self.post('daily_registration_response',c,answer='no').status_code,302)
        self.assertContains(self.client.get('/'),'خودتان پیگیری می‌کنید')
        self.post('registration_followup',a,choice='self');self.post('registration_followup',b,choice='service')
        self.assertEqual(self.client.get(reverse('select_followup_channels',args=[b.pk,'registration'])).status_code,200)
        self.client.post(reverse('select_followup_channels',args=[b.pk,'registration']),{'channels':'sms'})
        self.assertFalse(registration_reminders(self.user).filter(pk=a.pk).exists());self.assertFalse(registration_reminders(self.user).filter(pk=b.pk).exists())
        self.mock.return_value=self.today+timedelta(days=1)
        self.assertFalse(registration_reminders(self.user).filter(pk=a.pk).exists());self.assertTrue(registration_reminders(self.user).filter(pk=b.pk).exists())
        self.post('daily_registration_response',b,answer='no');self.assertFalse(registration_reminders(self.user).filter(pk=b.pk).exists())
        self.mock.return_value=self.today+timedelta(days=2)
        self.post('daily_registration_response',b,answer='yes');self.assertFalse(registration_reminders(self.user).filter(pk=b.pk).exists())
    def test_due_daily_for_self_and_service(self):
        for choice in ('self','service'):
            c=self.cheque(days=0,registered_checked=True,spending_destination='other')
            self.post('due_response',c,answer='no');self.assertContains(self.client.get('/'),'خودتان پیگیری می‌کنید')
            self.post('choose_followup',c,choice=choice)
            if choice=='service':self.client.post(reverse('select_followup_channels',args=[c.pk,'due']),{'channels':'both'})
            self.assertFalse(due_reminders(self.user).filter(pk=c.pk).exists())
            self.mock.return_value+=timedelta(days=1);self.assertTrue(due_reminders(self.user).filter(pk=c.pk).exists())
            self.post('due_response',c,answer='no');self.assertFalse(due_reminders(self.user).filter(pk=c.pk).exists())
            self.mock.return_value+=timedelta(days=1);self.assertTrue(due_reminders(self.user).filter(pk=c.pk).exists())
    def test_seven_and_three_are_independent(self):
        c=self.cheque(days=7,registered_checked=True,spending_destination='other')
        self.assertTrue(reminders_query(self.user).filter(pk=c.pk).exists());self.post('open_reminder',c)
        self.assertFalse(reminders_query(self.user).filter(pk=c.pk).exists())
        self.mock.return_value=self.today+timedelta(days=4);self.assertTrue(reminders_query(self.user).filter(pk=c.pk).exists());self.post('open_reminder',c)
        self.mock.return_value=self.today+timedelta(days=7);self.assertTrue(due_reminders(self.user).filter(pk=c.pk).exists())
    def test_selection_filter_security_paid_and_history(self):
        c=self.cheque(days=0,unpaid_reported=True,followup_choice='service',due_followup_channels='sms',registration_followup_choice='service',registration_followup_channels='call')
        other=self.cheque(days=0,owner=self.other,unpaid_reported=True,followup_choice='service',due_followup_channels='both')
        self.assertEqual(self.client.get(reverse('followup_prepare',args=['sms',c.pk])).status_code,200)
        self.assertEqual(self.client.get(reverse('followup_prepare',args=['call',c.pk])).status_code,404)
        self.assertEqual(self.client.get(reverse('prepare_registration_call',args=[c.pk])).status_code,200)
        self.assertEqual(self.client.get(reverse('prepare_registration_sms',args=[c.pk])).status_code,404)
        self.assertEqual(self.client.get(reverse('select_followup_channels',args=[other.pk,'due'])).status_code,404)
        self.assertEqual(self.client.post(reverse('select_followup_channels',args=[other.pk,'due']),{'channels':'both'}).status_code,404)
        for purpose,channel in (('due','sms'),('registration','call')):
            FollowupDraft.objects.create(cheque=c,purpose=purpose,channel=channel,due_date=c.due_date,recipient_phone='09123456789',callback_phone='09123456780',message='test')
        self.assertTrue(any(i['id']==c.pk for row in blacklist_rows(self.user) for i in row['items']))
        self.post('due_response',c,answer='yes');c.refresh_from_db();self.assertEqual(c.status,'paid');self.assertFalse(c.registered_checked)
        self.assertEqual(c.followup_drafts.filter(state='invalidated').count(),2)
        self.assertFalse(any(i['id']==c.pk for row in blacklist_rows(self.user) for i in row['items']))
        self.assertNotContains(self.client.get(reverse('followup_sms')),'الف');self.assertNotContains(self.client.get(reverse('followup_call')),'الف')
        self.assertEqual(self.client.get(reverse('prepare_registration_call',args=[c.pk])).status_code,404)
        self.assertEqual(self.client.get(reverse('followup_prepare',args=['sms',c.pk])).status_code,404)
    def test_blacklist_requires_service(self):
        c=self.cheque(days=0,unpaid_reported=True);self.assertFalse(blacklist_rows(self.user))
        self.post('choose_followup',c,choice='service');self.assertTrue(blacklist_rows(self.user))
    def test_csrf_and_other_owner(self):
        c=self.cheque(days=0,owner=self.other)
        self.assertEqual(self.post('due_response',c,answer='yes').status_code,404)
        mine=self.cheque(days=0);client=Client(enforce_csrf_checks=True);client.force_login(self.user)
        self.assertEqual(client.post(reverse('due_response',args=[mine.pk]),{'answer':'yes'}).status_code,403)
    def test_real_drafts_channel_change_and_no_delivery(self):
        c=self.cheque(days=0,unpaid_reported=True,followup_choice='service',due_followup_channels='both')
        data={'recipient_phone':'09123456789','authorized':'on'}
        with patch('core.sms_backend.sms_backend',side_effect=AssertionError('outbound forbidden')):
            self.assertEqual(self.client.post(reverse('followup_prepare',args=['sms',c.pk]),data).status_code,302)
            self.assertEqual(self.client.post(reverse('followup_prepare',args=['call',c.pk]),data).status_code,302)
        self.assertEqual(c.followup_drafts.filter(state='draft').count(),2)
        self.client.post(reverse('select_followup_channels',args=[c.pk,'due']),{'channels':'sms'})
        self.assertEqual(c.followup_drafts.get(channel='call').state,'invalidated')
        self.assertEqual(c.followup_drafts.get(channel='sms').state,'draft')
        self.assertEqual(self.client.post(reverse('followup_prepare',args=['call',c.pk]),data).status_code,404)
        self.assertNotContains(self.client.get(reverse('followup_call')),'الف')
    def test_pending_choice_survives_return_and_owners_isolated(self):
        c=self.cheque(days=0)
        self.post('due_response',c,answer='no');self.post('choose_followup',c,choice='service')
        self.assertContains(self.client.get('/'),'روش پیگیری سررسید را انتخاب کنید')
        self.assertEqual(self.client.post(reverse('select_followup_channels',args=[c.pk,'due']),{'channels':'x'}).status_code,404)
        c.refresh_from_db();self.assertEqual(c.due_followup_channels,'pending')
        self.assertFalse(self.client.get(reverse('followup_sms')).context['page_obj'].paginator.count)
    def test_payment_edit_invalidates_both(self):
        import jdatetime
        c=self.cheque(days=0,received_date=self.today,unpaid_reported=True,followup_choice='service',due_followup_channels='sms',registration_followup_choice='service',registration_followup_channels='call')
        for purpose,ch in [('due','sms'),('registration','call')]:
            FollowupDraft.objects.create(cheque=c,purpose=purpose,channel=ch,due_date=c.due_date,recipient_phone='09123456789',callback_phone='09123456780',message='test')
        d=jdatetime.date.fromgregorian(date=self.today)
        data={'received_year':d.year,'received_month':d.month,'received_day':d.day,'due_year':d.year,'due_month':d.month,'due_day':d.day,'bank':'ملی','sayad_id':'1234567890123456','serial':'ABC','amount':'10000','issuer':'الف','beneficiary':'ب','notes':'','status':'paid','registered_checked':'no'}
        self.assertEqual(self.client.post(reverse('cheque_edit',args=[c.pk]),data).status_code,302)
        c.refresh_from_db();self.assertEqual(c.status,'paid');self.assertEqual(c.followup_drafts.filter(state='invalidated').count(),2)
        self.assertFalse(any(i['id']==c.pk for row in blacklist_rows(self.user) for i in row['items']))
