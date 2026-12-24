import jdatetime
from django.test import TestCase, override_settings
from django.urls import reverse
from django.contrib.auth import get_user_model
from .models import Cheque
class SiteTests(TestCase):
 def test_home_and_sections(self):
  response=self.client.get(reverse('home'))
  self.assertEqual(response.status_code,200)
  for title in ['خدمات پایه','خدمات ویژه','راس‌گیری چک','لیست سیاه']: self.assertContains(response,title)
 def test_removed_articles_are_not_available(self):
  self.assertEqual(self.client.get('/articles/').status_code,404)
  self.assertEqual(self.client.get('/articles/rasgiri-guide/').status_code,404)
  self.assertEqual(self.client.get('/articles/not-found/').status_code,404)
  for path in ('/','/about/'):
   r=self.client.get(path);self.assertNotContains(r,'مقالات');self.assertNotContains(r,'/articles/')
 def test_manifest_and_service_worker(self):
  self.assertEqual(self.client.get('/manifest.webmanifest').json()['start_url'],'/')
  self.assertEqual(self.client.get('/serviceworker.js').status_code,200)
 def test_wizard_redirects_to_login_before_user_input(self):
  response=self.client.post(reverse('cheque_create'),{'action':'choose','choice':'no'})
  self.assertRedirects(response,'/login/?next=/panel/cheques/create/')
  self.assertNotIn('cheque_wizard',self.client.session)
 @override_settings(DEBUG=True,DEMO_OTP=True)
 def test_login_and_wizard_save_and_ownership(self):
  self.client.post(reverse('cheque_create'),{'action':'choose','choice':'no'})
  self.client.post('/login/',{'action':'send','phone':'۰۹۱۲۳۴۵۶۷۸۹','next':'/panel/cheques/create/'})
  code=self.client.session['demo_code']
  response=self.client.post('/login/',{'action':'verify','code':code,'next':'/panel/cheques/create/'})
  self.assertRedirects(response,'/panel/cheques/create/')
  self.client.post(reverse('cheque_create'),{'action':'choose','choice':'no'})
  self.assertContains(self.client.get(reverse('cheque_create')+'?continue=1'),'با آگاهی از این موضوع')
  self.client.post(reverse('cheque_create'),{'action':'next'})
  for step in (2,3):
   self.client.post(reverse('cheque_create'),{'action':'choose','choice':'yes'})
   self.client.post(reverse('cheque_create'),{'action':'next'})
  response=self.client.post(reverse('cheque_create'),{'action':'save','received_year':'۱۴۰۵','received_month':'۸','received_day':'۱۲','due_year':'۱۴۰۵','due_month':'۰۹','due_day':'۱۵','bank':'ملی','sayad_id':'۱۲۳۴۵۶۷۸۹۰۱۲۳۴۵۶','serial':'AB123','amount':'۱,۰۰۰,۰۰۰','issuer':'علی','beneficiary':'مریم','notes':'بابت خرید','receiving_type':'received','receiving_source':'other','other_phone_1':'09123456789','spending_type':'payment','spending_destination':'other'})
  cheque=Cheque.objects.get();self.assertEqual(cheque.amount,1000000);self.assertEqual(cheque.due_date,jdatetime.date(1405,9,15).togregorian());self.assertFalse(cheque.color_checked);self.assertEqual(cheque.received_date,jdatetime.date(1405,8,12).togregorian());self.assertEqual(cheque.issuer,'علی');self.assertEqual(cheque.beneficiary,'مریم');self.assertEqual(cheque.bank,'ملی');self.assertEqual(cheque.serial,'AB123');self.assertEqual(cheque.notes,'بابت خرید')
  self.assertRedirects(response,reverse('cheque_success',args=[cheque.pk]))
  other=get_user_model().objects.create_user(username='09111111111');self.client.force_login(other)
  self.assertEqual(self.client.get(reverse('cheque_success',args=[cheque.pk])).status_code,404)
  self.assertNotContains(self.client.get(reverse('cheques')),'علی')
 @override_settings(DEMO_OTP=False)
 def test_real_otp_not_faked(self):
  response=self.client.post('/login/',{'action':'send','phone':'09123456789'})
  self.assertContains(response,'هنوز راه‌اندازی نشده')
  self.assertNotIn('otp_hash',self.client.session)
 def test_required_and_jalali_validation(self):
  from .forms import ChequeForm
  form=ChequeForm({'received_year':'۱۴۰۵','received_month':'۸','received_day':'۱۲','due_year':'۱۴۰۵','due_month':'۱۳','due_day':'۴۰','bank':'ملی','serial':'1','issuer':'علی','beneficiary':'مریم','amount':'-1','sayad_id':'۱۲۳'})
  self.assertFalse(form.is_valid())
  self.assertTrue({'amount','due_day','sayad_id'}.issubset(form.errors.keys()))

 def test_required_fields_and_display_order(self):
  from .forms import ChequeForm
  form=ChequeForm({})
  self.assertFalse(form.is_valid())
  for field in ('received_year','received_month','received_day','due_year','due_month','due_day','bank','sayad_id','serial','amount','issuer','beneficiary'): self.assertIn(field,form.errors)
  self.assertNotIn('notes',form.errors)
  user=get_user_model().objects.create_user(username='09110000000'); self.client.force_login(user)
  session=self.client.session;session['cheque_wizard']={'step':4,'color_checked':'yes','credit_checked':'yes','registered_checked':'yes'};session.save()
  response=self.client.get('/panel/cheques/create/?continue=1');html=response.content.decode()
  labels=['تاریخ دریافت چک','تاریخ سررسید','انتخاب بانک','شناسه صیادی','شماره سریال چک','مبلغ چک','از کی گرفتی','به کی می‌خوای خرجش کنی','شرح چک']
  positions=[html.index(label) for label in labels];self.assertEqual(positions,sorted(positions))
 def test_back_preserves_unsaved_form_data(self):
  user=get_user_model().objects.create_user(username='09110000001');self.client.force_login(user)
  session=self.client.session;session['cheque_wizard']={'step':4,'color_checked':'yes','credit_checked':'yes','registered_checked':'yes'};session.save()
  self.client.post('/panel/cheques/create/',{'action':'back','issuer':'علی','amount':'۱۲۳'})
  self.client.post('/panel/cheques/create/',{'action':'next'})
  response=self.client.get('/panel/cheques/create/?continue=1')
  self.assertContains(response,'value="علی"');self.assertContains(response,'value="۱۲۳"')

class ChequeEditTests(TestCase):
 def setUp(self):
  from datetime import date
  self.user=get_user_model().objects.create_user(username='09120000001')
  self.other=get_user_model().objects.create_user(username='09120000002')
  self.cheque=Cheque.objects.create(owner=self.user,kind='received',counterparty='علی',issuer='علی',beneficiary='مریم',bank='ملی',sayad_id='1234567890123456',serial='ABC12',amount=1000000,received_date=jdatetime.date(1405,8,12).togregorian(),due_date=jdatetime.date(1405,9,15).togregorian(),registered_checked=True)
  self.client.force_login(self.user)
  self.data={'received_year':'۱۴۰۵','received_month':'۰۸','received_day':'۱۲','due_year':'۱۴۰۵','due_month':'۱۰','due_day':'۱۰','bank':'ملت','sayad_id':'۱۲۳۴۵۶۷۸۹۰۱۲۳۴۵۶','serial':'XYZ22','amount':'۲٬۰۰۰٬۰۰۰','issuer':'سارا','beneficiary':'رضا','notes':'توضیح جدید','status':'bounced','registered_checked':'no','id':'9999'}
 def test_view_and_update_persist_all_fields_and_history(self):
  original_pk=self.cheque.pk;url=reverse('cheque_edit',args=[self.cheque.pk]);response=self.client.get(url)
  self.assertContains(response,'ویرایش اطلاعات چک');self.assertContains(response,'value="1405"');self.assertContains(response,'value="09"')
  response=self.client.post(url,self.data);self.assertRedirects(response,reverse('cheques'))
  self.cheque.refresh_from_db()
  self.assertEqual(self.cheque.pk,original_pk);self.assertEqual(self.cheque.owner,self.user)
  self.assertEqual(self.cheque.serial,'XYZ22');self.assertEqual(self.cheque.issuer,'سارا');self.assertEqual(self.cheque.counterparty,'سارا');self.assertEqual(self.cheque.beneficiary,'رضا');self.assertEqual(self.cheque.bank,'ملت');self.assertEqual(self.cheque.amount,2000000);self.assertEqual(self.cheque.due_date,jdatetime.date(1405,10,10).togregorian());self.assertEqual(self.cheque.status,'bounced');self.assertFalse(self.cheque.registered_checked)
  self.assertEqual(self.cheque.status_history.count(),1);self.assertEqual(self.cheque.status_history.first().old_status,'pending');self.assertEqual(self.cheque.status_history.first().new_status,'bounced')
  self.client.post(url,self.data);self.assertEqual(self.cheque.status_history.count(),1)
 def test_invalid_values_do_not_save_and_modal_remains(self):
  self.data['sayad_id']='123';self.data['due_month']='13'
  response=self.client.post(reverse('cheque_edit',args=[self.cheque.pk]),self.data)
  self.assertContains(response,'ویرایش اطلاعات چک');self.assertContains(response,'شناسه صیادی باید دقیقاً ۱۶ رقم باشد');self.assertContains(response,'تاریخ سررسید شمسی معتبر نیست')
  self.cheque.refresh_from_db();self.assertEqual(self.cheque.serial,'ABC12');self.assertEqual(self.cheque.status_history.count(),0)
 def test_cannot_access_other_users_cheque(self):
  self.client.force_login(self.other);url=reverse('cheque_edit',args=[self.cheque.pk])
  self.assertEqual(self.client.get(url).status_code,404);self.assertEqual(self.client.post(url,self.data).status_code,404)
  self.cheque.refresh_from_db();self.assertEqual(self.cheque.serial,'ABC12')
 def test_filter_and_unauthenticated(self):
  self.assertContains(self.client.get('/panel/cheques/',{'q':'علی'}),'ABC۱۲')
  self.assertNotContains(self.client.get('/panel/cheques/',{'q':'دیگری'}),'ABC۱۲')
  self.assertNotContains(self.client.get('/panel/cheques/',{'status':'paid'}),'ABC۱۲')
  self.client.logout();self.assertEqual(self.client.get(reverse('cheque_edit',args=[self.cheque.pk])).status_code,302)

class DashboardTests(TestCase):
 def setUp(self):
  self.user=get_user_model().objects.create_user(username='09120000003')
  self.other=get_user_model().objects.create_user(username='09120000004')
  def make(user,name,serial):
   return Cheque.objects.create(owner=user,kind='received',counterparty=name,issuer=name,beneficiary='فروشگاه نمونه',bank='ملی',sayad_id='1234567890123456',serial=serial,amount=12000000,received_date=jdatetime.date(1405,8,12).togregorian(),due_date=jdatetime.date(1405,9,15).togregorian())
  self.cheque=make(self.user,'علی','X123');make(self.other,'حساب دیگر','OTHER99')
 def test_requires_login(self):
  response=self.client.get(reverse('panel'));self.assertEqual(response.status_code,302);self.assertIn('/login/',response.url)
 def test_only_shows_own_cheques_and_jalali(self):
  self.client.force_login(self.user);response=self.client.get(reverse('panel'))
  self.assertContains(response,'داشبورد مدیریتی سامانه راس‌چک');self.assertContains(response,'علی');self.assertContains(response,'۱۴۰۵/۰۹/۱۵');self.assertContains(response,'۱۲٬۰۰۰٬۰۰۰');self.assertNotContains(response,'حساب دیگر')
  self.assertContains(response,reverse('cheque_create'));self.assertContains(response,reverse('cheques'))
 def test_search_and_status_filter(self):
  self.client.force_login(self.user)
  self.assertContains(self.client.get(reverse('panel'),{'q':'علی'}),'علی')
  self.assertNotContains(self.client.get(reverse('panel'),{'q':'نام دیگر'}),'علی')
  self.assertNotContains(self.client.get(reverse('panel'),{'status':'paid'}),'علی')
 def test_page_limit(self):
  self.client.force_login(self.user)
  for i in range(16):
   Cheque.objects.create(owner=self.user,kind='received',counterparty='نمونه',issuer='نمونه',beneficiary='نمونه',amount=10,due_date=jdatetime.date(1405,9,15).togregorian())
  response=self.client.get(reverse('panel'));self.assertEqual(len(response.context['cheques']),15);self.assertTrue(response.context['page_obj'].has_next())

class RasgiriTests(TestCase):
 def rows(self):
  return {'received':['۱۴۰۵/۰۱/۰۱','۱۴۰۵/۰۱/۰۱'],'due':['۱۴۰۵/۰۱/۳۱','۱۴۰۵/۰۲/۳۰'],'amount':['۱۰۰٬۰۰۰٬۰۰۰','۲۰۰٬۰۰۰٬۰۰۰'],'source':['','']}
 def test_math_individual_receipt_dates(self):
  from .ras_views import calculate
  from decimal import Decimal
  rows=[{'received':'۱۴۰۵/۰۱/۰۱','due':'۱۴۰۵/۰۱/۳۱','amount':'۱۰۰۰۰۰۰۰۰'},{'received':'۱۴۰۵/۰۱/۱۵','due':'۱۴۰۵/۰۳/۱۳','amount':'۲۰۰۰۰۰۰۰۰'}]
  result,errors=calculate(rows)
  self.assertFalse(errors);self.assertEqual(result['days'],Decimal('50.00'));self.assertEqual(result['total'],300000000)
 def test_login_required_then_calculation_and_draft(self):
  data=self.rows();data['action']='calc';r=self.client.post('/rasgiri/',data);self.assertEqual(r.status_code,302);self.assertIn('/login/',r.url);self.assertNotIn('ras_draft',self.client.session)
  user=get_user_model().objects.create_user(username='09120000008');self.client.force_login(user)
  r=self.client.post('/rasgiri/',data);self.assertContains(r,'۵۰.۰۰ روز');self.assertEqual(len(self.client.session['ras_draft']),2)
 def test_invalid_or_partial_not_silently_skipped(self):
  from .ras_views import calculate
  self.assertTrue(calculate([{'received':'۱۴۰۵/۰۱/۰۱','due':'','amount':'۱۲۳'}])[1]);self.assertTrue(calculate([{'received':'۱۴۰۵/۱۳/۰۱','due':'۱۴۰۵/۰۱/۰۲','amount':'۵۰'}])[1]);self.assertTrue(calculate([{'received':'','due':'','amount':''}])[1])
 def test_signed_days_and_rounding(self):
  from .ras_views import calculate
  from decimal import Decimal
  result,errors=calculate([{'received':'1405/01/05','due':'1405/01/01','amount':'20'}]);self.assertEqual(result['days'],Decimal('-4.00'))
  result,_=calculate([{'received':'1405/01/01','due':'1405/01/02','amount':'1'},{'received':'1405/01/01','due':'1405/01/03','amount':'5'}]);self.assertEqual(result['days'],Decimal('1.83'))
 def test_pdf_preview_and_history(self):
  from .models import RasCalculation
  user=get_user_model().objects.create_user(username='09120000005');self.client.force_login(user)
  data=self.rows();data['action']='preview';r=self.client.post('/rasgiri/',data);self.assertContains(r,'پیش‌نمایش رسید راس‌گیری');self.assertContains(r,'۵۰.۰۰')
  data['action']='download';r=self.client.post('/rasgiri/',data);self.assertEqual(r.status_code,200);self.assertEqual(r['Content-Type'],'application/pdf');self.assertTrue(r.content.startswith(b'%PDF'))
  data['action']='save';r=self.client.post('/rasgiri/',data);self.assertEqual(RasCalculation.objects.filter(owner=user).count(),1);self.assertContains(r,'محاسبه در سابقه شما ذخیره شد')
 def test_import_only_owned(self):
  user=get_user_model().objects.create_user(username='09120000006');other=get_user_model().objects.create_user(username='09120000007');self.client.force_login(user)
  def make(owner,amount): return Cheque.objects.create(owner=owner,kind='received',counterparty='تست',issuer='تست',beneficiary='تست',amount=amount,received_date=jdatetime.date(1405,1,1).togregorian(),due_date=jdatetime.date(1405,2,1).togregorian())
  mine=make(user,1234);theirs=make(other,4567)
  self.client.post('/rasgiri/',{'action':'import','received':[''],'due':[''],'amount':[''],'source':[''],'selected':[str(mine.pk),str(theirs.pk)]})
  rows=self.client.session['ras_draft'];self.assertIn(str(mine.pk),[row['source'] for row in rows]);self.assertNotIn(str(theirs.pk),[row['source'] for row in rows])

class CalculatorTests(TestCase):
 def setUp(self):
  self.user=get_user_model().objects.create_user(username='09120000101');self.other=get_user_model().objects.create_user(username='09120000102')
  def add(user,issuer,amount):
   return Cheque.objects.create(owner=user,kind='received',counterparty=issuer,issuer=issuer,beneficiary='نمونه',bank='ملی',sayad_id='0012345678901234',serial='123',amount=amount,received_date=jdatetime.date(1405,8,1).togregorian(),due_date=jdatetime.date(1405,9,1).togregorian())
  self.one=add(self.user,'=2+3',10000000);self.two=add(self.user,'مریم',20000000);self.foreign=add(self.other,'بیگانه',50000000)
 def test_guest_cannot_use_calculator_or_report(self):
  self.assertEqual(self.client.get('/calculator/').status_code,302)
  self.assertEqual(self.client.post('/calculator/',{'action':'pdf','selected':[self.one.pk]}).status_code,302)
  self.client.force_login(self.user);self.assertContains(self.client.get('/calculator/'),'ماشین‌حساب استاندارد')
 def test_selection_total_and_owner_enforcement(self):
  self.client.force_login(self.user)
  response=self.client.post('/calculator/',{'action':'add','selected':[self.one.pk,self.two.pk]})
  self.assertEqual(response.context['initial_total'],'30000000')
  response=self.client.post('/calculator/',{'action':'add','selected':[self.one.pk,self.foreign.pk]})
  self.assertContains(response,'در حساب شما یافت نشد');self.assertEqual(response.context['initial_total'],'')
  self.assertNotContains(self.client.get('/calculator/'),'بیگانه')
 def test_excel_has_only_selected_and_untrusted_strings_are_not_formulas(self):
  import io
  from openpyxl import load_workbook
  self.client.force_login(self.user)
  response=self.client.post('/calculator/',{'action':'excel','selected':[self.one.pk]})
  self.assertEqual(response.status_code,200)
  ws=load_workbook(io.BytesIO(response.content)).active
  self.assertEqual(ws['E4'].value,'=2+3');self.assertEqual(ws['E4'].data_type,'s');self.assertEqual(ws['H4'].value,'0012345678901234');self.assertEqual(ws['J4'].value,10000000)
  self.assertNotIn('مریم',[cell.value for row in ws for cell in row])
 def test_large_excel_amount_not_rounded(self):
  import io
  from openpyxl import load_workbook
  self.one.amount=9000000000000000;self.one.save();self.client.force_login(self.user)
  response=self.client.post('/calculator/',{'action':'excel','selected':[self.one.pk]})
  ws=load_workbook(io.BytesIO(response.content)).active;self.assertEqual(ws['J4'].value,'9000000000000000');self.assertEqual(ws['J4'].data_type,'s')
 def test_pdf_and_errors(self):
  self.client.force_login(self.user)
  response=self.client.post('/calculator/',{'action':'pdf','selected':[self.two.pk]});self.assertEqual(response['Content-Type'],'application/pdf');self.assertTrue(response.content.startswith(b'%PDF'))
  self.assertContains(self.client.post('/calculator/',{'action':'add'}),'ابتدا حداقل یک چک را انتخاب کنید')
  self.assertContains(self.client.post('/calculator/',{'action':'excel','selected':['not-an-id']}),'معتبر نیست')

class WatchTests(TestCase):
 def setUp(self):
  from datetime import date
  self.user=get_user_model().objects.create_user(username='09120000201');self.other=get_user_model().objects.create_user(username='09120000202')
  def make(owner,issuer,kind,received,due,amount,status='pending'):
   return Cheque.objects.create(owner=owner,kind=kind,counterparty=issuer,issuer=issuer,beneficiary='نمونه',amount=amount,received_date=jdatetime.date(*received).togregorian(),due_date=jdatetime.date(*due).togregorian(),status=status)
  self.one=make(self.user,'علی','received',(1405,1,1),(1405,2,2),10000000)
  self.two=make(self.user,'مریم','received',(1405,1,20),(1405,2,3),20000000,'paid')
  Cheque.objects.filter(pk__in=[self.one.pk,self.two.pk]).update(receiving_source='other')
  make(self.user,'پرداختی','paid',(1405,1,5),(1405,2,2),5000000)
  make(self.other,'حساب دیگر','received',(1405,1,1),(1405,2,2),40000000)
 def test_login_required(self): self.assertEqual(self.client.get(reverse('watch')).status_code,302)
 def test_chart_groups_by_receive_not_due_and_only_owned_received(self):
  self.client.force_login(self.user);response=self.client.get(reverse('watch'),{'chart_year':'1405','year':'1405','month':'2'})
  self.assertEqual(response.status_code,200);chart=response.context['chart'];self.assertEqual(chart[0]['count'],2);self.assertEqual(chart[0]['amount'],30000000);self.assertEqual(chart[1]['count'],0)
  self.assertNotContains(response,'حساب دیگر');self.assertNotContains(response,'پرداختی</td>');self.assertContains(response,'مبالغ (تومان)')
 def test_calendar_day_filters_due_dates_and_preserves_day(self):
  self.client.force_login(self.user);response=self.client.get(reverse('watch'),{'chart_year':'1405','year':'1405','month':'2','day':'۱۴۰۵/۰۲/۰۲'})
  self.assertEqual(len(response.context['page_obj']),1);self.assertEqual(response.context['page_obj'][0].pk,self.one.pk);self.assertContains(response,'۱۴۰۵/۰۲/۰۲');self.assertContains(response,'value="1405/02/02"')
 def test_calendar_modes_and_year_bounds(self):
  self.client.force_login(self.user)
  for mode in ('week','month','year'):
   response=self.client.get(reverse('watch'),{'year':'1405','month':'2','mode':mode});self.assertEqual(response.status_code,200)
   self.assertEqual(len(response.context['calendars']),12 if mode=='year' else 1)
  self.assertEqual(self.client.get(reverse('watch'),{'year':'1500','month':'12','chart_year':'1500'}).status_code,200)
 def test_search_and_empty_zero(self):
  self.client.force_login(self.user);r=self.client.get(reverse('watch'),{'chart_year':'1404','q':'علی'})
  self.assertEqual(r.context['max_count'],0);self.assertEqual(r.context['max_amount'],0);self.assertEqual(len(r.context['page_obj']),1)

class HolidayCalendarTests(TestCase):
 def setUp(self):
  self.user=get_user_model().objects.create_user(username='09120000301')
  self.other=get_user_model().objects.create_user(username='09120000302')
  self.client.force_login(self.user)
 def get_cal(self,year=1405,month=1,mode='month',day=None,anchor_day=None):
  params={'year':year,'month':month,'mode':mode}
  if day:params['day']=day
  if anchor_day:params['anchor_day']=anchor_day
  return self.client.get(reverse('watch'),params)
 def test_seed_and_two_occasions_same_day_without_cheque(self):
  from .models import IranianHoliday,HolidayCoverage
  self.assertEqual(IranianHoliday.objects.filter(is_public_holiday=True).count(),25)
  self.assertTrue(HolidayCoverage.objects.filter(year=1405).exists())
  r=self.get_cal(day='1405/01/01')
  self.assertContains(r,'آغاز نوروز و عید سعید فطر');self.assertContains(r,'تعطیل مناسبتی رسمی');self.assertContains(r,'چکی برای نمایش پیدا نشد.')
  cell=next(c for c in r.context['calendars'][0]['cells'] if c and c['date']=='1405/01/01')
  self.assertEqual(cell['event']['total'],0);self.assertTrue(cell['holiday'].is_public_holiday)
 def test_friday_and_official_holiday_both_displayed_with_owned_cheques(self):
  due=jdatetime.date(1405,8,22).togregorian()
  def make(owner,name):return Cheque.objects.create(owner=owner,kind='received',counterparty=name,issuer=name,beneficiary=name,amount=100,due_date=due)
  mine=make(self.user,'چک خودم');make(self.other,'چک خصوصی دیگران')
  r=self.get_cal(month=8,day='1405/08/22');self.assertContains(r,'جمعه · تعطیل هفتگی');self.assertContains(r,'شهادت حضرت فاطمه زهرا');self.assertContains(r,'تعطیل مناسبتی رسمی');self.assertContains(r,'چک خودم');self.assertNotContains(r,'چک خصوصی دیگران')
  self.assertEqual(list(r.context['page_obj']),[mine])
 def test_friday_observance_not_wrongly_a_second_public_holiday(self):
  r=self.get_cal(month=5,day='1405/05/30');self.assertTrue(r.context['selected_friday']);self.assertFalse(r.context['selected_holiday'].is_public_holiday);self.assertContains(r,'شهادت امام حسن عسکری');self.assertNotContains(r,'تعطیل مناسبتی رسمی')
 def test_no_data_not_labeled_workday_and_fridays_still_shown(self):
  r=self.get_cal(year=1406,month=1,day='1406/01/01');self.assertContains(r,'اطلاعات کامل تعطیلات سال ۱۴۰۶ موجود نیست');self.assertContains(r,'نبود علامت به معنی باز بودن بانک نیست');self.assertTrue(any(c['friday'] for c in r.context['calendars'][0]['cells'] if c))
 def test_week_year_and_cross_year_coverage(self):
  for mode in ('week','month','year'):
   r=self.get_cal(month=1,mode=mode,anchor_day=1);self.assertEqual(r.status_code,200)
   self.assertContains(r,'آغاز نوروز و عید سعید فطر');self.assertContains(r,'تقویم رسمی کشور ۱۴۰۵')
  r=self.get_cal(year=1406,month=1,mode='week',anchor_day=1)
  self.assertEqual(r.context['missing_years'],[1406]);self.assertContains(r,'ملی شدن صنعت نفت')
 def test_never_moves_due_date(self):
  due=jdatetime.date(1405,12,19).togregorian()
  cheque=Cheque.objects.create(owner=self.user,kind='received',counterparty='آزمایشی',issuer='آزمایشی',beneficiary='آزمایشی',amount=100,due_date=due)
  self.get_cal(month=12,day='1405/12/19');cheque.refresh_from_db();self.assertEqual(cheque.due_date,due)

class InSiteReminderTests(TestCase):
 def setUp(self):
  from datetime import date
  from unittest.mock import patch
  self.today=date(2026,11,3)
  self.clock=patch('django.utils.timezone.localdate',return_value=self.today);self.mock_today=self.clock.start();self.addCleanup(self.clock.stop)
  self.user=get_user_model().objects.create_user(username='09120000401')
  self.other=get_user_model().objects.create_user(username='09120000402')
  self.client.force_login(self.user)
 def make(self,days,owner=None,status='pending',kind='received',name='حساب خودم'):
  from datetime import timedelta
  return Cheque.objects.create(owner=owner or self.user,kind=kind,counterparty=name,issuer=name,beneficiary='نمونه',bank='ملی',serial='abc',sayad_id='1234567890123456',amount=10000,received_date=self.today,due_date=self.today+timedelta(days=days),status=status)
 def open(self,cheque):return self.client.post(reverse('open_reminder',args=[cheque.pk]))
 def test_count_and_home_only_eligible_owned(self):
  for n in (0,1,2,3,4,7):self.make(n)
  self.make(-1,name='منقضی');self.make(8,name='دور');self.make(1,status='paid',name='پاس شده');self.make(1,kind='paid',name='پرداختی');self.make(1,owner=self.other,name='مالک دیگر')
  r=self.client.get('/');self.assertEqual(r.context['unread_reminder_count'],4);self.assertEqual(len(r.context['home_reminders']),2);self.assertEqual(r.context['due_reminders'].count(),2)
  self.assertTrue(all(c.owner_id==self.user.id and c.status=='pending' and c.kind=='received' for c in r.context['home_reminders']))
  self.assertIn('no-store',r['Cache-Control']);self.assertIn('private',r['Cache-Control']);self.assertEqual(self.client.get('/about/').context['unread_reminder_count'],4)
 def test_post_reads_one_and_persists_across_sessions_and_pages(self):
  from .models import ReminderRead
  a=self.make(3);b=self.make(7)
  self.assertEqual(self.open(a).status_code,302);self.open(a);self.assertEqual(ReminderRead.objects.count(),1)
  r=self.client.get('/');self.assertEqual(r.context['unread_reminder_count'],1);self.assertContains(r,'حساب خودم');self.assertContains(r,'۱۰٬۰۰۰ تومان')
  self.assertEqual(self.client.get('/about/').context['unread_reminder_count'],1)
  self.client.logout();self.client.force_login(self.user);self.assertEqual(self.client.get('/').context['unread_reminder_count'],1)
  self.open(b);r=self.client.get('/');self.assertEqual(r.context['unread_reminder_count'],0);self.assertNotContains(r,'class="reminder-count"')
 def test_new_stage_rearms_but_only_one_current_reminder(self):
  from datetime import timedelta
  from .models import ReminderRead
  c=self.make(7);self.open(c);self.assertEqual(self.client.get('/').context['unread_reminder_count'],0)
  for elapsed,stage in [(1,None),(4,3),(5,None),(6,None),(7,0)]:
   self.mock_today.return_value=self.today+timedelta(days=elapsed);r=self.client.get('/')
   self.assertEqual(len(r.context['home_reminders']),1 if stage==3 else 0);self.assertEqual(r.context['unread_reminder_count'],1 if stage is not None else 0)
   if stage==3:self.open(c)
   if stage==0:self.client.post(reverse('due_response',args=[c.pk]),{'answer':'no'});self.client.post(reverse('choose_followup',args=[c.pk]),{'choice':'self'})
  self.assertEqual(set(ReminderRead.objects.values_list('stage',flat=True)),{7,3})
  self.mock_today.return_value=self.today+timedelta(days=8);self.assertEqual(self.client.get('/').context['unread_reminder_count'],1)
 def test_permission_csrf_and_get_cannot_mark_read(self):
  from django.test import Client
  from .models import ReminderRead
  mine=self.make(3);foreign=self.make(3,owner=self.other)
  self.assertEqual(self.client.get(reverse('open_reminder',args=[mine.pk])).status_code,405)
  self.assertEqual(self.open(foreign).status_code,404);self.assertEqual(ReminderRead.objects.count(),0)
  csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.user)
  self.assertEqual(csrf.post(reverse('open_reminder',args=[mine.pk])).status_code,403)
  self.client.logout();self.assertEqual(self.open(mine).status_code,302);self.assertEqual(ReminderRead.objects.count(),0)
 def test_past_open_allowed_paid_and_future_nonstage_denied(self):
  past=self.make(-1);paid=self.make(0,status='paid');future=self.make(1,status='bounced')
  self.assertEqual(self.open(past).status_code,302);self.assertEqual(self.open(paid).status_code,404);self.assertEqual(self.open(future).status_code,404)
 def test_due_and_status_edits_reset_read_receipts(self):
  from .models import ReminderRead
  c=self.make(3);self.open(c)
  def payload(due,status='pending'):
   r=jdatetime.date.fromgregorian(date=c.received_date);j=jdatetime.date.fromgregorian(date=due)
   return {'received_year':r.year,'received_month':r.month,'received_day':r.day,'due_year':j.year,'due_month':j.month,'due_day':j.day,'bank':'ملی','sayad_id':'1234567890123456','serial':'abc','amount':'10000','issuer':'حساب خودم','beneficiary':'نمونه','notes':'','status':status,'registered_checked':'no'}
  url=reverse('cheque_edit',args=[c.pk]);self.client.post(url,payload(c.due_date));self.assertEqual(ReminderRead.objects.count(),1)
  from datetime import timedelta
  newdue=self.today+timedelta(days=7)
  response=self.client.post(url,payload(newdue));self.assertEqual(response.status_code,302);self.assertEqual(ReminderRead.objects.count(),0);self.assertEqual(self.client.get('/').context['unread_reminder_count'],1)
  c.refresh_from_db();self.open(c);self.client.post(url,payload(c.due_date,'paid'));self.assertEqual(ReminderRead.objects.count(),0);self.assertEqual(self.client.get('/').context['unread_reminder_count'],0)
 def test_guest_cannot_see_reminder_section(self):
  self.make(1);self.client.logout();r=self.client.get('/');self.assertNotContains(r,'id="due-reminders"');self.assertNotContains(r,'class="reminder-count"')

class PersonalBlacklistTests(TestCase):
 def setUp(self):
  from .models import Party
  self.user=get_user_model().objects.create_user(username='09120000501');self.other=get_user_model().objects.create_user(username='09120000502')
  self.party=Party.objects.create(owner=self.user,name='نام مشترک',mobile='09123456789')
  self.same=Party.objects.create(owner=self.user,name='نام مشترک')
  self.other_party=Party.objects.create(owner=self.other,name='نام محرمانه')
  self.client.force_login(self.user)
 def make(self,party=None,status='pending',registered=False,owner=None,name='نام مشترک',kind='received'):
  return Cheque.objects.create(owner=owner or self.user,party=party,status=status,registered_checked=registered,registration_followup_choice='service' if not registered else '',unpaid_reported=(status=='bounced'),followup_choice='service' if status=='bounced' else '',kind=kind,counterparty=name,issuer=name,beneficiary='نمونه',bank='ملی',serial='ABC',sayad_id='1234567890123456',amount=10000,received_date=jdatetime.date(1405,8,1).togregorian(),due_date=jdatetime.date(1405,9,1).togregorian())
 def test_grouping_and_independent_unlinked_owner(self):
  self.make(self.party,'bounced',False);self.make(self.party,'bounced',True);self.make(self.same,'pending',False)
  self.make(None,'pending',False);self.make(None,'pending',False)
  self.make(self.party,'paid',True);self.make(owner=self.other,name='اطلاعات محرمانه');self.make(kind='paid',name='پرداختی محرمانه')
  r=self.client.get(reverse('blacklist'));self.assertEqual(r.status_code,200)
  self.assertEqual(r.context['person_count'],2);self.assertEqual(r.context['unlinked_count'],2);self.assertEqual(len(r.context['black_page']),4)
  self.assertEqual(len([row for row in r.context['black_page'] if row['party']==self.party][0]['items']),2)
  self.assertContains(r,'چک برگشتی (اعلام کاربر)');self.assertContains(r,'ثبت به نام من تأیید نشده / بررسی نشده')
  self.assertContains(r,'استعلام بانکی نیست');self.assertContains(r,'لزوماً به معنی ثبت‌نشدن')
  self.assertNotContains(r,'اطلاعات محرمانه');self.assertNotContains(r,'پرداختی محرمانه')
 def test_filters_change_top_but_not_bottom(self):
  self.make(self.party,'bounced',True,name='یک');self.make(self.same,'pending',False,name='دو');self.make(None,'paid',True,name='سه')
  r=self.client.get(reverse('blacklist'),{'filter':'bounced'});self.assertEqual(r.context['filtered_count'],1);self.assertEqual(r.context['person_count'],2)
  r=self.client.get(reverse('blacklist'),{'filter':'unregistered'});self.assertEqual(r.context['filtered_count'],1)
  r=self.client.get(reverse('blacklist'),{'q':'یک'});self.assertEqual(r.context['filtered_count'],1);self.assertEqual(r.context['person_count'],2)
 def test_assign_existing_new_mobile_ownership(self):
  from .models import Party
  c=self.make();url=reverse('assign_party',args=[c.pk])
  self.assertEqual(self.client.post(url,{'party_choice':self.other_party.pk}).status_code,200);c.refresh_from_db();self.assertIsNone(c.party_id)
  self.assertEqual(self.client.post(url,{'party_choice':self.party.pk}).status_code,302);c.refresh_from_db();self.assertEqual(c.party_id,self.party.pk);self.assertEqual(c.issuer,'نام مشترک')
  self.client.post(url,{'party_choice':'new','name':'نام مشترک','mobile':'۰۹۱۲۳۴۵۶۷۸۹'});c.refresh_from_db();self.assertNotEqual(c.party_id,self.same.pk);self.assertEqual(c.party.mobile,'09123456789')
  count=Party.objects.count();response=self.client.post(url,{'party_choice':'new','name':'آزمایشی','mobile':'123'});self.assertEqual(response.status_code,200);self.assertEqual(Party.objects.count(),count)
  other_c=self.make(owner=self.other);self.assertEqual(self.client.post(reverse('assign_party',args=[other_c.pk]),{'party_choice':self.party.pk}).status_code,404)
  self.assertEqual(self.client.get(reverse('edit_party',args=[self.other_party.pk])).status_code,404)
 def test_edit_party_does_not_rewrite_cheque_and_group_updates(self):
  c=self.make(self.party)
  r=self.client.post(reverse('edit_party',args=[self.party.pk]),{'name':'نام اصلاح‌شده','mobile':''});self.assertEqual(r.status_code,302)
  c.refresh_from_db();self.assertEqual(c.issuer,'نام مشترک');self.assertEqual(c.party.name,'نام اصلاح‌شده')
  self.assertContains(self.client.get(reverse('blacklist')),'نام اصلاح‌شده')
 def test_editing_issuer_unlinks_identity(self):
  c=self.make(self.party);data={'received_year':'۱۴۰۵','received_month':'۰۸','received_day':'۰۱','due_year':'۱۴۰۵','due_month':'۰۹','due_day':'۰۱','bank':'ملی','sayad_id':'1234567890123456','serial':'ABC','amount':'10000','issuer':'یک نفر دیگر','beneficiary':'نمونه','notes':'','status':'pending','registered_checked':'no'}
  r=self.client.post(reverse('cheque_edit',args=[c.pk]),data);self.assertEqual(r.status_code,302);c.refresh_from_db();self.assertIsNone(c.party_id);self.assertEqual(c.issuer,'یک نفر دیگر')
 def test_export_private_all_rows_and_excel_formula_safety(self):
  import io
  from openpyxl import load_workbook
  from .models import Party
  evil=Party.objects.create(owner=self.user,name='=2+3',mobile='09120000000');self.make(evil);self.make(owner=self.other,name='اطلاعات محرمانه')
  r=self.client.get(reverse('blacklist_excel'));self.assertEqual(r.status_code,200);self.assertIn('no-store',r['Cache-Control'])
  ws=load_workbook(io.BytesIO(r.content)).active;self.assertEqual(ws['B4'].value,'=2+3');self.assertEqual(ws['B4'].data_type,'s');self.assertEqual(ws['C4'].value,'09120000000')
  self.assertNotIn('اطلاعات محرمانه',[c.value for row in ws for c in row]);self.assertEqual(self.client.get(reverse('blacklist'),{'q':'بی‌نتیجه'}).context['filtered_count'],0)
 def test_login_and_csrf(self):
  from django.test import Client
  c=self.make();test=Client(enforce_csrf_checks=True);test.force_login(self.user)
  self.assertEqual(test.post(reverse('assign_party',args=[c.pk]),{'party_choice':self.party.pk}).status_code,403)
  self.client.logout();self.assertEqual(self.client.get(reverse('blacklist')).status_code,302);self.assertEqual(self.client.get(reverse('blacklist_excel')).status_code,302)
 def test_new_cheques_do_not_auto_attach_or_merge_parties(self):
  from .models import Party
  def wizard():
   session=self.client.session;session['cheque_wizard']={'step':4,'color_checked':'yes','credit_checked':'yes','registered_checked':'no'};session.save()
  data={'action':'save','received_year':'1405','received_month':'8','received_day':'1','due_year':'1405','due_month':'9','due_day':'1','bank':'ملی','sayad_id':'1234567890123456','serial':'A','amount':'10000','issuer':'نام مشترک','beneficiary':'نمونه','receiving_type':'received','receiving_source':'other','spending_type':'payment','spending_destination':'other','other_phone_1':'۰۹۱۲۳۴۵۶۷۸۹','party_choice':str(self.other_party.pk)}
  count=Party.objects.count();wizard();r=self.client.post(reverse('cheque_create'),data);self.assertEqual(r.status_code,302)
  c=Cheque.objects.get();self.assertIsNone(c.party);self.assertEqual(c.receiving_phones,['09123456789']);self.assertEqual(Party.objects.count(),count)
  wizard();r=self.client.post(reverse('cheque_create'),data);self.assertEqual(r.status_code,302);self.assertEqual(Cheque.objects.filter(party=None).count(),2)
  Cheque.objects.filter(owner=self.user).update(registration_followup_choice='service')
  self.assertEqual(self.client.get(reverse('blacklist')).context['unlinked_count'],2)
 def test_resolution_removes_group_and_preserves_others(self):
  c=self.make(self.party,'bounced',False);other=self.make(self.same,'bounced',True)
  self.assertEqual(self.client.get(reverse('blacklist')).context['person_count'],2)
  c.status='paid';c.registered_checked=True;c.save()
  response=self.client.get(reverse('blacklist'));self.assertEqual(response.context['person_count'],1);self.assertEqual(response.context['black_page'][0]['party'],self.same)
  other.status='paid';other.save();self.assertContains(self.client.get(reverse('blacklist')),'در حال حاضر موردی در فهرست شخصی شما وجود ندارد.')
 def test_mismatched_cross_account_party_does_not_leak(self):
  self.make(self.other_party,name='چک متعلق به خودم')
  response=self.client.get(reverse('blacklist'));self.assertNotContains(response,'نام محرمانه');self.assertEqual(response.context['person_count'],0);self.assertEqual(response.context['unlinked_count'],1)
 def test_missing_source_name_rejected(self):
  from .forms import ChequeCreateForm
  data={'received_year':'1405','received_month':'8','received_day':'1','due_year':'1405','due_month':'9','due_day':'1','bank':'ملی','sayad_id':'1234567890123456','serial':'A','amount':'10000','receiving_type':'received','receiving_source':'other','spending_type':'undecided'}
  form=ChequeCreateForm(data,user=self.user);self.assertFalse(form.is_valid());self.assertIn('issuer',form.errors)

# Delivery stubs for tests only: no network or provider credentials.
class TestRealSMSBackend:
 available=True
 demo=False
 sent=[]
 def send_login_code(self,phone,code):
  type(self).sent.append((phone,code));return True
class TestFailureSMSBackend:
 available=True
 demo=False
 def send_login_code(self,phone,code):raise RuntimeError('test provider failure; do not log '+code)

@override_settings(DEBUG=True,DEMO_OTP=True,RAS_CHECK_SMS_BACKEND='')
class AuthenticationTests(TestCase):
 def send(self,client=None,phone='09120000601',next='/'):
  return (client or self.client).post('/login/',{'action':'send','phone':phone,'next':next},REMOTE_ADDR='192.0.2.1')
 def verify(self,code,client=None,next='/'):
  return (client or self.client).post('/login/',{'action':'verify','code':code,'next':next},REMOTE_ADDR='192.0.2.1')
 def test_registration_login_session_and_logout(self):
  from .models import LoginOTP
  self.send(phone='۰۹۱۲۰۰۰۰۶۰۱');code=self.client.session['demo_code'];row=LoginOTP.objects.get()
  self.assertNotEqual(row.code_hash,code);self.assertNotIn(code,row.code_hash);self.assertNotIn('otp_hash',self.client.session)
  self.assertFalse(get_user_model().objects.filter(username='09120000601').exists())
  r=self.verify(code,next='/panel/');self.assertRedirects(r,'/panel/');user=get_user_model().objects.get(username='09120000601');self.assertFalse(user.has_usable_password())
  self.assertEqual(self.client.session.get_expiry_age(),30*24*60*60);self.assertNotIn('demo_code',self.client.session);self.assertContains(self.client.get('/'),'خروج از حساب')
  self.assertEqual(self.client.get('/logout/').status_code,405);self.client.post('/logout/');self.assertNotIn('_auth_user_id',self.client.session)
  # A consumed code cannot be reused even in a fresh session.
  from django.test import Client
  fresh=Client();session=fresh.session;session['otp_phone']='09120000601';session['otp_stage']='code';session.save()
  self.assertContains(self.verify(code,client=fresh),'نامعتبر، منقضی یا قبلاً استفاده شده');self.assertNotIn('_auth_user_id',fresh.session)
 def test_existing_user_not_duplicated(self):
  from datetime import timedelta
  user=get_user_model().objects.create_user(username='09120000601');self.send();code=self.client.session['demo_code'];self.verify(code);self.assertEqual(self.client.session['_auth_user_id'],str(user.pk));self.assertEqual(get_user_model().objects.filter(username=user.username).count(),1)
 def test_wrong_code_attempts_are_shared_and_locked(self):
  from .models import LoginOTP
  self.send();code=self.client.session['demo_code'];wrong='999999' if code!='999999' else '888888'
  for _ in range(5):self.assertContains(self.verify(wrong),'نامعتبر')
  self.assertEqual(LoginOTP.objects.get().attempts,5);self.assertContains(self.verify(code),'نامعتبر');self.assertNotIn('_auth_user_id',self.client.session)
 def test_expiration_and_resend_replaces_code(self):
  from datetime import timedelta
  from unittest.mock import patch
  from django.utils import timezone
  now=timezone.now()
  with patch('core.auth_service.timezone.now',return_value=now) as clock:
   self.send();old=self.client.session['demo_code'];self.assertContains(self.client.post('/login/',{'action':'resend'}),'حداقل یک دقیقه')
   clock.return_value=now+timedelta(seconds=61);self.assertEqual(self.client.post('/login/',{'action':'resend'}).status_code,200)
   new=self.client.session['demo_code']
   # Different random codes are overwhelmingly likely, but explicitly check the digest rather than assuming it.
   from .models import LoginOTP
   from .auth_service import code_digest
   row=LoginOTP.objects.get();self.assertEqual(row.code_hash,code_digest(row.phone,row.salt,new))
   if old!=new:self.assertContains(self.verify(old),'نامعتبر')
   clock.return_value=now+timedelta(seconds=61+181);self.assertContains(self.verify(new),'منقضی');self.assertNotIn('_auth_user_id',self.client.session)
 def test_cooldown_and_phone_limit_survive_new_sessions(self):
  from django.test import Client
  from .models import AuthThrottle
  self.send();fresh=Client();r=self.send(fresh);self.assertContains(r,'حداقل یک دقیقه');self.assertNotIn('demo_code',fresh.session)
  for _ in range(3):self.send(Client())
  r=self.send(Client());self.assertContains(r,'بیش از حد مجاز');self.assertEqual(AuthThrottle.objects.get(scope='send_phone').count,5)
 def test_redirect_safety_and_preserve_safe_draft(self):
  s=self.client.session;s['ras_draft']=[{'amount':'123'}];s.save();self.send(next='//evil.example');code=self.client.session['demo_code']
  r=self.verify(code,next='//evil.example');self.assertEqual(r.url,'/');self.assertEqual(self.client.session['ras_draft'][0]['amount'],'123')
 def test_invalid_phone_csrf_and_no_user_enumeration(self):
  from django.test import Client
  from .models import LoginOTP
  self.assertContains(self.send(phone='123'),'شماره موبایل معتبر');self.assertEqual(LoginOTP.objects.count(),0)
  c=Client(enforce_csrf_checks=True);self.assertEqual(self.send(c).status_code,403)
 def test_inactive_account_cannot_login(self):
  user=get_user_model().objects.create_user(username='09120000601',is_active=False);self.send();code=self.client.session['demo_code']
  self.assertContains(self.verify(code),'نامعتبر');self.assertNotIn('_auth_user_id',self.client.session);self.assertEqual(get_user_model().objects.filter(username=user.username).count(),1)
 def test_no_cache_and_change_number(self):
  r=self.send();self.assertIn('no-store',r['Cache-Control']);self.assertContains(r,'هیچ پیامکی ارسال نمی‌شود')
  r=self.client.post('/login/',{'action':'change','next':'/rasgiri/?x=1&y=2'});self.assertIn('next=%2Frasgiri%2F%3Fx%3D1%26y%3D2',r.url)
  self.assertNotIn('otp_phone',self.client.session);self.assertNotIn('demo_code',self.client.session)
 @override_settings(DEBUG=False,DEMO_OTP=True,RAS_CHECK_SMS_BACKEND='core.sms_backend.DemoSMSBackend')
 def test_demo_cannot_run_with_debug_off(self):
  from .models import LoginOTP
  r=self.send();self.assertContains(r,'هنوز راه‌اندازی نشده');self.assertNotIn('demo_code',self.client.session);self.assertEqual(LoginOTP.objects.count(),0)
 @override_settings(DEBUG=False,DEMO_OTP=False,RAS_CHECK_SMS_BACKEND='core.tests.TestRealSMSBackend')
 def test_provider_hook_no_plaintext_or_demo_disclosure(self):
  from .models import LoginOTP
  TestRealSMSBackend.sent.clear();r=self.send();self.assertEqual(len(TestRealSMSBackend.sent),1);code=TestRealSMSBackend.sent[0][1]
  self.assertNotContains(r,'کد آزمایشی');self.assertNotContains(r,code);self.assertNotIn('demo_code',self.client.session);self.assertNotEqual(LoginOTP.objects.get().code_hash,code)
  self.assertEqual(self.verify(code).status_code,302)
 @override_settings(DEBUG=False,DEMO_OTP=False,RAS_CHECK_SMS_BACKEND='core.tests.TestFailureSMSBackend')
 def test_provider_failure_does_not_authenticate_or_reveal_code(self):
  from .models import LoginOTP
  with self.assertNoLogs('core',level='WARNING'):
   r=self.send()
  self.assertContains(r,'در دسترس نیست');self.assertNotIn('otp_phone',self.client.session);self.assertFalse(LoginOTP.objects.get().code_hash);self.assertFalse(get_user_model().objects.filter(username='09120000601').exists())
 def test_attempts_locked_across_separate_sessions(self):
  from django.test import Client
  from .models import LoginOTP
  self.send();code=self.client.session['demo_code'];wrong='111111' if code!='111111' else '222222'
  fresh=Client();sess=fresh.session;sess['otp_phone']='09120000601';sess['otp_stage']='code';sess.save()
  for i in range(5):self.verify(wrong,client=fresh if i%2 else self.client)
  self.assertEqual(LoginOTP.objects.get().attempts,5);self.assertContains(self.verify(code),'نامعتبر');self.assertNotIn('_auth_user_id',self.client.session)
 def test_ip_limit_is_shared_across_distinct_phones(self):
  from django.test import Client
  from .models import AuthThrottle
  for index in range(20):
   r=self.send(Client(),phone=f'0915{index:07d}');self.assertEqual(r.status_code,200)
  count=AuthThrottle.objects.filter(scope='send_phone').count()
  r=self.send(Client(),phone='09169999999');self.assertContains(r,'بیش از حد مجاز')
  self.assertEqual(AuthThrottle.objects.filter(scope='send_phone').count(),count)
 def test_cleanup_only_old_records(self):
  from datetime import timedelta
  from django.core.management import call_command
  from django.utils import timezone
  from .models import LoginOTP
  self.send();active=LoginOTP.objects.get();LoginOTP.objects.create(phone='09190000000',expires_at=timezone.now()-timedelta(days=2))
  call_command('cleanup_auth',verbosity=0);self.assertTrue(LoginOTP.objects.filter(pk=active.pk).exists());self.assertFalse(LoginOTP.objects.filter(phone='09190000000').exists())
 def test_previously_issued_demo_code_rejected_if_demo_disabled(self):
  from django.test import override_settings
  self.send();code=self.client.session['demo_code']
  with override_settings(DEBUG=False,DEMO_OTP=False,RAS_CHECK_SMS_BACKEND=''):
   r=self.verify(code)
  self.assertContains(r,'نامعتبر');self.assertNotIn('_auth_user_id',self.client.session)

class ServiceAccessPolicyTests(TestCase):
 def test_public_pages_stay_public_and_explain_policy(self):
  self.assertEqual(self.client.get('/').status_code,200);self.assertEqual(self.client.get('/about/').status_code,200);self.assertEqual(self.client.get('/articles/').status_code,404)
  r=self.client.get('/');self.assertContains(r,'رایگان · نیازمند ورود');self.assertContains(r,'پرداخت بر اساس مصرف · نیازمند ورود');self.assertContains(r,'پیامک و تماس واقعی هنوز فعال نیستند')
 def test_all_basic_and_special_service_routes_require_login_get_and_post(self):
  paths=['/panel/','/panel/cheques/','/panel/cheques/create/','/panel/cheques/1/edit/','/panel/cheques/1/success/','/panel/watch/','/panel/blacklist/','/panel/blacklist/export/','/panel/blacklist/cheque/1/party/','/panel/blacklist/party/1/','/panel/reminders/1/open/','/panel/reminders/','/rasgiri/','/calculator/']
  for path in paths:
   for method in ('get','post'):
    with self.subTest(path=path,method=method):
     r=getattr(self.client,method)(path);self.assertEqual(r.status_code,302);self.assertTrue(r.url.startswith('/login/?next='))
  self.assertNotIn('ras_draft',self.client.session);self.assertNotIn('cheque_wizard',self.client.session)
 def test_authenticated_basic_free_special_disabled(self):
  user=get_user_model().objects.create_user(username='09120000701');self.client.force_login(user)
  for path in ['/panel/','/panel/cheques/','/panel/cheques/create/','/panel/watch/','/panel/blacklist/','/rasgiri/','/calculator/']:
   with self.subTest(path=path):self.assertEqual(self.client.get(path).status_code,200)
  special=self.client.get('/panel/reminders/');self.assertContains(special,'هنوز فعال نیستند');self.assertContains(special,'هیچ پیامک، تماس، پرداخت یا رزروی انجام نمی‌شود');self.assertEqual(self.client.post('/panel/reminders/').status_code,405)
 def test_login_redirection_preserves_requested_url(self):
  from urllib.parse import parse_qs, urlsplit
  r=self.client.get('/calculator/?q=sample');self.assertEqual(parse_qs(urlsplit(r.url).query)['next'][0],'/calculator/?q=sample')

class DueFollowupTests(TestCase):
 def setUp(self):
  from datetime import date
  from unittest.mock import patch
  from .models import Party
  self.today=date(2026,11,3);self.clock=patch('django.utils.timezone.localdate',return_value=self.today);self.clock.start();self.addCleanup(self.clock.stop)
  self.user=get_user_model().objects.create_user(username='09120000801');self.other=get_user_model().objects.create_user(username='09120000802')
  self.party=Party.objects.create(owner=self.user,name='گیرنده تست',mobile='09121112233');self.client.force_login(self.user)
 def make(self,owner=None,party=None,days=0,registered=True):
  from datetime import timedelta
  return Cheque.objects.create(owner=owner or self.user,party=party,kind='received',status='pending',registered_checked=registered,counterparty='طرف نمونه',issuer='طرف نمونه',beneficiary='نمونه',bank='ملی',serial='ABC',sayad_id='1234567890123456',amount=5000,received_date=self.today,due_date=self.today+timedelta(days=days))
 def answer(self,c,answer):return self.client.post(reverse('due_response',args=[c.pk]),{'answer':answer})
 def choose(self,c,choice):
  response=self.client.post(reverse('choose_followup',args=[c.pk]),{'choice':choice})
  if choice=='service' and response.status_code==302:
   return self.client.post(reverse('select_followup_channels',args=[c.pk,'due']),{'channels':'both'})
  return response
 def prepare(self,c,channel='sms',**data):
  c.refresh_from_db()
  if c.owner_id==self.user.pk and c.unpaid_reported and c.status in ('pending','bounced') and c.followup_choice!='service':self.choose(c,'service')
  return self.client.post(reverse('followup_prepare',args=[channel,c.pk]),data)
 def test_yes_marks_paid_and_audited_and_unread_goes_away(self):
  c=self.make();self.assertEqual(self.client.get('/').context['unread_reminder_count'],1)
  self.assertContains(self.client.get('/'),'آیا چک پاس شده است؟')
  self.answer(c,'yes');c.refresh_from_db();self.assertEqual(c.status,'paid');self.assertFalse(c.unpaid_reported)
  self.assertEqual(c.status_history.count(),1);self.assertEqual(self.answer(c,'yes').status_code,302);self.assertEqual(c.status_history.count(),1)
  self.assertEqual(self.client.get('/').context['unread_reminder_count'],0);self.assertNotContains(self.client.get(reverse('blacklist')),'پاس نشده در سررسید')
 def test_no_adds_blacklist_as_distinct_self_report_not_bounced(self):
  c=self.make(party=self.party);self.answer(c,'no');c.refresh_from_db()
  self.assertTrue(c.unpaid_reported);self.assertEqual(c.status,'pending');self.assertEqual(c.followup_choice,'')
  self.assertNotContains(self.client.get(reverse('blacklist')),'پاس نشده در سررسید (اعلام کاربر)')
  self.assertContains(self.client.get('/'),'خودتان پیگیری می‌کنید')
  self.choose(c,'self');c.refresh_from_db();self.assertEqual(c.followup_choice,'self')
  self.assertNotContains(self.client.get(reverse('blacklist')),'پاس نشده در سررسید (اعلام کاربر)')
  self.choose(c,'service');self.assertContains(self.client.get(reverse('blacklist')),'پاس نشده در سررسید (اعلام کاربر)')
  self.assertNotContains(self.client.get(reverse('blacklist')),'چک برگشتی (اعلام کاربر)')
 def test_service_mode_confirmation_fixed_text_and_never_sends(self):
  from .models import FollowupDraft
  from unittest.mock import patch
  c=self.make(party=self.party);self.answer(c,'no');self.client.post(reverse('registration_response',args=[c.pk]),{'answer':'yes'});self.choose(c,'service')
  r=self.client.get(reverse('blacklist'));self.assertContains(r,'پیامکی');self.assertContains(r,'تلفنی')
  url=reverse('followup_prepare',args=['sms',c.pk]);r=self.client.get(url)
  self.assertContains(r,'value="09121112233"');self.assertContains(r,'برگشت خورده است');self.assertContains(r,'هیچ پیامک یا تماسی ارسال نمی‌شود')
  r=self.prepare(c,recipient_phone='09121112233');self.assertEqual(r.status_code,200);self.assertFalse(FollowupDraft.objects.exists())
  with patch('core.sms_backend.sms_backend',side_effect=AssertionError('must never send')):
   r=self.prepare(c,recipient_phone='۰۹۱۲۱۱۱۲۲۳۳',authorized='on');self.assertEqual(r.status_code,302)
  d=FollowupDraft.objects.get();self.assertEqual(d.channel,'sms');self.assertEqual(d.state,'draft');self.assertEqual(d.recipient_phone,'09121112233');self.assertIn('برگشت خورده است',d.message)
  self.assertEqual(self.prepare(c,'call',recipient_phone='09121112233',authorized='on').status_code,302);d.refresh_from_db();self.assertEqual(d.channel,'sms');self.assertEqual(FollowupDraft.objects.count(),2);self.assertTrue(FollowupDraft.objects.filter(channel='call').exists())
  self.assertContains(self.client.get(reverse('followup_list',args=['call'])),'پیش‌نویس · ارسال نشده')
 def test_missing_phone_and_invalid_callback(self):
  from .models import FollowupDraft
  c=self.make();self.answer(c,'no');self.choose(c,'service');url=reverse('followup_prepare',args=['call',c.pk]);r=self.client.get(url);self.assertContains(r,'شماره همراهی برای پیشنهاد موجود نیست')
  r=self.prepare(c,'call',recipient_phone='1234',authorized='on');self.assertContains(r,'شماره موبایل معتبر ایرانی');self.assertFalse(FollowupDraft.objects.exists())
  self.user.username='not-a-mobile';self.user.save();r=self.prepare(c,'call',recipient_phone='09121112233',authorized='on');self.assertContains(r,'شماره موبایل معتبر برای حساب شما موجود نیست');self.assertFalse(FollowupDraft.objects.exists())
 def test_self_or_paid_invalidates_draft_and_repeated_no_is_safe(self):
  from .models import FollowupDraft
  c=self.make(party=self.party);self.answer(c,'no');self.client.post(reverse('registration_response',args=[c.pk]),{'answer':'yes'});self.prepare(c,recipient_phone='09121112233',authorized='on');draft=FollowupDraft.objects.get()
  self.answer(c,'no');c.refresh_from_db();self.assertEqual(c.followup_choice,'service')
  self.choose(c,'self');draft.refresh_from_db();self.assertEqual(draft.state,'invalidated')
  self.prepare(c,recipient_phone='09121112233',authorized='on');draft.refresh_from_db();self.assertEqual(draft.state,'draft')
  self.answer(c,'yes');draft.refresh_from_db();c.refresh_from_db();self.assertEqual(draft.state,'invalidated');self.assertEqual(c.status,'paid');self.assertFalse(c.unpaid_reported);self.assertEqual(c.followup_choice,'')
 def test_auth_ownership_csrf_date_and_invalid_method(self):
  from django.test import Client
  from .models import FollowupDraft
  c=self.make();foreign=self.make(owner=self.other);future=self.make(days=1);past=self.make(days=-1)
  self.assertEqual(self.answer(foreign,'no').status_code,404);self.assertEqual(self.answer(future,'no').status_code,404);self.assertEqual(self.answer(past,'no').status_code,302)
  self.assertEqual(self.client.get(reverse('due_response',args=[c.pk])).status_code,405)
  self.assertEqual(self.client.post(reverse('due_response',args=[c.pk]),{'answer':'other'}).status_code,404)
  self.assertEqual(self.prepare(foreign,recipient_phone='09121112233',authorized='on').status_code,404)
  self.assertEqual(self.client.get(reverse('followup_prepare',args=['unknown',c.pk])).status_code,404)
  csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.user);self.assertEqual(csrf.post(reverse('due_response',args=[c.pk]),{'answer':'no'}).status_code,403)
  self.client.logout();self.assertEqual(self.client.get(reverse('followup_sms')).status_code,302);self.assertFalse(FollowupDraft.objects.exists())
 def test_list_filters_owner_and_previous_day_remains(self):
  from datetime import timedelta
  c=self.make();other=self.make(owner=self.other);self.answer(c,'no');self.choose(c,'service')
  self.clock.stop();self.clock=__import__('unittest.mock',fromlist=['patch']).patch('django.utils.timezone.localdate',return_value=self.today+timedelta(days=1));self.clock.start();self.addCleanup(self.clock.stop)
  r=self.client.get(reverse('followup_sms'));self.assertEqual(r.context['page_obj'].paginator.count,1);self.assertContains(r,'پیش‌نویس سررسید');self.assertNotContains(r,'ارسال شد')
  self.assertEqual(self.client.get(reverse('followup_call')).status_code,200)
 def test_due_date_or_status_edit_clears_unpaid_and_invalidates(self):
  from .models import FollowupDraft
  c=self.make(party=self.party);self.answer(c,'no');self.client.post(reverse('registration_response',args=[c.pk]),{'answer':'yes'});self.prepare(c,recipient_phone='09121112233',authorized='on');draft=FollowupDraft.objects.get()
  received=jdatetime.date.fromgregorian(date=c.received_date);due=jdatetime.date.fromgregorian(date=c.due_date)
  data={'received_year':received.year,'received_month':received.month,'received_day':received.day,'due_year':due.year,'due_month':due.month,'due_day':due.day,'bank':'ملی','sayad_id':'1234567890123456','serial':'ABC','amount':'5000','issuer':'طرف نمونه','beneficiary':'نمونه','notes':'','status':'paid','registered_checked':'yes'}
  self.assertEqual(self.client.post(reverse('cheque_edit',args=[c.pk]),data).status_code,302);c.refresh_from_db();draft.refresh_from_db();self.assertFalse(c.unpaid_reported);self.assertEqual(draft.state,'invalidated')
 def test_changes_to_party_invalidate_draft(self):
  from .models import FollowupDraft
  c=self.make(party=self.party);self.answer(c,'no');self.client.post(reverse('registration_response',args=[c.pk]),{'answer':'yes'});self.prepare(c,recipient_phone='09121112233',authorized='on');draft=FollowupDraft.objects.get()
  self.client.post(reverse('edit_party',args=[self.party.pk]),{'name':'گیرنده تست','mobile':'09121112244'});draft.refresh_from_db();self.assertEqual(draft.state,'invalidated')
 def test_saved_recipient_review_and_self_requires_csrf(self):
  from django.test import Client
  from .models import FollowupDraft
  c=self.make(party=self.party);self.answer(c,'no');self.prepare(c,recipient_phone='09124445566',authorized='on')
  r=self.client.get(reverse('followup_prepare',args=['sms',c.pk]));self.assertContains(r,'value="09124445566"')
  client=Client(enforce_csrf_checks=True);client.force_login(self.user)
  self.assertEqual(client.post(reverse('choose_followup',args=[c.pk]),{'choice':'self'}).status_code,403)
  self.assertEqual(client.post(reverse('followup_prepare',args=['sms',c.pk]),{'recipient_phone':'09124445566','authorized':'on'}).status_code,403)
  self.assertEqual(FollowupDraft.objects.get().state,'draft')
 def test_blacklist_excel_shows_unpaid_reason(self):
  from io import BytesIO
  from openpyxl import load_workbook
  c=self.make(party=self.party);self.answer(c,'no');self.choose(c,'service')
  r=self.client.get(reverse('blacklist_excel'));book=load_workbook(BytesIO(r.content))
  text=' '.join(str(cell.value) for row in book.active for cell in row if cell.value is not None)
  self.assertIn('پاس نشده در سررسید (اعلام کاربر)',text);self.assertNotIn('چک برگشتی (اعلام کاربر)',text)
 def test_edit_due_date_invalidates_and_identity_change_invalidates(self):
  from .models import FollowupDraft
  from datetime import timedelta
  c=self.make(party=self.party);self.answer(c,'no');self.client.post(reverse('registration_response',args=[c.pk]),{'answer':'yes'});self.prepare(c,recipient_phone='09121112233',authorized='on');draft=FollowupDraft.objects.get()
  def edit(newdue,issuer='طرف نمونه'):
   a=jdatetime.date.fromgregorian(date=c.received_date);b=jdatetime.date.fromgregorian(date=newdue)
   return self.client.post(reverse('cheque_edit',args=[c.pk]),{'received_year':a.year,'received_month':a.month,'received_day':a.day,'due_year':b.year,'due_month':b.month,'due_day':b.day,'bank':'ملی','sayad_id':'1234567890123456','serial':'ABC','amount':'5000','issuer':issuer,'beneficiary':'نمونه','notes':'','status':'pending','registered_checked':'yes'})
  self.assertEqual(edit(self.today,issuer='نام متفاوت').status_code,302);c.refresh_from_db();draft.refresh_from_db();self.assertIsNone(c.party);self.assertTrue(c.unpaid_reported);self.assertEqual(draft.state,'invalidated')
  self.prepare(c,recipient_phone='09121112233',authorized='on');self.assertEqual(edit(self.today+timedelta(days=1),issuer='نام متفاوت').status_code,302);c.refresh_from_db();draft.refresh_from_db();self.assertFalse(c.unpaid_reported);self.assertEqual(draft.state,'invalidated')

class ChequeFlowTests(TestCase):
 def setUp(self):
  self.user=get_user_model().objects.create_user(username='09120000900');self.client.force_login(self.user)
  session=self.client.session;session['cheque_wizard']={'step':4,'color_checked':'yes','credit_checked':'yes','registered_checked':'no'};session.save()
  self.base={'action':'save','received_year':'1405','received_month':'8','received_day':'1','due_year':'1405','due_month':'9','due_day':'1','bank':'ملی','sayad_id':'1234567890123456','serial':'A','amount':'10000','spending_owner_phone':'09120000000'}
 def post(self,**kwargs):return self.client.post(reverse('cheque_create'),{**self.base,**kwargs})
 def test_initial_hidden_and_required_selections(self):
  r=self.client.get(reverse('cheque_create')+'?continue=1');self.assertNotContains(r,'شخص یا شرکت مرتبط');self.assertContains(r,'لطفاً انتخاب کنید');self.assertContains(r,'id="receiving-details" hidden');self.assertContains(r,'id="spending-details" hidden')
  r=self.post();self.assertEqual(r.status_code,200);self.assertFalse(Cheque.objects.exists());self.assertIn('receiving_type',r.context['form'].errors);self.assertIn('spending_type',r.context['form'].errors)
 def test_self_and_undecided_records_and_stale_fields_not_saved(self):
  r=self.post(receiving_type='received',receiving_source='self',self_phone='۰۹۱۲۳۴۵۶۷۸۹',issuer='نباید ذخیره شود',other_phone_1='09122223333',spending_type='undecided',spending_destination='other',beneficiary='نباید ذخیره شود')
  self.assertEqual(r.status_code,302);c=Cheque.objects.get();self.assertEqual(c.kind,'received');self.assertEqual(c.receiving_source,'self');self.assertEqual(c.issuer,'چک برای خودم می‌باشد');self.assertEqual(c.receiving_phones,['09123456789']);self.assertEqual(c.spending_destination,'undecided');self.assertEqual(c.beneficiary,'هنوز تصمیم نگرفتم');self.assertIsNone(c.party_id)
 def test_other_multiple_numbers_and_other_destination(self):
  r=self.post(receiving_type='received',receiving_source='other',issuer='علی',other_phone_1='۰۲۱۱۲۳۴۵۶۷۸',other_phone_2='۰۹۱۲۳۴۵۶۷۸۹',other_phone_3='09123456789',spending_type='payment',spending_destination='other',beneficiary='مریم')
  self.assertEqual(r.status_code,302);c=Cheque.objects.get();self.assertEqual(c.receiving_phones,['02112345678','09123456789']);self.assertEqual(c.issuer,'علی');self.assertEqual(c.beneficiary,'مریم');self.assertEqual(c.spending_destination,'other')
  c.unpaid_reported=True;c.followup_choice='service';c.save();r=self.client.get(reverse('followup_prepare',args=['sms',c.pk]));self.assertContains(r,'value="09123456789"');self.assertNotContains(r,'value="02112345678"')
 def test_optional_numbers_invalid_selected_numbers_and_names(self):
  r=self.post(receiving_type='received',receiving_source='other',spending_type='payment',spending_destination='other',other_phone_1='123')
  self.assertEqual(r.status_code,200);form=r.context['form'];self.assertIn('issuer',form.errors);self.assertIn('beneficiary',form.errors);self.assertIn('other_phone_1',form.errors);self.assertFalse(Cheque.objects.exists())
  r=self.post(receiving_type='received',receiving_source='other',issuer='علی',spending_type='payment',spending_destination='self');self.assertEqual(r.status_code,200);self.assertIn('other_phone_1',r.context['form'].errors);self.assertFalse(Cheque.objects.exists());r=self.post(receiving_type='received',receiving_source='other',issuer='علی',other_phone_1='09123456789',spending_type='payment',spending_destination='self');self.assertEqual(r.status_code,302);c=Cheque.objects.get();self.assertEqual(c.receiving_phones,['09123456789']);self.assertEqual(c.beneficiary,'به خودم خرج می‌کنم');self.assertEqual(c.kind,'received')
 def test_invalid_options_and_missing_radios_rejected(self):
  self.assertEqual(self.post(receiving_type='received',spending_type='payment').status_code,200);self.assertFalse(Cheque.objects.exists())
  self.assertEqual(self.post(receiving_type='other',receiving_source='self',spending_type='undecided').status_code,200);self.assertFalse(Cheque.objects.exists())
 def test_no_account_cross_link_or_self_phone_followup(self):
  self.post(receiving_type='received',receiving_source='self',self_phone='09123456789',spending_type='undecided');c=Cheque.objects.get();c.unpaid_reported=True;c.followup_choice='service';c.save()
  r=self.client.get(reverse('followup_prepare',args=['sms',c.pk]));self.assertNotContains(r,'value="09123456789"')
 def test_back_restores_choice_and_multiple_numbers(self):
  data={**self.base,'action':'back','receiving_type':'received','receiving_source':'other','issuer':'علی','other_phone_1':'09123456789','other_phone_2':'09111111111','spending_type':'undecided'}
  self.client.post(reverse('cheque_create'),data);self.client.post(reverse('cheque_create'),{'action':'next'});r=self.client.get(reverse('cheque_create')+'?continue=1')
  self.assertContains(r,'value="09111111111"');self.assertContains(r,'id="receiving-details" >');self.assertContains(r,'id="spending-details" hidden')
 def test_associated_person_supersedes_cheque_phones(self):
  from .models import Party
  self.post(receiving_type='received',receiving_source='other',issuer='علی',other_phone_1='09123456789',spending_type='undecided');c=Cheque.objects.get()
  party=Party.objects.create(owner=self.user,name='دیگری',mobile='');c.party=party;c.unpaid_reported=True;c.followup_choice='service';c.save()
  r=self.client.get(reverse('followup_prepare',args=['sms',c.pk]));self.assertNotContains(r,'value="09123456789"');self.assertContains(r,'شماره همراهی برای پیشنهاد موجود نیست')
 def test_edit_issuer_clears_phone_and_invalidates_draft(self):
  from .models import FollowupDraft
  self.post(receiving_type='received',receiving_source='other',issuer='علی',other_phone_1='09123456789',spending_type='undecided');c=Cheque.objects.get();c.unpaid_reported=True;c.followup_choice='service';c.save()
  self.client.post(reverse('followup_prepare',args=['sms',c.pk]),{'recipient_phone':'09123456789','authorized':'on'})
  data={'received_year':'1405','received_month':'8','received_day':'1','due_year':'1405','due_month':'9','due_day':'1','bank':'ملی','sayad_id':'1234567890123456','serial':'A','amount':'10000','issuer':'حسن','beneficiary':'هنوز تصمیم نگرفتم','status':'pending','registered_checked':'no'}
  self.assertEqual(self.client.post(reverse('cheque_edit',args=[c.pk]),data).status_code,302);c.refresh_from_db();self.assertEqual(c.receiving_phones,[]);self.assertEqual(c.receiving_source,'');self.assertEqual(FollowupDraft.objects.get().state,'invalidated')

class ChequeColorWarningTests(TestCase):
 def setUp(self):
  self.user=get_user_model().objects.create_user(username='09120000910');self.client.force_login(self.user)
 def test_color_guide_shows_caveat_and_official_source(self):
  r=self.client.get(reverse('cheque_create')+'?continue=1')
  for text in ('نکته: رنگ‌های چک','قرمز:','قهوه‌ای:','نارنجی:','زرد:','سفید:','مبلغ تعهد برگشتی نیز می‌تواند','cbi.ir/showitem/24884.aspx'):
   self.assertContains(r,text)
  self.assertNotContains(r,'id="color-warning-dialog"')
 def test_no_shows_modal_once_and_preserves_choice(self):
  self.client.post(reverse('cheque_create'),{'action':'choose','choice':'no'})
  r=self.client.get(reverse('cheque_create')+'?continue=1');self.assertContains(r,'id="color-warning-dialog"');self.assertContains(r,'توجه مهم!');self.assertContains(r,'متوجه شدم');self.assertEqual(r.context['choice'],'no')
  self.assertNotContains(self.client.get(reverse('cheque_create')+'?continue=1'),'id="color-warning-dialog"')
  self.assertEqual(self.client.post(reverse('cheque_create'),{'action':'next'}).status_code,302);self.assertEqual(self.client.get(reverse('cheque_create')+'?continue=1').context['step'],2)
 def test_yes_and_later_stages_no_do_not_show_first_stage_popup(self):
  self.client.post(reverse('cheque_create'),{'action':'choose','choice':'yes'});self.assertNotContains(self.client.get(reverse('cheque_create')+'?continue=1'),'id="color-warning-dialog"')
  self.client.post(reverse('cheque_create'),{'action':'next'});self.client.post(reverse('cheque_create'),{'action':'choose','choice':'no'});r=self.client.get(reverse('cheque_create')+'?continue=1');self.assertEqual(r.context['step'],2);self.assertContains(r,'برای بررسی وضعیت اعتباری صادر کننده، از سامانه صیاد بانک مرکزی استفاده کنید');self.assertNotContains(r,'بررسی دقیق وضعیت رنگی چک برای جلوگیری از مشکلات آینده ضروری است.')
 def test_no_javascript_dismiss_and_logout_csrf(self):
  from django.test import Client
  self.client.post(reverse('cheque_create'),{'action':'choose','choice':'no'});r=self.client.get(reverse('cheque_create')+'?continue=1');self.assertContains(r,'value="dismiss_color_warning"')
  self.assertEqual(self.client.post(reverse('cheque_create'),{'action':'dismiss_color_warning'}).status_code,302);self.assertEqual(self.client.get(reverse('cheque_create')+'?continue=1').context['choice'],'no')
  c=Client(enforce_csrf_checks=True);c.force_login(self.user);self.assertEqual(c.post(reverse('cheque_create'),{'action':'choose','choice':'no'}).status_code,403)
 def test_select_yes_or_reset_clears_pending_modal(self):
  self.client.post(reverse('cheque_create'),{'action':'choose','choice':'no'});self.client.post(reverse('cheque_create'),{'action':'choose','choice':'yes'});self.assertNotContains(self.client.get(reverse('cheque_create')+'?continue=1'),'id="color-warning-dialog"')
  self.client.post(reverse('cheque_create'),{'action':'choose','choice':'no'});self.client.post(reverse('cheque_create'),{'action':'reset'});self.assertNotContains(self.client.get(reverse('cheque_create')+'?continue=1'),'id="color-warning-dialog"')

class ChequeCreditWarningTests(TestCase):
 def setUp(self):
  self.user=get_user_model().objects.create_user(username='09120000911');self.client.force_login(self.user)
  session=self.client.session;session['cheque_wizard']={'step':2,'color_checked':'yes'};session.save()
 def choose(self,choice):return self.client.post(reverse('cheque_create'),{'action':'choose','choice':choice})
 def test_no_shows_credit_warning_once_and_keeps_selection(self):
  self.choose('no');r=self.client.get(reverse('cheque_create')+'?continue=1')
  self.assertEqual(r.context['step'],2);self.assertEqual(r.context['choice'],'no')
  for text in ('id="color-warning-dialog"','توجه مهم!','حتماً بررسی کن، نگی نگفتیا!','برای بررسی وضعیت اعتباری صادر کننده، از سامانه صیاد بانک مرکزی استفاده کنید','متوجه شدم'):self.assertContains(r,text)
  self.assertNotContains(r,'بررسی دقیق وضعیت رنگی چک برای جلوگیری از مشکلات آینده ضروری است.')
  self.assertNotContains(self.client.get(reverse('cheque_create')+'?continue=1'),'id="color-warning-dialog"')
  self.client.post(reverse('cheque_create'),{'action':'next'});self.assertEqual(self.client.get(reverse('cheque_create')+'?continue=1').context['step'],3)
 def test_yes_or_later_stage_no_does_not_trigger_credit_warning(self):
  self.choose('yes');self.assertNotContains(self.client.get(reverse('cheque_create')+'?continue=1'),'id="color-warning-dialog"')
  self.client.post(reverse('cheque_create'),{'action':'next'});self.choose('no');r=self.client.get(reverse('cheque_create')+'?continue=1');self.assertEqual(r.context['step'],3);self.assertNotContains(r,'id="color-warning-dialog"')
 def test_repeat_no_and_fallback_post(self):
  for i in range(2):
   self.choose('no');r=self.client.get(reverse('cheque_create')+'?continue=1');self.assertContains(r,'id="color-warning-dialog"');self.assertContains(r,'value="dismiss_color_warning"');self.client.post(reverse('cheque_create'),{'action':'dismiss_color_warning'});self.assertEqual(self.client.get(reverse('cheque_create')+'?continue=1').context['choice'],'no')
 def test_yes_or_reset_clears_pending_credit_warning(self):
  self.choose('no');self.choose('yes');self.assertNotContains(self.client.get(reverse('cheque_create')+'?continue=1'),'id="color-warning-dialog"')
  self.choose('no');self.client.post(reverse('cheque_create'),{'action':'reset'});self.assertNotContains(self.client.get(reverse('cheque_create')+'?continue=1'),'id="color-warning-dialog"')

class DashboardNotesTests(TestCase):
 def setUp(self):
  from datetime import date
  self.user=get_user_model().objects.create_user(username='09120000920');self.other=get_user_model().objects.create_user(username='09120000921');self.client.force_login(self.user)
  self.note='بابت خرید کالا\nتسویه مرحله اول <script>alert(1)</script>'
  self.cheque=Cheque.objects.create(owner=self.user,kind='received',counterparty='خودم',issuer='علی',beneficiary='رضا',amount=1000,due_date=date(2026,12,1),notes=self.note,status='pending')
  Cheque.objects.create(owner=self.other,kind='received',counterparty='دیگری',amount=100,due_date=date(2026,12,1),notes='شرح محرمانه حساب دیگر')
 def test_last_column_shows_only_owned_notes_escaped_and_keeps_filter(self):
  r=self.client.get(reverse('panel'));self.assertContains(r,'<th>شرح چک</th>',html=True);self.assertNotContains(r,'<th>وضعیت چک</th>',html=True);self.assertContains(r,'بابت خرید کالا');self.assertContains(r,'&lt;script&gt;alert(1)&lt;/script&gt;');self.assertNotContains(r,'<script>alert(1)</script>');self.assertNotContains(r,'شرح محرمانه حساب دیگر')
  r=self.client.get(reverse('panel'),{'status':'pending'});self.assertContains(r,'بابت خرید کالا');self.assertEqual(r.context['total'],1)
  self.assertEqual(self.client.get(reverse('panel'),{'status':'paid'}).context['total'],0)
  self.assertContains(self.client.get(reverse('cheques')),'<th>وضعیت چک</th>',html=True)
 def test_empty_notes_display_dash(self):
  self.cheque.notes='';self.cheque.save(update_fields=['notes']);self.assertContains(self.client.get(reverse('panel')),'<td class="dashboard-notes">—</td>',html=True)
 def test_unauthenticated_cannot_view_dashboard(self):
  self.client.logout();self.assertEqual(self.client.get(reverse('panel')).status_code,302)

class RasBankColumnTests(TestCase):
 def setUp(self):
  from datetime import date
  self.user=get_user_model().objects.create_user(username='09120000930');self.other=get_user_model().objects.create_user(username='09120000931');self.client.force_login(self.user)
  self.cheque=Cheque.objects.create(owner=self.user,kind='received',counterparty='نمونه',issuer='علی',beneficiary='رضا',amount=30000,received_date=date(2026,11,1),due_date=date(2026,12,1),bank='بانک ملت')
  self.base={'received':['1405/01/01','1405/01/01'],'due':['1405/01/31','1405/02/30'],'amount':['100','200'],'bank':['بانک ملی','بانک ملت'],'source':['','']}
 def test_headers_and_import_owned_bank(self):
  r=self.client.get(reverse('rasgiri'));self.assertContains(r,'<th>مبلغ چک (تومان)</th><th>نام بانک</th>',count=2);self.assertContains(r,'بانک ملت')
  r=self.client.post(reverse('rasgiri'),{'action':'import','received':[''],'due':[''],'amount':[''],'bank':[''],'source':[''],'selected':[str(self.cheque.pk)]})
  self.assertEqual(r.status_code,200);self.assertEqual(self.client.session['ras_draft'][0]['bank'],'بانک ملت');self.assertContains(r,'value="بانک ملت"')
 def test_bank_persists_in_all_calculation_paths_and_optional_old_posts(self):
  from .models import RasCalculation
  data={**self.base,'action':'calc'};r=self.client.post(reverse('rasgiri'),data);self.assertContains(r,'۵۰.۰۰ روز');self.assertContains(r,'value="بانک ملی"');self.assertEqual(self.client.session['ras_draft'][0]['bank'],'بانک ملی')
  data['action']='preview';r=self.client.post(reverse('rasgiri'),data);self.assertContains(r,'نام بانک');self.assertContains(r,'بانک ملی');self.assertContains(r,'بانک ملت')
  data['action']='save';self.client.post(reverse('rasgiri'),data);self.assertEqual(RasCalculation.objects.get(owner=self.user).rows[1]['bank'],'بانک ملت')
  data['action']='download';r=self.client.post(reverse('rasgiri'),data);self.assertEqual(r.status_code,200);self.assertEqual(r['Content-Type'],'application/pdf');self.assertTrue(r.content.startswith(b'%PDF'))
  del data['bank'];data['action']='calc';r=self.client.post(reverse('rasgiri'),data);self.assertContains(r,'۵۰.۰۰ روز');self.assertEqual(self.client.session['ras_draft'][0]['bank'],'')
 def test_add_remove_and_import_preserve_manual_banks(self):
  data={**self.base,'action':'addrow'};self.client.post(reverse('rasgiri'),data);self.assertEqual([r['bank'] for r in self.client.session['ras_draft']],['بانک ملی','بانک ملت',''])
  data['action']='remove:0';self.client.post(reverse('rasgiri'),data);self.assertEqual(self.client.session['ras_draft'][0]['bank'],'بانک ملت')
  data={**self.base,'action':'import','selected':[str(self.cheque.pk)]};self.client.post(reverse('rasgiri'),data);self.assertEqual([r['bank'] for r in self.client.session['ras_draft']],['بانک ملی','بانک ملت','بانک ملت'])
 def test_bank_only_row_is_not_silently_discarded(self):
  from .ras_views import calculate
  result,errors=calculate([{'received':'','due':'','amount':'','bank':'ملی'}]);self.assertIsNone(result);self.assertIn('ردیف 1',errors[0])
 def test_invalid_column_lengths_and_long_bank_are_rejected(self):
  data={**self.base,'action':'calc','bank':['ملی']};r=self.client.post(reverse('rasgiri'),data);self.assertContains(r,'اطلاعات جدول ناقص است.')
  data={**self.base,'action':'calc','bank':['الف'*101,'ملت']};r=self.client.post(reverse('rasgiri'),data);self.assertContains(r,'یکی از ورودی‌ها بیش از حد طولانی است.')
 def test_html_is_escaped_in_form_and_receipt(self):
  data={**self.base,'action':'preview','bank':['<script>x</script>','بانک ملت']};r=self.client.post(reverse('rasgiri'),data);self.assertNotContains(r,'<script>x</script>');self.assertContains(r,'&lt;script&gt;x&lt;/script&gt;')
 def test_pdf_includes_bank_and_wraps_long_text_across_pages(self):
  from unittest.mock import patch
  from .ras_views import calculate,pdf_receipt,visual
  rows=[{'received':'1405/01/01','due':'1405/01/02','amount':'1','bank':'بانک ملی'} for i in range(65)];rows[0]['bank']='بانک'+'الف'*95
  result,errors=calculate(rows);self.assertFalse(errors)
  with patch('core.ras_views.canvas.Canvas') as Canvas:
   pdf_receipt(result);c=Canvas.return_value;drawn=[call.args[2] for call in c.drawCentredString.call_args_list];self.assertIn(visual('بانک ملی'),drawn);self.assertIn(visual('نام بانک'),drawn);self.assertGreater(c.showPage.call_count,1)

class WatchBankNotesTests(TestCase):
 def setUp(self):
  from datetime import date
  self.user=get_user_model().objects.create_user(username='09120000940');self.other=get_user_model().objects.create_user(username='09120000941');self.client.force_login(self.user)
  self.cheque=Cheque.objects.create(owner=self.user,kind='received',counterparty='آزمایش',issuer='علی',beneficiary='خودم',amount=1500000,received_date=date(2026,10,1),due_date=date(2026,12,1),bank='بانک ملت',notes='بابت خرید\n<script>alert(1)</script>',status='paid')
  Cheque.objects.create(owner=self.other,kind='received',counterparty='دیگری',amount=100,received_date=date(2026,10,1),due_date=date(2026,12,1),bank='نام بانک محرمانه',notes='شرح محرمانه')
 def test_columns_values_privacy_and_escaping(self):
  r=self.client.get(reverse('watch'));self.assertContains(r,'<th>مبلغ (تومان)</th><th>نام بانک</th><th>شرح چک</th>',html=True);self.assertNotContains(r,'<th>وضعیت</th>',html=True)
  self.assertContains(r,'بانک ملت');self.assertContains(r,'بابت خرید');self.assertContains(r,'&lt;script&gt;alert(1)&lt;/script&gt;');self.assertNotContains(r,'<script>alert(1)</script>');self.assertNotContains(r,'شرح محرمانه');self.assertNotContains(r,'نام بانک محرمانه')
  self.assertEqual(r.context['page_obj'].paginator.count,1);self.assertEqual(r.context['page_obj'][0].status,'paid')
 def test_empty_fields_and_empty_list_colspan(self):
  self.cheque.bank='';self.cheque.notes='';self.cheque.save(update_fields=['bank','notes']);r=self.client.get(reverse('watch'));self.assertContains(r,'<td>—</td><td class="watch-notes">—</td>',html=True)
  self.cheque.delete();self.assertContains(self.client.get(reverse('watch')),'colspan="10"')
 def test_search_and_date_filter_preserved(self):
  j=jdatetime.date.fromgregorian(date=self.cheque.due_date).strftime('%Y/%m/%d')
  r=self.client.get(reverse('watch'),{'q':'علی','day':j});self.assertContains(r,'بانک ملت');self.assertEqual(r.context['page_obj'].paginator.count,1)
  r=self.client.get(reverse('watch'),{'q':'نام دیگر'});self.assertEqual(r.context['page_obj'].paginator.count,0)
 def test_guest_redirected(self):
  self.client.logout();self.assertEqual(self.client.get(reverse('watch')).status_code,302)

class CalculatorBankColumnTests(TestCase):
 def setUp(self):
  from datetime import date
  self.user=get_user_model().objects.create_user(username='09120000950');self.other=get_user_model().objects.create_user(username='09120000951');self.client.force_login(self.user)
  self.cheque=Cheque.objects.create(owner=self.user,kind='received',counterparty='نمونه',issuer='علی',beneficiary='خودم',amount=1500000,received_date=date(2026,10,1),due_date=date(2026,12,1),sayad_id='1234567890123456',serial='A1',bank='بانک ملت')
  Cheque.objects.create(owner=self.other,kind='received',counterparty='دیگری',amount=100,received_date=date(2026,10,1),due_date=date(2026,12,1),bank='بانک محرمانه')
 def test_bank_column_after_amount_no_sayad_column(self):
  r=self.client.get(reverse('calculator'));self.assertContains(r,'<th>مبلغ (تومان)</th><th>نام بانک</th>',html=True);self.assertNotContains(r,'<th>شناسه صیادی</th>',html=True);self.assertContains(r,'بانک ملت');self.assertNotContains(r,'بانک محرمانه');self.assertNotContains(r,'۱۲۳۴۵۶۷۸۹۰۱۲۳۴۵۶')
 def test_blank_bank_and_existing_selection_and_search(self):
  self.cheque.bank='';self.cheque.save(update_fields=['bank']);r=self.client.get(reverse('calculator'));self.assertContains(r,'<td>—</td>',html=True)
  r=self.client.post(reverse('calculator'),{'action':'add','selected':[self.cheque.pk]});self.assertEqual(r.context['initial_total'],'1500000')
  r=self.client.get(reverse('calculator'),{'q':'1234567890123456'});self.assertEqual(r.context['page_obj'].paginator.count,1)
 def test_empty_list_colspan_and_guest(self):
  self.cheque.delete();self.assertContains(self.client.get(reverse('calculator')),'colspan="10"')
  self.client.logout();self.assertEqual(self.client.get(reverse('calculator')).status_code,302)

class BlacklistChequeColumnsTests(TestCase):
 def setUp(self):
  from datetime import date
  self.user=get_user_model().objects.create_user(username='09120000960');self.other=get_user_model().objects.create_user(username='09120000961');self.client.force_login(self.user)
  self.base={'kind':'received','counterparty':'آزمایش','issuer':'علی','beneficiary':'رضا','received_date':date(2026,10,1),'due_date':date(2026,12,1),'sayad_id':'1234567890123456','amount':1500000}
  self.unpaid=Cheque.objects.create(owner=self.user,**self.base,registered_checked=False,registration_followup_choice='service',unpaid_reported=True,notes='بابت خرید\n<script>alert(1)</script>')
  self.bounced=Cheque.objects.create(owner=self.user,**self.base,status='bounced',registered_checked=True,notes='')
  Cheque.objects.create(owner=self.other,**self.base,notes='اطلاعات محرمانه')
 def top(self,r):return r.content.decode().split('<table class="cheque-table black-cheque-table">',1)[1].split('</table>',1)[0]
 def test_exact_column_order_and_values(self):
  r=self.client.get(reverse('blacklist'));table=self.top(r)
  import re
  headers=re.findall(r'<th>(.*?)</th>',table)
  self.assertEqual(headers,['ردیف','شماره یکتای چک','چک‌های ثبت نشده','چک‌های برگشت خورده','از کی گرفتی','به کی می‌خواهی خرجش کنی','شناسه صیادی','تاریخ دریافت چک','تاریخ سررسید','مبلغ (تومان)','شرح چک'])
  self.assertIn('ثبت نشده',table);self.assertNotIn('تأیید نشده / بررسی نشده',table);self.assertIn('تأیید شده (اعلام شما)',table);self.assertIn('برگشتی (اعلام شما)',table);self.assertIn('پاس‌نشده (اعلام شما)',table);self.assertIn('برگشت اعلام نشده',table)
  self.assertIn('۱٬۵۰۰٬۰۰۰',table);self.assertIn('بابت خرید',table);self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;',table);self.assertNotIn('<script>alert(1)</script>',table);self.assertNotIn('اطلاعات محرمانه',r.content.decode());self.assertIn('<td class="black-cheque-notes">—</td>',table)
  self.assertContains(r,'پاس‌نشدن به معنی برگشت رسمی بانکی نیست')
 def test_filters_and_existing_party_assign_links_remain(self):
  r=self.client.get(reverse('blacklist'),{'filter':'bounced'});self.assertEqual(r.context['filtered_count'],1);self.assertEqual(r.context['page_obj'][0].pk,self.bounced.pk);self.assertContains(r,reverse('assign_party',args=[self.unpaid.pk]))
  r=self.client.get(reverse('blacklist'),{'filter':'unregistered'});self.assertEqual(r.context['filtered_count'],1);self.assertEqual(r.context['page_obj'][0].pk,self.unpaid.pk)
 def test_empty_table_colspan(self):
  self.unpaid.delete();self.bounced.delete();self.assertContains(self.client.get(reverse('blacklist')),'colspan="11"')
 def test_guest_cannot_access(self):
  self.client.logout();self.assertEqual(self.client.get(reverse('blacklist')).status_code,302)

class UnpaidRegistrationAndPersonalReminderTests(DueFollowupTests):
 def register(self,c,answer):return self.client.post(reverse('registration_response',args=[c.pk]),{'answer':answer})
 def reason(self,c,value=''):return self.client.post(reverse('registration_reason',args=[c.pk]),{'reason':value})
 def schedule(self,c,date,time):return self.client.post(reverse('schedule_self_followup',args=[c.pk]),{'date':date,'time':time})
 def future_input(self):
  import jdatetime
  from datetime import timedelta
  from django.utils import timezone
  local=timezone.localtime(timezone.now()+timedelta(days=2))
  return jdatetime.date.fromgregorian(date=local.date()).strftime('%Y/%m/%d'),local.strftime('%H:%M')
 def test_yes_and_no_registration_are_separate_from_payment(self):
  c=self.make(registered=False);self.answer(c,'no');self.choose(c,'self');c.refresh_from_db();self.assertEqual(c.followup_choice,'self')
  self.register(c,'yes');c.refresh_from_db();self.assertTrue(c.registered_checked);self.assertTrue(c.unpaid_reported);self.assertEqual(c.status,'pending')
  self.register(c,'no');c.refresh_from_db();self.assertFalse(c.registered_checked);self.assertFalse(c.registration_reason_recorded)
  self.choose(c,'service');self.reason(c,'بانک نیاز به اصلاح دارد');c.refresh_from_db();self.assertTrue(c.registration_reason_recorded)
  self.assertContains(self.client.get(reverse('blacklist')),'علت اعلام‌شده: بانک نیاز به اصلاح دارد')
 def test_optional_reason_and_old_unpaid_can_continue_after_due(self):
  from datetime import timedelta
  c=self.make();self.answer(c,'no');self.clock.stop();self.clock=__import__('unittest.mock',fromlist=['patch']).patch('django.utils.timezone.localdate',return_value=self.today+timedelta(days=1));self.clock.start();self.addCleanup(self.clock.stop)
  self.assertNotContains(self.client.get(reverse('blacklist')),'ادامه / ویرایش پیگیری');self.register(c,'no');self.reason(c);c.refresh_from_db();self.assertTrue(c.registration_reason_recorded);self.assertEqual(c.registration_reason,'')
  self.assertContains(self.client.get(reverse('unpaid_review',args=[c.pk])),'خودتان پیگیری می‌کنید')
 def test_scheduled_reminder_counter_read_reschedule_and_cancel(self):
  from .models import SelfFollowupReminder
  from django.utils import timezone
  from datetime import timedelta
  c=self.make();self.answer(c,'no');r=self.choose(c,'self')
  self.assertIn('#due-reminders',r.url);self.assertFalse(SelfFollowupReminder.objects.filter(cheque=c).exists())
  # Existing optional reminders are preserved and may be managed without being required.
  date,time=self.future_input();self.assertEqual(self.schedule(c,date,time).status_code,302)
  reminder=SelfFollowupReminder.objects.get(cheque=c);reminder.scheduled_for=timezone.now()-timedelta(minutes=1);reminder.save()
  self.assertEqual(self.client.post(reverse('open_self_reminder',args=[c.pk])).status_code,302);reminder.refresh_from_db();self.assertIsNotNone(reminder.read_at)
  self.choose(c,'service');reminder.refresh_from_db();self.assertIsNotNone(reminder.cancelled_at)
 def test_schedule_validation_and_timezone(self):
  from .models import SelfFollowupReminder
  from django.utils import timezone
  c=self.make();self.answer(c,'no');self.register(c,'yes');self.choose(c,'self')
  for date,time in [('۱۴۰۵/۱۳/۰۱','10:00'),('1404/01/01','10:00'),('abc','14:30'),('1408/01/01','25:00')]:
   self.assertEqual(self.schedule(c,date,time).status_code,200)
  self.assertFalse(SelfFollowupReminder.objects.exists());date,time=self.future_input();date=date.translate(str.maketrans('0123456789','۰۱۲۳۴۵۶۷۸۹'))
  self.assertEqual(self.schedule(c,date,time).status_code,302);rem=SelfFollowupReminder.objects.get();self.assertEqual(timezone.localtime(rem.scheduled_for).strftime('%H:%M'),time)
 def test_owner_methods_csrf_and_paid_cheques(self):
  from django.test import Client
  c=self.make();self.answer(c,'no');foreign=self.make(owner=self.other);foreign.unpaid_reported=True;foreign.save()
  for name in ['registration_response','registration_reason','unpaid_review','schedule_self_followup','open_self_reminder']:
   path=reverse(name,args=[foreign.pk]);self.assertEqual(self.client.get(path).status_code,405 if name in ('registration_response','registration_reason','open_self_reminder') else 404);self.assertEqual(self.client.post(path,{'answer':'yes'}).status_code,404 if name!='unpaid_review' else 405)
  csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.user)
  for name in ['registration_response','registration_reason','schedule_self_followup','open_self_reminder']:
   self.assertEqual(csrf.post(reverse(name,args=[c.pk]),{'answer':'yes'}).status_code,403)
  self.client.logout();self.assertEqual(self.client.get(reverse('unpaid_review',args=[c.pk])).status_code,302)
 def test_focus_selects_correct_blacklist_page(self):
  for i in range(22):self.make(registered=False)
  c=self.make();self.answer(c,'no');self.register(c,'yes');r=self.choose(c,'service');page=self.client.get(r.url)
  self.assertContains(page,reverse('followup_prepare',args=['sms',c.pk]))

class PostgreSQLImportSafetyTests(TestCase):
 def test_refuses_nonempty_target_before_deleting_seed(self):
  from io import StringIO
  from pathlib import Path
  from tempfile import TemporaryDirectory
  from django.core.management import call_command, CommandError
  from django.db import connection
  from .models import IranianHoliday
  if connection.vendor != 'postgresql':self.skipTest('PostgreSQL-specific import')
  get_user_model().objects.create_user(username='09000009871')
  before=IranianHoliday.objects.count()
  with TemporaryDirectory() as d:
   fixture=Path(d)/'data.json';fixture.write_text('[]',encoding='utf-8')
   with self.assertRaises(CommandError):call_command('import_legacy_fixture',str(fixture),confirm_empty_dedicated_db=True,stdout=StringIO())
  self.assertEqual(IranianHoliday.objects.count(),before)
 def test_requires_explicit_confirmation_and_safe_fixture(self):
  from io import StringIO
  from pathlib import Path
  from tempfile import TemporaryDirectory
  from django.core.management import call_command, CommandError
  from django.db import connection
  if connection.vendor != 'postgresql':self.skipTest('PostgreSQL-specific import')
  with TemporaryDirectory() as d:
   fixture=Path(d)/'data.json';fixture.write_text('[{"model":"sessions.session","fields":{}}]',encoding='utf-8')
   with self.assertRaises(CommandError):call_command('import_legacy_fixture',str(fixture),stdout=StringIO())
   with self.assertRaises(CommandError):call_command('import_legacy_fixture',str(fixture),confirm_empty_dedicated_db=True,stdout=StringIO())

class RequestedUpdatesTests(TestCase):
 def setUp(self):
  from datetime import timedelta
  from django.utils import timezone
  self.today=timezone.localdate();self.user=get_user_model().objects.create_user(username='09000009901');self.other=get_user_model().objects.create_user(username='09000009902');self.client.force_login(self.user)
  self.c=Cheque.objects.create(owner=self.user,kind='received',counterparty='نمونه',issuer='علی',beneficiary='رضا',amount=12500,due_date=self.today+timedelta(days=2),registered_checked=False,serial='ZZ1',sayad_id='0011223344556677')
 def test_formatted_sayad_is_normalized_and_phone_required(self):
  from .forms import ChequeCreateForm
  base={'received_year':'1405','received_month':'8','received_day':'1','due_year':'1405','due_month':'9','due_day':'1','bank':'ملی','sayad_id':'۰۰۱۱ ۲۲۳۳ ۴۴۵۵ ۶۶۷۷','serial':'A','amount':'10000','receiving_type':'received','receiving_source':'self','self_phone':'۰۹۱۲۳۴۵۶۷۸۹','spending_type':'payment','spending_destination':'self'}
  f=ChequeCreateForm(base,user=self.user);self.assertTrue(f.is_valid(),f.errors);self.assertEqual(f.cleaned_data['sayad_id'],'0011223344556677');self.assertEqual(f.cleaned_data['issuer'],'چک برای خودم می‌باشد');self.assertEqual(f.cleaned_data['beneficiary'],'به خودم خرج می‌کنم')
  base['self_phone']='';f=ChequeCreateForm(base,user=self.user);self.assertFalse(f.is_valid());self.assertIn('self_phone',f.errors)
  base.update(receiving_source='other',issuer='نمونه');f=ChequeCreateForm(base,user=self.user);self.assertFalse(f.is_valid());self.assertIn('other_phone_1',f.errors)
  base.update(other_phone_1='09123456789',sayad_id='0011 2233 4455 667X');f=ChequeCreateForm(base,user=self.user);self.assertFalse(f.is_valid());self.assertIn('sayad_id',f.errors)
 def test_daily_registration_and_count_reset(self):
  from datetime import timedelta
  from unittest.mock import patch
  from django.utils import timezone
  Cheque.objects.filter(pk=self.c.pk).update(created_at=timezone.now()-timedelta(days=2),due_date=self.today+timedelta(days=3))
  r=self.client.get('/');self.assertEqual(r.context['unread_reminder_count'],2);self.assertContains(r,'پیگیری ثبت چک')
  self.client.post(reverse('daily_registration_response',args=[self.c.pk]),{'answer':'no'});self.c.refresh_from_db();self.assertEqual(self.c.registration_answered_on,self.today)
  self.assertContains(self.client.get('/'),'خودتان پیگیری می‌کنید')
  r=self.client.post(reverse('registration_followup',args=[self.c.pk]),{'choice':'service'});self.assertIn('/channels/registration/',r.url)
  self.client.post(reverse('select_followup_channels',args=[self.c.pk,'registration']),{'channels':'sms'})
  with patch('django.utils.timezone.localdate',return_value=self.today+timedelta(days=1)):
   self.assertContains(self.client.get('/'),'آیا چک به نام شما ثبت شده است؟')
   self.client.post(reverse('daily_registration_response',args=[self.c.pk]),{'answer':'yes'});self.c.refresh_from_db();self.assertTrue(self.c.registered_checked);self.assertEqual(self.c.registration_followup_choice,'')
 def test_delete_soft_archived_with_history_access_control(self):
  from .models import ChequeDeletion,ChequeStatusChange
  history=ChequeStatusChange.objects.create(cheque=self.c,old_status='pending',new_status='bounced')
  url=reverse('cheque_delete',args=[self.c.pk]);self.assertContains(self.client.get(url),'آیا از حذف این چک مطمئن هستید؟');self.c.refresh_from_db();self.assertIsNone(self.c.deleted_at)
  self.client.force_login(self.other);self.assertEqual(self.client.post(url).status_code,404);self.client.force_login(self.user)
  self.assertEqual(self.client.post(url).status_code,302);self.c.refresh_from_db();self.assertIsNotNone(self.c.deleted_at);self.assertEqual(ChequeDeletion.objects.filter(cheque=self.c).count(),1);self.assertTrue(ChequeStatusChange.objects.filter(pk=history.pk).exists())
  for name in ['panel','cheques','watch','blacklist','followup_sms']:
   self.assertNotContains(self.client.get(reverse(name)),'ZZ1')
  self.assertEqual(self.client.get(reverse('cheque_edit',args=[self.c.pk])).status_code,404);self.assertEqual(self.client.post(url).status_code,404)
 def test_dashboard_date_watch_id_and_unpaid_highlight(self):
  import jdatetime
  self.c.unpaid_reported=True;self.c.save();date=jdatetime.date.fromgregorian(date=self.c.due_date).strftime('%Y/%m/%d')
  r=self.client.get(reverse('panel'),{'due_date':date});self.assertEqual(r.context['total'],1);self.assertContains(r,'مانده تا سررسید');self.assertContains(r,'وضعیت پیگیری ثبت');self.assertContains(r,'وضعیت پیگیری سررسید')
  self.assertEqual(self.client.get(reverse('panel'),{'due_date':'1405/13/99'}).context['total'],0)
  self.assertContains(self.client.get(reverse('watch')),'۰۰۱۱۲۲۳۳۴۴۵۵۶۶۷۷');self.assertContains(self.client.get(reverse('cheques')),'cheque-unpaid-row')
 def test_sms_hide_restore_two_purposes_and_filters(self):
  from .models import FollowupDraft
  self.c.registration_followup_choice='service';self.c.unpaid_reported=True;self.c.followup_choice='service';self.c.save()
  for path in [reverse('prepare_registration_sms',args=[self.c.pk]),reverse('followup_prepare',args=['sms',self.c.pk])]:
   r=self.client.post(path,{'recipient_phone':'09121112233','authorized':'on'});self.assertEqual(r.status_code,302)
  self.assertEqual(set(FollowupDraft.objects.filter(cheque=self.c).values_list('purpose',flat=True)),{'due','registration'})
  page=self.client.get(reverse('followup_sms'),{'name':'علی','amount':'۱۲٬۵۰۰'});self.assertEqual(page.context['page_obj'].paginator.count,1);self.assertContains(page,'پیش‌نویس‌های پیامکی سررسید');self.assertContains(page,'پیش‌نویس‌های پیامکی ثبت چک');self.assertNotContains(page,'<th>عملیات</th>',html=True)
  self.assertEqual(self.client.get(reverse('followup_sms'),{'amount':'999'}).context['page_obj'].paginator.count,0)
  url=reverse('hide_sms',args=[self.c.pk]);self.client.force_login(self.other);self.assertEqual(self.client.post(url).status_code,404);self.client.force_login(self.user);self.assertEqual(self.client.post(url).status_code,302)
  self.assertEqual(self.client.get(reverse('followup_sms')).context['page_obj'].paginator.count,0);self.assertContains(self.client.get(reverse('panel')),'ZZ۱');self.assertEqual(FollowupDraft.objects.filter(cheque=self.c).count(),2)
  self.client.post(reverse('restore_sms',args=[self.c.pk]));self.assertEqual(self.client.get(reverse('followup_sms')).context['page_obj'].paginator.count,1)
 def test_new_state_changes_require_csrf_and_ownership(self):
  from django.test import Client
  csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.user)
  for name,data in [('cheque_delete',{}),('hide_sms',{}),('restore_sms',{}),('open_registration_reminder',{}),('daily_registration_response',{'answer':'yes'}),('registration_followup',{'choice':'service'}),('prepare_registration_sms',{})]:
   with self.subTest(name=name):self.assertEqual(csrf.post(reverse(name,args=[self.c.pk]),data).status_code,403)
  self.client.force_login(self.other)
  for name,data in [('cheque_delete',{}),('hide_sms',{}),('restore_sms',{}),('registration_followup',{'choice':'service'}),('prepare_registration_sms',{})]:
   with self.subTest(name=name):self.assertEqual(self.client.post(reverse(name,args=[self.c.pk]),data).status_code,404)
  self.c.refresh_from_db();self.assertIsNone(self.c.deleted_at);self.assertIsNone(self.c.sms_hidden_at)
 def test_home_cheque_link_focuses_correct_paginated_row(self):
  from datetime import timedelta
  from django.utils import timezone
  self.c.unpaid_reported=True;self.c.due_date=timezone.localdate();self.c.save()
  Cheque.objects.filter(pk=self.c.pk).update(created_at=timezone.now()-timedelta(days=2))
  for i in range(16):Cheque.objects.create(owner=self.user,kind='received',counterparty='new',amount=1,due_date=timezone.localdate()+timedelta(days=20),registered_checked=True)
  r=self.client.get(reverse('cheques'),{'focus':self.c.pk});self.assertEqual(r.context['page_obj'].number,2);self.assertContains(r,f'id="cheque-{self.c.pk}"')
  self.client.post(reverse('open_reminder',args=[self.c.pk]));r=self.client.get('/',{'reminder':self.c.pk});self.assertContains(r,f'?focus={self.c.pk}#cheque-{self.c.pk}')

class TwelveCorrectionsTests(TestCase):
 def setUp(self):
  import jdatetime
  from datetime import timedelta
  from django.utils import timezone
  self.today=timezone.localdate();self.jtoday=jdatetime.date.fromgregorian(date=self.today)
  self.user=get_user_model().objects.create_user(username='09120004321');self.other=get_user_model().objects.create_user(username='09120004322');self.client.force_login(self.user)
  def make(owner,**kw):
   defaults={'kind':'received','counterparty':'فرد الف','issuer':'فرد الف','amount':1000,'due_date':self.today,'received_date':self.today,'registered_checked':False,'receiving_phones':['09123456789']};defaults.update(kw)
   return Cheque.objects.create(owner=owner,**defaults)
  self.a=make(self.user,spending_destination='other',receiving_source='other',notes='=متن امن')
  self.b=make(self.user,spending_destination='self',receiving_source='self')
  self.c=make(self.user,spending_destination='undecided',receiving_source='other',due_date=self.today+timedelta(days=500))
  self.secret=make(self.other,spending_destination='other',receiving_source='self',issuer='محرمانه_منحصربه‌فرد')
  Cheque.objects.filter(owner=self.user).update(created_at=timezone.now()-timedelta(days=2))
 def test_daily_self_stops_next_day_and_can_be_changed(self):
  from datetime import timedelta
  from .reminders import registration_reminders
  self.c.due_date=self.today+timedelta(days=4);self.c.save(update_fields=['due_date'])
  self.client.post(reverse('daily_registration_response',args=[self.c.pk]),{'answer':'no'});self.client.post(reverse('registration_followup',args=[self.c.pk]),{'choice':'self'})
  self.c.refresh_from_db();self.assertEqual(self.c.registration_answered_on,self.today)
  self.assertFalse(registration_reminders(self.user,today=self.today).filter(pk=self.c.pk).exists());self.assertFalse(registration_reminders(self.user,today=self.today+timedelta(days=1)).filter(pk=self.c.pk).exists())
  self.client.post(reverse('registration_followup',args=[self.c.pk]),{'choice':'service'});self.client.post(reverse('select_followup_channels',args=[self.c.pk,'registration']),{'channels':'sms'})
  self.assertTrue(registration_reminders(self.user,today=self.today+timedelta(days=1)).filter(pk=self.c.pk).exists())
 def test_independent_registration_and_due_reminders(self):
  from .reminders import due_reminders,registration_reminders
  self.a.status='paid';self.a.save(update_fields=['status'])
  self.assertFalse(due_reminders(self.user).filter(pk=self.a.pk).exists());self.assertFalse(registration_reminders(self.user).filter(pk=self.a.pk).exists())
  self.b.registered_checked=True;self.b.save(update_fields=['registered_checked'])
  self.assertFalse(registration_reminders(self.user).filter(pk=self.b.pk).exists());self.assertTrue(due_reminders(self.user).filter(pk=self.b.pk).exists())
 def test_dashboard_self_returns_and_service_selects_channel(self):
  self.a.unpaid_reported=True;self.a.save(update_fields=['unpaid_reported'])
  r=self.client.post(reverse('choose_followup',args=[self.a.pk]),{'choice':'self','source':'dashboard','return_query':'q=abc&page=2'})
  self.assertEqual(r.url,reverse('panel')+'?q=abc&page=2');self.assertContains(self.client.get(r.url),'روش پیگیری سررسید ذخیره شد')
  r=self.client.post(reverse('choose_followup',args=[self.a.pk]),{'choice':'service','source':'dashboard','return_query':'q=abc&page=2'})
  self.assertEqual(r.url,reverse('select_followup_channels',args=[self.a.pk,'due']));self.client.post(r.url,{'channels':'sms'});self.a.refresh_from_db();self.assertEqual(self.a.due_followup_channels,'sms')
  self.assertEqual(self.client.post(reverse('choose_followup',args=[self.secret.pk]),{'choice':'service','source':'dashboard'}).status_code,404)
 def test_blacklist_labels_and_phones(self):
  from .models import Party
  self.a.unpaid_reported=True;self.a.followup_choice='service';self.a.save(update_fields=['unpaid_reported','followup_choice'])
  r=self.client.get(reverse('blacklist'));html=r.content.decode();table=html.split('<table class="cheque-table blacklist-table">')[1].split('</table>')[0]
  self.assertIn('۰۹۱۲۳۴۵۶۷۸۹',table);self.assertNotIn('شخص تعیین نشده',table);self.assertNotIn('ادامه / ویرایش پیگیری',table);self.assertIn('تعیین شخص جدید جهت پیگیری',table)
  person=Party.objects.create(owner=self.user,name='شخص جدید',mobile='09111111111');self.a.party=person;self.a.save(update_fields=['party']);self.assertContains(self.client.get(reverse('blacklist')),'۰۹۱۱۱۱۱۱۱۱۱')
 def test_charts_use_own_form_values_and_month(self):
  counts={'received':2,'other':1,'self':1,'own':1}
  for category,count in counts.items():
   r=self.client.get(reverse('watch'),{'category':category,'chart_year':self.jtoday.year,'chart_month':self.jtoday.month})
   self.assertEqual(r.status_code,200);self.assertEqual(sum(row['count'] for row in r.context['chart']),count)
   self.assertEqual(len(r.context['chart']),1);self.assertContains(r,'class="chart-scroll"');self.assertNotContains(r,'· به‌زودی')
   self.assertNotContains(r,'محرمانه_منحصربه‌فرد')
  self.assertContains(self.client.get('/'),'دفترچه')
 def test_reports_due_month_year_and_scope(self):
  import io
  from openpyxl import load_workbook
  self.c.received_date=self.today;self.c.due_date=__import__('jdatetime').date(self.jtoday.year+1,1,1).togregorian();self.c.save()
  for period,fmt in [('month','excel'),('year','excel'),('month','pdf'),('year','pdf')]:
   r=self.client.get(reverse('watch_report'),{'report_year':self.jtoday.year,'report_month':self.jtoday.month,'period':period,'format':fmt,'q':'nothing'})
   self.assertEqual(r.status_code,200);self.assertIn('attachment',r['Content-Disposition']);self.assertIn('no-store',r['Cache-Control'])
   if fmt=='pdf':self.assertTrue(r.content.startswith(b'%PDF'))
   else:
    rows=list(load_workbook(io.BytesIO(r.content)).active.values)
    ids=[row[1] for row in rows[5:7]]
    self.assertCountEqual(ids,[str(self.a.pk),str(self.b.pk)])
    self.assertNotIn(str(self.secret.pk),str(rows));self.assertNotIn(str(self.c.pk),ids)
    sheet=load_workbook(io.BytesIO(r.content)).active
    for row in sheet.iter_rows():
     for cell in row:
      if cell.value=='=متن امن':self.assertEqual(cell.data_type,'s')
  self.client.logout();self.assertEqual(self.client.get(reverse('watch_report'),{'period':'year','format':'pdf'}).status_code,302)

class NewThreeUpdatesTests(TestCase):
 def setUp(self):
  from datetime import date
  from unittest.mock import patch
  self.today=date(2026,11,3);self.clock=patch('django.utils.timezone.localdate',return_value=self.today);self.clock.start();self.addCleanup(self.clock.stop)
  self.user=get_user_model().objects.create_user(username='09121114321');self.other=get_user_model().objects.create_user(username='09121114322');self.client.force_login(self.user)
 def cheque(self,**fields):
  d={'owner':self.user,'kind':'received','counterparty':'صادرکننده','issuer':'صادرکننده','amount':10_000_000,'received_date':self.today,'due_date':self.today,'registered_checked':False,'receiving_source':'self','spending_destination':'other'};d.update(fields);return Cheque.objects.create(**d)
 def post(self,name,c,**data):return self.client.post(reverse(name,args=[c.pk]),data)
 def opened(self,c):
  self.post('open_reminder',c);return self.client.get('/',{'reminder':c.pk})
 def test_registration_yes_no_before_due(self):
  from datetime import timedelta
  from django.utils import timezone
  for registration in ('yes','no'):
   c=self.cheque(due_date=self.today+timedelta(days=1));Cheque.objects.filter(pk=c.pk).update(created_at=timezone.make_aware(__import__('datetime').datetime.combine(self.today-timedelta(days=2),__import__('datetime').time(12))))
   self.assertContains(self.client.get('/'),'آیا چک به نام شما ثبت شده است؟')
   self.assertEqual(self.post('daily_registration_response',c,answer=registration).status_code,302)
   c.refresh_from_db();self.assertEqual(c.due_registration_answer,registration);self.assertEqual(c.registered_checked,registration=='yes')
 def test_paid_and_registration_are_independent_and_correctable(self):
  c=self.cheque();self.opened(c)
  self.post('registration_response',c,answer='yes');self.post('registration_response',c,answer='no');c.refresh_from_db();self.assertFalse(c.registered_checked)
  self.post('due_response',c,answer='yes');c.refresh_from_db();self.assertEqual(c.status,'paid');self.assertFalse(c.registered_checked)
  self.assertFalse(c.unpaid_reported);self.assertEqual(c.status_history.count(),1)
 def test_old_unpaid_not_reset_and_registration_available(self):
  from datetime import timedelta
  c=self.cheque(unpaid_reported=True,due_registration_answer='',due_date=self.today-timedelta(days=3),registration_reason='')
  self.assertEqual(self.post('registration_response',c,answer='no').status_code,302);c.refresh_from_db();self.assertTrue(c.unpaid_reported);self.assertEqual(c.due_registration_answer,'no')
 def test_daily_answer_and_due_registration_are_coordinated(self):
  from datetime import timedelta,datetime,time
  from django.utils import timezone
  from .reminders import registration_reminders,due_reminders
  c=self.cheque(due_date=self.today+timedelta(days=1));Cheque.objects.filter(pk=c.pk).update(created_at=timezone.make_aware(datetime.combine(self.today-timedelta(days=2),time(12))))
  self.post('daily_registration_response',c,answer='no');self.post('registration_followup',c,choice='self')
  self.assertFalse(registration_reminders(self.user).filter(pk=c.pk).exists())
  self.assertTrue(due_reminders(self.user,today=self.today+timedelta(days=1)).filter(pk=c.pk).exists())
 def test_ownership_and_csrf(self):
  from django.test import Client
  foreign=self.cheque(owner=self.other)
  self.assertEqual(self.post('registration_response',foreign,answer='yes').status_code,404)
  self.assertEqual(self.post('due_response',foreign,answer='yes').status_code,404)
  mine=self.cheque();client=Client(enforce_csrf_checks=True);client.force_login(self.user)
  self.assertEqual(client.post(reverse('registration_response',args=[mine.pk]),{'answer':'yes'}).status_code,403)
 def test_category_filters_fixed_axes_and_isolation(self):
  import jdatetime
  j=jdatetime.date.fromgregorian(date=self.today)
  other_month=jdatetime.date(j.year,1,1).togregorian()
  self.cheque(receiving_source='self',spending_destination='other',amount=1000)
  self.cheque(receiving_source='other',spending_destination='other',amount=7000)
  self.cheque(receiving_source='other',spending_destination='self',amount=5000)
  self.cheque(receiving_source='self',spending_destination='undecided',amount=10000)
  self.cheque(receiving_source='',spending_destination='',amount=20000,received_date=other_month)
  self.cheque(owner=self.other,receiving_source='self',spending_destination='self',amount=100_000_000_000)
  self.cheque(kind='paid',receiving_source='self',amount=100_000_000_000)
  expected={'received':(2,12000),'other':(2,8000),'self':(1,5000),'own':(2,11000)};axes=[]
  for category,(count,total) in expected.items():
   r=self.client.get(reverse('watch'),{'category':category,'chart_year':j.year,'chart_month':j.month})
   self.assertEqual((r.context['chart'][0]['count'],r.context['chart'][0]['amount']),(count,total));axes.append((r.context['axis_count_max'],r.context['axis_amount_max']))
   self.assertContains(r,'class="axis-number"',count=5);self.assertContains(r,'ارتفاع میله‌ها نشان‌دهنده تعداد چک است')
  self.assertEqual(len(set(axes)),1)
  r=self.client.get(reverse('watch'),{'category':'other','chart_year':j.year});self.assertEqual((r.context['axis_count_max'],r.context['axis_amount_max']),axes[0]);self.assertEqual(len(r.context['chart']),12)

class SevenCorrectionsTests(TestCase):
 def setUp(self):
  from datetime import date,timedelta
  from unittest.mock import patch
  from django.utils import timezone
  self.today=date(2026,11,4);p=patch('django.utils.timezone.localdate',return_value=self.today);p.start();self.addCleanup(p.stop)
  self.user=get_user_model().objects.create_user(username='09121009870');self.other=get_user_model().objects.create_user(username='09121009871');self.client.force_login(self.user)
  self.c=Cheque.objects.create(owner=self.user,kind='received',counterparty='الف',issuer='الف',amount=1000,due_date=self.today+timedelta(days=2),received_date=self.today,registered_checked=False,receiving_source='other',spending_destination='undecided')
  previous=timezone.make_aware(__import__('datetime').datetime.combine(self.today-timedelta(days=1),__import__('datetime').time(12,0)))
  Cheque.objects.filter(pk=self.c.pk).update(created_at=previous)
 def post(self,name,c,**data):return self.client.post(reverse(name,args=[c.pk]),data)
 def test_form_phone_required_only_if_undecided(self):
  from .forms import ChequeCreateForm
  data={'received_year':'1405','received_month':'8','received_day':'1','due_year':'1405','due_month':'9','due_day':'1','bank':'ملی','sayad_id':'1234567890123456','serial':'A','amount':'10000','receiving_type':'received','receiving_source':'other','issuer':'الف','other_phone_1':'09123456789','spending_type':'undecided'}
  form=ChequeCreateForm(data,user=self.user);self.assertFalse(form.is_valid());self.assertIn('spending_owner_phone',form.errors)
  data['spending_owner_phone']='۱۲۳';form=ChequeCreateForm(data,user=self.user);self.assertFalse(form.is_valid())
  data['spending_owner_phone']='۰۹۱۲ ۳۴۵ ۶۷۸۹';form=ChequeCreateForm(data,user=self.user);self.assertTrue(form.is_valid(),form.errors);self.assertEqual(form.cleaned_data['spending_owner_phone'],'09123456789')
  data.update(spending_type='payment',spending_destination='other',beneficiary='نام');form=ChequeCreateForm(data,user=self.user);self.assertTrue(form.is_valid(),form.errors);self.assertEqual(form.cleaned_data['spending_owner_phone'],'')
 def test_reminder_tomorrow_and_daily_read_and_later_self(self):
  from datetime import timedelta
  from unittest.mock import patch
  from .reminders import spending_reminders
  self.assertTrue(spending_reminders(self.user,today=self.today).filter(pk=self.c.pk).exists())
  self.assertFalse(spending_reminders(self.user,today=self.today-timedelta(days=1)).filter(pk=self.c.pk).exists())
  home=self.client.get('/');self.assertEqual(home.context['unread_reminder_count'],2)
  self.post('spending_reminder_response',self.c,choice='not_yet');self.c.refresh_from_db();self.assertEqual(self.c.spending_destination,'undecided');self.assertEqual(self.client.get('/').context['unread_reminder_count'],1)
  with patch('django.utils.timezone.localdate',return_value=self.today+timedelta(days=1)):
   self.assertTrue(spending_reminders(self.user).filter(pk=self.c.pk).exists());self.assertEqual(self.client.get('/').context['unread_reminder_count'],2)
   self.post('spending_reminder_response',self.c,choice='self');self.c.refresh_from_db();self.assertEqual(self.c.beneficiary,'به خودم خرج می‌کنم');self.assertEqual(self.c.spending_destination,'self');self.assertFalse(spending_reminders(self.user).filter(pk=self.c.pk).exists())
 def test_destination_other_name_validation_and_chart(self):
  self.post('spending_reminder_open',self.c);r=self.post('spending_reminder_response',self.c,choice='other',beneficiary='');self.assertIn('?spending=',r.url);self.c.refresh_from_db();self.assertEqual(self.c.spending_destination,'undecided')
  self.post('spending_reminder_response',self.c,choice='other',beneficiary='شرکت مقصد');self.c.refresh_from_db();self.assertEqual(self.c.spending_destination,'other');self.assertEqual(self.c.beneficiary,'شرکت مقصد')
  j=jdatetime.date.fromgregorian(date=self.today);r=self.client.get(reverse('watch'),{'category':'other','chart_year':j.year,'chart_month':j.month});self.assertEqual(r.context['chart'][0]['count'],1)
 def test_ownership_csrf_void_and_deletion(self):
  from django.test import Client
  foreign=Cheque.objects.create(owner=self.other,kind='received',counterparty='دیگری',amount=1000,due_date=self.today,spending_destination='undecided')
  self.assertEqual(self.post('spending_reminder_open',foreign).status_code,404);self.assertEqual(self.post('spending_reminder_response',foreign,choice='self').status_code,404)
  client=Client(enforce_csrf_checks=True);client.force_login(self.user);self.assertEqual(client.post(reverse('spending_reminder_response',args=[self.c.pk]),{'choice':'self'}).status_code,403)
  self.c.status='void';self.c.save();self.assertEqual(self.post('spending_reminder_open',self.c).status_code,404)
 def test_new_entry_resets_and_post_redirect_continues(self):
  s=self.client.session;s['cheque_wizard']={'step':4,'color_checked':'yes','credit_checked':'yes','registered_checked':'yes','form_data':{'amount':'123'}};s.save()
  r=self.client.get(reverse('cheque_create'));self.assertEqual(r.context['step'],1);self.assertNotIn('form_data',self.client.session.get('cheque_wizard',{}))
  self.client.post(reverse('cheque_create'),{'action':'choose','choice':'yes'});r=self.client.post(reverse('cheque_create'),{'action':'next'},follow=True);self.assertEqual(r.context['step'],2)
  r=self.client.get(reverse('cheque_create'));self.assertEqual(r.context['step'],1)

class StyledExportUpdateTests(TestCase):
 def setUp(self):
  from datetime import date
  from .models import Party
  self.user=get_user_model().objects.create_user(username='09120224440');self.other=get_user_model().objects.create_user(username='09120224441');self.client.force_login(self.user)
  self.party=Party.objects.create(owner=self.user,name='=کاربر',mobile='09120000000')
  self.common={'owner':self.user,'party':self.party,'kind':'received','counterparty':'نمونه','issuer':'صادرکننده','beneficiary':'گیرنده','received_date':date(2026,10,1),'due_date':date(2026,12,1),'bank':'ملت','registered_checked':False,'registration_followup_choice':'service'}
  self.a=Cheque.objects.create(**self.common,amount=9000000000000000,sayad_id='0011223344556677',serial='S-1')
  self.b=Cheque.objects.create(**{**self.common,'bank':'+نام بانک'},amount=1234567,sayad_id='0099887766554433',serial='S-2')
  Cheque.objects.create(**{**self.common,'owner':self.other,'party':None,'counterparty':'secret-unique'},amount=55)
 def test_blacklist_columns_grouped_person_each_cheque_and_integrity(self):
  from openpyxl import load_workbook
  import io
  response=self.client.get(reverse('blacklist_excel'));self.assertEqual(response.status_code,200);self.assertEqual(response['Cache-Control'],'private, no-store')
  ws=load_workbook(io.BytesIO(response.content)).active
  self.assertEqual([c.value for c in ws[3]],['ردیف','نام شخص یا شرکت','شماره همراه','شماره یکتای چک','مبلغ (تومان)','تاریخ سررسید','بانک','شناسه صیادی','علت ثبت'])
  self.assertEqual(ws.max_row,5);rows={r[3].value:r for r in list(ws.iter_rows())[3:]}
  a,b=rows[str(self.a.pk)],rows[str(self.b.pk)]
  self.assertEqual(a[1].value,'=کاربر');self.assertEqual(a[1].data_type,'s');self.assertEqual(a[2].value,'09120000000')
  self.assertEqual(a[4].value,'9000000000000000');self.assertEqual(a[4].data_type,'s');self.assertEqual(a[5].value,jdatetime.date.fromgregorian(date=self.a.due_date).strftime('%Y/%m/%d'))
  self.assertEqual(a[7].value,'0011223344556677');self.assertEqual(a[7].data_type,'s');self.assertEqual(b[6].value,'+نام بانک');self.assertEqual(b[6].data_type,'s')
  self.assertEqual(b[4].value,1234567);self.assertEqual(ws.freeze_panes,'A4');self.assertEqual(ws.auto_filter.ref,'A3:I5')
  self.assertNotIn('secret-unique',str([[c.value for c in row] for row in ws]));self.assertTrue(ws.sheet_view.rightToLeft)
 def test_blacklist_no_counts_and_no_export_intro(self):
  html=self.client.get(reverse('blacklist'));self.assertNotContains(html,'تعداد اشخاص تعیین‌شده:');self.assertNotContains(html,'موارد بدون شخص:');self.assertContains(html,'خروجی اکسل')
 def test_calculator_excel_styling_and_precision(self):
  from openpyxl import load_workbook
  import io
  response=self.client.post(reverse('calculator'),{'action':'excel','selected':[self.a.pk,self.b.pk]});ws=load_workbook(io.BytesIO(response.content)).active
  self.assertEqual(ws['A3'].value,'ردیف');self.assertEqual(ws['A3'].fill.fgColor.rgb,'00A6D4F4');self.assertEqual(ws['J4'].value,1234567);self.assertEqual(ws['J5'].value,'9000000000000000');self.assertEqual(ws['J7'].value,'9000000001234567')
  all_values=[str(c.value) for row in ws for c in row if c.value is not None]
  self.assertFalse(any('مبالغ بیش از ۱۵ رقم' in v for v in all_values));self.assertIsNone(ws.auto_filter.ref)
 def test_pdf_multi_page_keeps_fields_and_omits_requested_disclaimer(self):
  from unittest.mock import patch
  from .ras_views import calculate,pdf_receipt,visual
  from .calculator_views import cheque_pdf
  rows=[{'received':'1405/01/01','due':'1405/01/02','amount':'9000000000000000','bank':'بانک'+'الف'*95} for _ in range(65)]
  result,errors=calculate(rows);self.assertFalse(errors)
  with patch('core.ras_views.canvas.Canvas') as canvas_mock:
   pdf_receipt(result);p=canvas_mock.return_value;strings=[call.args[2] for call in p.drawCentredString.call_args_list]
   self.assertNotIn(visual('این نتیجه تاریخ سررسید مشترک یا استعلام بانکی نیست.'),strings)
   self.assertIn(visual('نام بانک'),strings);self.assertIn(visual('میانگین موزون مدت'),strings);self.assertIn(visual(str(result['days']).translate(str.maketrans('0123456789.,','۰۱۲۳۴۵۶۷۸۹٫٬'))+' روز'),strings);self.assertGreater(p.showPage.call_count,1)
  self.a.notes='شرح طولانی ' * 300
  with patch('core.calculator_views.canvas.Canvas') as canvas_mock:
   cheque_pdf([self.a,self.b]);p=canvas_mock.return_value;strings=[call.args[2] for call in p.drawRightString.call_args_list]
   self.assertGreater(p.showPage.call_count,1);self.assertTrue(any(visual('جمع مبالغ:') in part for part in strings));self.assertIn(visual('بانک: ملت'),strings)
 def test_watch_excel_integration_after_styling(self):
  from openpyxl import load_workbook
  import io
  j=jdatetime.date.fromgregorian(date=self.a.due_date)
  r=self.client.get(reverse('watch_report'),{'period':'month','format':'excel','report_year':j.year,'report_month':j.month});ws=load_workbook(io.BytesIO(r.content)).active
  self.assertEqual(ws['L5'].value,'شرح چک');self.assertEqual(ws['L5'].fill.fgColor.rgb,'0017365C');self.assertEqual(ws.auto_filter.ref,'A5:L7');self.assertEqual(ws.freeze_panes,'C6')

class FourEnhancementsTests(TestCase):
 def setUp(self):
  from datetime import date
  self.user=get_user_model().objects.create_user(username='09128881111');self.other=get_user_model().objects.create_user(username='09128882222');self.client.force_login(self.user)
  fields={'kind':'received','counterparty':'نمونه','issuer':'شرکت نمونه','beneficiary':'گیرنده','amount':123456789,'due_date':date(2027,1,1),'registered_checked':False,'registration_followup_choice':'service','unpaid_reported':True,'followup_choice':'service','status':'pending','bank':'ملت','sayad_id':'0011223344556677','serial':'S1'}
  self.c=Cheque.objects.create(owner=self.user,**fields);self.foreign=Cheque.objects.create(owner=self.other,**fields)
 def test_four_independent_drafts_text_tables_security_and_invalidation(self):
  from .models import FollowupDraft
  from .followup_views import message_for
  from unittest.mock import patch
  form={'recipient_phone':'09123456789','authorized':'on'}
  with patch('core.sms_backend.sms_backend',side_effect=AssertionError('must not send')):
   for channel in ('sms','call'):
    self.assertEqual(self.client.post(reverse('followup_prepare',args=[channel,self.c.pk]),form).status_code,302)
    self.assertEqual(self.client.post(reverse('prepare_registration_'+channel,args=[self.c.pk]),form).status_code,302)
  drafts=FollowupDraft.objects.filter(cheque=self.c);self.assertEqual(drafts.count(),4)
  for d in drafts:
   self.assertEqual(d.message,message_for(self.c,d.purpose,site_url='http://testserver/'))
   for text in ('شرکت/جناب آقای شرکت نمونه','1405/10/11','123,456,789 تومان','0011223344556677','بانک ملت','سامانه راس چک پیشگام در پیگیری های شما'):self.assertIn(text,d.message)
   self.assertIn('برگشت خورده است' if d.purpose=='due' else 'ثبت نشده است',d.message)
  for channel in ('sms','call'):
   page=self.client.get(reverse('followup_'+channel));self.assertContains(page,'پیش‌نویس‌های '+('پیامکی' if channel=='sms' else 'تلفنی')+' سررسید');self.assertContains(page,'پیش‌نویس‌های '+('پیامکی' if channel=='sms' else 'تلفنی')+' ثبت چک');self.assertContains(page,'متن پیش‌نویس');self.assertContains(page,'برگشت خورده است');self.assertContains(page,'ثبت نشده است');self.assertContains(page,'استعلام')
   self.assertEqual(self.client.post(reverse('prepare_registration_'+channel,args=[self.foreign.pk]),form).status_code,404)
  self.client.post(reverse('registration_followup',args=[self.c.pk]),{'choice':'self'})
  self.assertEqual(drafts.filter(purpose='registration',state='invalidated').count(),2);self.assertEqual(drafts.filter(purpose='due',state='draft').count(),2)
 def test_text_updates_existing_active_drafts_without_sending(self):
  from .models import FollowupDraft
  from django.core.management import call_command
  from io import StringIO
  data={'cheque':self.c,'channel':'sms','due_date':self.c.due_date,'recipient_phone':'09123456789','callback_phone':'09128881111','message':'متن قدیمی'}
  active=FollowupDraft.objects.create(**data,purpose='registration');inactive=FollowupDraft.objects.create(**data,purpose='due',state='invalidated')
  page=self.client.get(reverse('followup_sms'));self.assertContains(page,'ثبت نشده است')
  out=StringIO();call_command('update_followup_texts',stdout=out);active.refresh_from_db();inactive.refresh_from_db()
  self.assertIn('ثبت نشده است',active.message);self.assertIn('برگشت خورده است',inactive.message);self.assertIn('Nothing was sent',out.getvalue())
 def test_registration_only_call_listing_and_cancelled_cheque(self):
  self.c.unpaid_reported=False;self.c.save()
  p=self.client.get(reverse('followup_call'));self.assertContains(p,reverse('prepare_registration_call',args=[self.c.pk]));self.assertNotContains(p,'href="'+reverse('followup_prepare',args=['call',self.c.pk])+'"')
  self.assertEqual(self.client.get(reverse('prepare_registration_call',args=[self.c.pk])).status_code,200)
 def test_thousands_form_validation_and_excel_safety(self):
  from .forms import ChequeCreateForm
  data={'received_year':'1405','received_month':'8','received_day':'1','due_year':'1405','due_month':'9','due_day':'1','bank':'ملی','sayad_id':'0011223344556677','serial':'A','amount':'۹٬۰۰۰٬۰۰۰٬۰۰۰٬۰۰۰٬۰۰۰','receiving_type':'received','receiving_source':'other','issuer':'الف','other_phone_1':'09123456789','spending_type':'payment','spending_destination':'self'}
  form=ChequeCreateForm(data,user=self.user);self.assertTrue(form.is_valid(),form.errors);self.assertEqual(form.cleaned_data['amount'],9000000000000000)
  data['amount']='۱٬۰۰۰a';form=ChequeCreateForm(data,user=self.user);self.assertFalse(form.is_valid());self.assertIn('amount',form.errors)
  from openpyxl import load_workbook
  import io
  self.c.issuer='=2+3';self.c.amount=9000000000000000;self.c.save();r=self.client.post(reverse('calculator'),{'action':'excel','selected':[self.c.pk]});ws=load_workbook(io.BytesIO(r.content)).active
  self.assertEqual(ws['E4'].value,'=2+3');self.assertEqual(ws['E4'].data_type,'s');self.assertEqual(ws['H4'].value,'0011223344556677');self.assertEqual(ws['J4'].value,'9000000000000000');self.assertEqual(ws['J4'].data_type,'s');self.assertIsNone(ws.freeze_panes);self.assertIsNone(ws.auto_filter.ref)

class RawCalculatorExcelTests(TestCase):
 def test_borders_stripes_preserve_data_security_and_watch_report(self):
  import io
  from datetime import date
  from types import SimpleNamespace
  from openpyxl import load_workbook
  from .calculator_views import cheque_excel
  c=SimpleNamespace(pk=123,received_date=date(2026,10,1),due_date=date(2026,12,1),issuer='=2+3\n'+'الف'*80,beneficiary='+نام',serial='@serial',sayad_id='0000123456789012',bank='ملت',amount=9000000000000000,get_status_display=lambda:'در انتظار')
  ws=load_workbook(io.BytesIO(cheque_excel([c],formal_layout=True))).active
  self.assertEqual([x.value for x in ws[1]],['ردیف','شناسه داخلی','تاریخ دریافت','تاریخ سررسید','از کی گرفتی','به کی می‌خوای خرجش کنی','شماره سریال','شناسه صیادی','بانک','مبلغ (تومان)','وضعیت چک'])
  self.assertEqual(ws.max_row,4);self.assertEqual(ws['I4'].value,'جمع مبالغ (تومان)');self.assertEqual(ws['J4'].value,'9000000000000000')
  self.assertEqual(ws['E2'].value,c.issuer);self.assertEqual(ws['E2'].data_type,'s');self.assertEqual(ws['F2'].data_type,'s');self.assertEqual(ws['G2'].data_type,'s');self.assertEqual(ws['H2'].value,'0000123456789012');self.assertEqual(ws['J2'].data_type,'s');self.assertEqual(ws['J4'].data_type,'s')
  for row in ws.iter_rows(min_row=1,max_row=2,min_col=1,max_col=11):
   for cell in row:
    for side in ('left','right','top','bottom'):self.assertEqual(getattr(cell.border,side).style,'thin')
    self.assertEqual(cell.alignment.horizontal,'center');self.assertEqual(cell.alignment.vertical,'center');self.assertEqual(cell.number_format,'General')
  self.assertEqual(ws['A1'].fill.fgColor.rgb,'00A6D4F4');self.assertEqual(ws['A2'].fill.patternType,None);self.assertIsNone(ws['A3'].fill.patternType);self.assertIsNone(ws['A3'].border.left.style);self.assertEqual(ws['I4'].fill.fgColor.rgb,'00A6D4F4');self.assertEqual(ws['J4'].fill.fgColor.rgb,'00F0F7FC');self.assertEqual(ws['J4'].alignment.horizontal,'center')
  self.assertIsNone(ws.freeze_panes);self.assertIsNone(ws.auto_filter.ref);self.assertTrue(ws.sheet_view.rightToLeft);self.assertGreater(ws.column_dimensions['E'].width,80);self.assertGreater(ws.column_dimensions['H'].width,16)
  # The other caller, the watch report, still receives its prior styled workbook.
  watch=load_workbook(io.BytesIO(cheque_excel([c]))).active
  self.assertEqual(watch['A1'].fill.fgColor.rgb,'0017365C');self.assertEqual(watch.freeze_panes,'C2');self.assertEqual(watch['E2'].data_type,'s')
 def test_bands_cover_all_cheque_rows_and_total_without_changing_other_format(self):
  import io
  from datetime import date
  from types import SimpleNamespace
  from openpyxl import load_workbook
  from .calculator_views import cheque_excel
  def cheque(i):return SimpleNamespace(pk=i,received_date=date(2026,10,1),due_date=date(2026,12,1),issuer=f'شخص {i}',beneficiary='فروشنده',serial=f'AB{i}',sayad_id=f'{i:016}',bank='ملی',amount=1000*i,get_status_display=lambda:'در انتظار')
  ws=load_workbook(io.BytesIO(cheque_excel([cheque(i) for i in range(1,5)],formal_layout=True))).active
  for column in range(1,12):
   self.assertEqual(ws.cell(1,column).fill.fgColor.rgb,'00A6D4F4')
   for row in range(2,6):
    cell=ws.cell(row,column)
    self.assertEqual(cell.fill.fgColor.rgb,'00F0F7FC' if row%2 else '00000000')
    self.assertEqual(cell.fill.patternType,'solid' if row%2 else None)
    self.assertEqual(cell.border.left.style,'thin');self.assertEqual(cell.border.bottom.style,'thin')
  self.assertEqual(ws['J7'].value,10000);self.assertIsNone(ws['A6'].border.left.style);self.assertIsNone(ws['A7'].border.left.style);self.assertEqual(ws['I7'].border.left.style,'thin');self.assertIsNone(ws.freeze_panes);self.assertIsNone(ws.auto_filter.ref);self.assertTrue(ws.column_dimensions)
 def test_content_width_centering_and_separate_summary_table(self):
  import io
  from datetime import date
  from types import SimpleNamespace
  from openpyxl import load_workbook
  from .calculator_views import cheque_excel
  def cheque(i,name,amount):return SimpleNamespace(pk=i,received_date=date(2026,10,1),due_date=date(2026,12,1),issuer=name,beneficiary='مریم',serial='A',sayad_id='0011223344556677',bank='ملی',amount=amount,get_status_display=lambda:'در انتظار')
  ws=load_workbook(io.BytesIO(cheque_excel([cheque(1,'شرکت نمونه با نامی بلندتر از سرستون',1234),cheque(2,'=2+3',9000000000000000)],formal_layout=True))).active
  self.assertGreater(ws.column_dimensions['E'].width,ws.column_dimensions['A'].width);self.assertGreater(ws.column_dimensions['H'].width,16);self.assertGreater(ws.column_dimensions['J'].width,16)
  for row in ws.iter_rows(min_row=1,max_row=3,min_col=1,max_col=11):
   for cell in row:
    self.assertEqual(cell.alignment.horizontal,'center');self.assertEqual(cell.alignment.vertical,'center');self.assertEqual(cell.border.left.style,'thin')
  self.assertEqual(ws['E3'].data_type,'s');self.assertEqual(ws['J3'].value,'9000000000000000');self.assertEqual(ws['J3'].data_type,'s')
  self.assertIsNone(ws['I4'].value);self.assertIsNone(ws['I4'].border.left.style);self.assertEqual(ws['I5'].value,'جمع مبالغ (تومان)');self.assertEqual(ws['J5'].value,'9000000000001234');self.assertEqual(ws['J5'].data_type,'s')
  for cell in (ws['I5'],ws['J5']):self.assertEqual(cell.border.left.style,'thin');self.assertEqual(cell.alignment.horizontal,'center');self.assertEqual(cell.alignment.vertical,'center')
  self.assertIsNone(ws['H5'].border.left.style);self.assertIsNone(ws.freeze_panes)

class MatchingBlacklistAndRasStyleTests(TestCase):
 def setUp(self):
  from datetime import date
  from .models import Party
  self.user=get_user_model().objects.create_user(username='09120330001');self.other=get_user_model().objects.create_user(username='09120330002');self.client.force_login(self.user)
  self.party=Party.objects.create(owner=self.user,name='=2+3',mobile='09123456789')
  fields={'owner':self.user,'party':self.party,'kind':'received','counterparty':'نمونه','issuer':'شخص','beneficiary':'گیرنده','due_date':date(2027,1,1),'amount':9000000000000000,'bank':'+بانک','sayad_id':'0011223344556677','registered_checked':False,'registration_followup_choice':'service'}
  self.a=Cheque.objects.create(**fields,registration_reason_recorded=True,registration_reason='توضیح ' * 150,due_registration_answer='no')
  self.b=Cheque.objects.create(**fields)
  Cheque.objects.create(**{**fields,'owner':self.other,'party':None,'issuer':'secret-identity'})
 def test_matching_blacklist_excel_centered_borders_width_and_safety(self):
  import io
  from openpyxl import load_workbook
  response=self.client.get(reverse('blacklist_excel'));ws=load_workbook(io.BytesIO(response.content)).active
  self.assertEqual(ws.max_row,5);self.assertEqual(ws['A3'].fill.fgColor.rgb,'00A6D4F4');self.assertEqual(ws['A4'].fill.patternType,None);self.assertEqual(ws['A5'].fill.fgColor.rgb,'00F0F7FC')
  for row in ws.iter_rows(min_row=3,max_row=5,min_col=1,max_col=9):
   for cell in row:
    self.assertEqual(cell.alignment.horizontal,'center');self.assertEqual(cell.alignment.vertical,'center')
    for side in ('left','right','top','bottom'):self.assertEqual(getattr(cell.border,side).style,'thin')
  self.assertEqual(ws['B4'].value,'=2+3');self.assertEqual(ws['B4'].data_type,'s');self.assertEqual(ws['G4'].data_type,'s');self.assertEqual(ws['H4'].value,'0011223344556677');self.assertEqual(ws['E4'].value,'9000000000000000');self.assertEqual(ws['E4'].data_type,'s')
  self.assertEqual(ws.column_dimensions['I'].width,255);self.assertGreater(ws.row_dimensions[4].height,20);self.assertEqual(ws.freeze_panes,'A4');self.assertIsNone(ws.sheet_view.pane.xSplit);self.assertNotIn('secret-identity',str(list(ws.values)));self.assertIn('no-store',response['Cache-Control'])
 def test_ras_pdf_centered_cells_multipage_no_truncation_and_summary(self):
  from unittest.mock import patch
  from .ras_views import calculate,pdf_receipt,visual,fa
  from pypdf import PdfReader
  import io
  rows=[{'received':'1405/01/01','due':'1405/01/02','amount':'9000000000000000','bank':'Z'*100 if i==0 else 'بانک ملی'} for i in range(100)]
  result,errors=calculate(rows);self.assertFalse(errors)
  real=PdfReader(io.BytesIO(pdf_receipt(result)));self.assertGreater(len(real.pages),1)
  with patch('core.ras_views.canvas.Canvas') as canvas_mock:
   pdf_receipt(result);p=canvas_mock.return_value;strings=[call.args[2] for call in p.drawCentredString.call_args_list]
   self.assertEqual(''.join(x for x in strings if set(x)=={'Z'}),'Z'*100)
   for val in ('ردیف','تاریخ دریافت','تاریخ سررسید','مدت (روز)','مبلغ (تومان)','نام بانک','جمع مبالغ (تومان)','میانگین موزون مدت'):self.assertIn(visual(val),strings)
   self.assertIn(visual(fa(f"{result['total']:,}")),strings);self.assertIn(visual(fa(result['days'])+' روز'),strings)
   self.assertEqual(strings.count(visual('بانک ملی')),99);self.assertGreater(p.showPage.call_count,1)
   self.assertNotIn(visual('این نتیجه تاریخ سررسید مشترک یا استعلام بانکی نیست.'),strings)
 def test_empty_blacklist_keeps_headers_and_filter(self):
  import io
  from openpyxl import load_workbook
  self.a.registered_checked=True;self.a.due_registration_answer='';self.a.save();self.b.registered_checked=True;self.b.save()
  ws=load_workbook(io.BytesIO(self.client.get(reverse('blacklist_excel')).content)).active
  self.assertEqual(ws.max_row,3);self.assertEqual(ws.auto_filter.ref,'A3:I3');self.assertEqual(ws['A3'].fill.fgColor.rgb,'00A6D4F4')

class WatchBarsAndCategoriesTests(TestCase):
 def setUp(self):
  from datetime import date
  self.user=get_user_model().objects.create_user(username='09120775501');self.other=get_user_model().objects.create_user(username='09120775502');self.client.force_login(self.user)
  base={'kind':'received','counterparty':'نمونه','issuer':'تست','received_date':jdatetime.date(1405,1,15).togregorian(),'due_date':date(2027,1,1),'receiving_source':'other','spending_destination':'other'}
  Cheque.objects.create(owner=self.user,amount=1000000,**base);Cheque.objects.create(owner=self.user,amount=2500000,**base)
  Cheque.objects.create(owner=self.other,amount=999999999,**base)
 def test_only_count_bars_tooltip_amount_and_zero_month_data(self):
  r=self.client.get(reverse('watch'),{'chart_year':1405});self.assertEqual(r.status_code,200)
  self.assertNotContains(r,'<polyline');self.assertNotContains(r,'chart-point');self.assertNotContains(r,'legend-line');self.assertContains(r,'class="chart-month"',count=12);self.assertContains(r,'class="chart-bar"',count=12);self.assertContains(r,'class="axis-number"',count=5)
  self.assertEqual(r.context['chart'][0]['count'],2);self.assertEqual(r.context['chart'][0]['amount'],3500000);self.assertEqual(r.context['chart'][1]['amount'],0)
  self.assertContains(r,'data-amount="۳٬۵۰۰٬۰۰۰"');self.assertContains(r,'data-amount="۰"')
  self.assertContains(r,'tabindex="0" role="button"',count=12);self.assertContains(r,'aria-label="فروردین: ۲ چک، مجموع مبلغ ۳٬۵۰۰٬۰۰۰ تومان"');self.assertContains(r,'مقادیر دقیق نمودار');self.assertNotContains(r,'۹۹۹٬۹۹۹٬۹۹۹')
  self.assertEqual(r['Cache-Control'],'private, no-store')
 def test_category_links_and_single_month_preserve_existing_filters(self):
  r=self.client.get(reverse('watch'),{'chart_year':1405,'chart_month':1,'category':'other','year':1405,'month':2,'mode':'year','q':'نمونه'})
  self.assertEqual(len(r.context['chart']),1);self.assertEqual(r.context['chart'][0]['amount'],3500000);self.assertContains(r,'class="chart-month"',count=1);self.assertContains(r,'aria-current="page"')
  self.assertEqual(len(r.context['category_links']),4)
  for link in r.context['category_links']:
   self.assertIn('chart_year=1405',link['url']);self.assertIn('chart_month=1',link['url']);self.assertIn('mode=year',link['url']);self.assertIn('q=',link['url'])
  self.client.logout();self.assertEqual(self.client.get(reverse('watch')).status_code,302)

class HomeReminderScheduleTests(TestCase):
 def setUp(self):
  from datetime import date, datetime, time, timedelta
  from unittest.mock import patch
  from django.utils import timezone
  self.today=date(2026,11,3)
  self.clock=patch('django.utils.timezone.localdate',return_value=self.today);self.mock_today=self.clock.start();self.addCleanup(self.clock.stop)
  self.user=get_user_model().objects.create_user(username='09129991001')
  self.other=get_user_model().objects.create_user(username='09129991002')
  self.client.force_login(self.user)
  self.previous=timezone.make_aware(datetime.combine(self.today-timedelta(days=1),time(12)))
 def cheque(self,days=0,**kw):
  from datetime import timedelta
  fields=dict(owner=self.user,kind='received',counterparty='الف',issuer='الف',amount=1000,due_date=self.today+timedelta(days=days),registered_checked=False,spending_destination='undecided')
  fields.update(kw);c=Cheque.objects.create(**fields);Cheque.objects.filter(pk=c.pk).update(created_at=self.previous);return c
 def post(self,name,c,**kw):return self.client.post(reverse(name,args=[c.pk]),kw)
 def test_precise_due_days_and_information_only(self):
  from datetime import timedelta
  from .reminders import stage_for
  self.assertEqual([stage_for(i) for i in [-1,0,1,2,3,4,6,7,8]], [None,0,None,None,3,None,None,7,None])
  c=self.cheque(days=7,registered_checked=True,spending_destination='self')
  for elapsed,notice in [(0,True),(1,False),(4,True),(5,False),(6,False),(7,False),(8,False)]:
   self.mock_today.return_value=self.today+timedelta(days=elapsed);home=self.client.get('/')
   self.assertEqual(any(x.pk==c.pk for x in home.context['home_reminders']),notice)
   if elapsed<7:
    self.assertEqual(self.post('open_reminder',c).status_code,302 if notice else 404)
    self.assertEqual(self.post('due_response',c,answer='yes').status_code,404)
   else:self.assertContains(home,'آیا چک پاس شده است؟')
 def test_daily_spending_inclusive_due_and_denied_after(self):
  from datetime import timedelta
  from .reminders import spending_reminders
  c=self.cheque(days=2,registered_checked=True)
  for day in (0,1,2):
   self.mock_today.return_value=self.today+timedelta(days=day)
   self.assertTrue(spending_reminders(self.user).filter(pk=c.pk).exists())
   self.assertEqual(self.post('spending_reminder_open',c).status_code,302)
   r=self.client.get('/',{'spending':c.pk})
   if day==2:self.assertContains(r,'امروز آخرین روز یادآوری مقصد است.')
   self.post('spending_reminder_response',c,choice='not_yet')
  self.mock_today.return_value=self.today+timedelta(days=3)
  self.assertFalse(spending_reminders(self.user).filter(pk=c.pk).exists())
  self.assertEqual(self.post('spending_reminder_open',c).status_code,404)
  self.assertEqual(self.post('spending_reminder_response',c,choice='self').status_code,404)
  c.refresh_from_db();self.assertEqual(c.spending_destination,'undecided')
 def test_same_day_created_is_not_eligible_and_owners_isolated(self):
  from datetime import datetime,time
  from django.test import Client
  from django.utils import timezone
  from .reminders import spending_reminders,registration_reminders
  c=self.cheque(days=3);Cheque.objects.filter(pk=c.pk).update(created_at=timezone.make_aware(datetime.combine(self.today,time(0,0))))
  self.assertFalse(spending_reminders(self.user).filter(pk=c.pk).exists());self.assertFalse(registration_reminders(self.user).filter(pk=c.pk).exists())
  foreign=self.cheque(days=3,owner=self.other)
  for endpoint in ('spending_reminder_open','spending_reminder_response','open_registration_reminder','daily_registration_response','open_reminder'):
   self.assertEqual(self.post(endpoint,foreign,choice='self',answer='yes').status_code,404)
  csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.user)
  self.assertEqual(csrf.post(reverse('spending_reminder_open',args=[foreign.pk])).status_code,403)
 def test_self_followup_stops_registration_tomorrow_not_other_reminders(self):
  from datetime import timedelta
  from .reminders import registration_reminders,spending_reminders
  c=self.cheque(days=4);self.assertTrue(registration_reminders(self.user).filter(pk=c.pk).exists())
  self.post('daily_registration_response',c,answer='no');self.post('registration_followup',c,choice='self')
  self.assertFalse(registration_reminders(self.user).filter(pk=c.pk).exists())
  self.mock_today.return_value=self.today+timedelta(days=1)
  self.assertFalse(registration_reminders(self.user).filter(pk=c.pk).exists());self.assertTrue(spending_reminders(self.user).filter(pk=c.pk).exists())
  self.assertTrue(any(x.pk==c.pk for x in self.client.get('/').context['home_reminders']))
 def test_registration_ends_when_due_question_begins(self):
  from datetime import timedelta
  for answer in ('yes','no'):
   c=self.cheque(days=1,spending_destination='self');r=self.post('daily_registration_response',c,answer=answer);self.assertEqual(r.status_code,302)
   c.refresh_from_db();self.assertEqual(c.registered_checked,answer=='yes')
  self.mock_today.return_value=self.today+timedelta(days=1)
  for c in self.user.cheques.all():
   self.assertEqual(self.post('daily_registration_response',c,answer='yes').status_code,404)
  self.assertContains(self.client.get('/'),'آیا چک پاس شده است؟');self.assertNotContains(self.client.get('/'),'آیا چک به نام شما ثبت شده است؟')
 def test_due_paid_keeps_registration_facts_and_invalidates_draft(self):
  from datetime import timedelta
  from .models import FollowupDraft
  from .reminders import registration_reminders,spending_reminders
  c=self.cheque(registration_followup_choice='service',due_registration_answer='no')
  d=FollowupDraft.objects.create(cheque=c,purpose='registration',due_date=c.due_date,channel='sms',recipient_phone='09120000000',callback_phone='09120000001',message='فقط پیش‌نویس')
  self.post('due_response',c,answer='yes');c.refresh_from_db();d.refresh_from_db()
  self.assertEqual(c.status,'paid');self.assertEqual(c.due_registration_answer,'no');self.assertEqual(c.registration_followup_choice,'service');self.assertEqual(d.state,'invalidated')
  tomorrow=self.today+timedelta(days=1)
  self.assertFalse(registration_reminders(self.user,today=tomorrow).filter(pk=c.pk).exists());self.assertFalse(spending_reminders(self.user,today=tomorrow).filter(pk=c.pk).exists())
 def test_void_and_deleted_are_excluded(self):
  from django.utils import timezone
  from .reminders import reminders_query,registration_reminders,spending_reminders
  for change in ({'status':'void'},{'deleted_at':timezone.now()}):
   c=self.cheque(days=3,**change)
   for query in (reminders_query,registration_reminders,spending_reminders):self.assertFalse(query(self.user).filter(pk=c.pk).exists())

class SixRequestedUpdatesTests(TestCase):
 def setUp(self):
  from datetime import date
  self.user=get_user_model().objects.create_user(username='09127770001');self.other=get_user_model().objects.create_user(username='09127770002');self.client.force_login(self.user)
  self.c=Cheque.objects.create(owner=self.user,kind='received',counterparty='نمونه',issuer='=2+3',beneficiary='گیرنده',amount=9000000000000000,due_date=date(2026,12,1),bank='ملی',sayad_id='0011223344556677',serial='S1',status='pending',unpaid_reported=True,registered_checked=False,followup_choice='service',registration_followup_choice='service',notes='شرح آزمون')
  self.foreign=Cheque.objects.create(owner=self.other,kind='received',counterparty='secret-private',issuer='secret-private',amount=20,due_date=date(2026,12,1))
 def test_due_label_and_breadcrumb(self):
  response=self.client.get(reverse('panel'));self.assertContains(response,'/ دفتر چک</div>',html=False)
  self.assertContains(response,'پیگیری توسط سامانه');self.assertContains(response,reverse('dashboard_export'))
  self.assertContains(response,'پیگیری توسط ربات (سامانه)',count=1) # registration column is not changed
 def test_preview_independent_unchanged_by_preparation_and_site_links(self):
  from .models import FollowupDraft
  from .followup_views import message_for
  from unittest.mock import patch
  params={'recipient_phone':'09123456789','authorized':'on'}
  with patch('core.sms_backend.sms_backend',side_effect=AssertionError('No SMS permitted')):
   for channel in ('sms','call'):
    for purpose,url in [('due',reverse('followup_prepare',args=[channel,self.c.pk])),('registration',reverse('prepare_registration_'+channel,args=[self.c.pk]))]:
     page=self.client.get(url,HTTP_HOST='example.test',secure=True)
     self.assertContains(page,'اطلاعیه شماره ۱<br>');self.assertContains(page,'href="https://example.test/"')
     for _ in range(2):self.assertEqual(self.client.post(url,params,HTTP_HOST='example.test',secure=True).status_code,302)
     d=FollowupDraft.objects.get(cheque=self.c,purpose=purpose,channel=channel)
     self.assertTrue(d.message.startswith('اطلاعیه شماره 1\n'));self.assertTrue(d.message.endswith('\nhttps://example.test/'))
    page=self.client.get(reverse('followup_'+channel),HTTP_HOST='example.test',secure=True)
    self.assertContains(page,'اطلاعیه شماره ۱<br>',count=2);self.assertContains(page,'href="https://example.test/"',count=2)
  self.assertEqual(FollowupDraft.objects.filter(cheque=self.c).count(),4)
  # Future connector must supply confirmed event count, not preparation count.
  self.assertTrue(message_for(self.c,'due',confirmed_count=3).startswith('اطلاعیه شماره 4\n'))
  with self.assertRaises(ValueError):message_for(self.c,'due',confirmed_count=-1)
 def test_dashboard_all_filtered_rows_owner_and_precision(self):
  from datetime import date
  from openpyxl import load_workbook
  import io
  for i in range(18):Cheque.objects.create(owner=self.user,kind='received',counterparty='match',issuer='match',amount=100,due_date=date(2026,12,1),status='pending')
  response=self.client.get(reverse('dashboard_export'),{'format':'excel','status':'pending','page':'2'});self.assertEqual(response.status_code,200);self.assertIn('no-store',response['Cache-Control'])
  ws=load_workbook(io.BytesIO(response.content)).active
  self.assertEqual(ws['A1'].value,'دفتر چک');self.assertTrue(ws['A2'].value.startswith('تاریخ دانلود: '));self.assertTrue(ws['B2'].value.startswith('ساعت دانلود: '))
  self.assertEqual(ws['A3'].value,'ردیف');self.assertEqual(ws.max_row,24);self.assertEqual(ws['I24'].value,'جمع مبالغ (تومان)');self.assertEqual(ws['J24'].value,'9000000000001800');self.assertEqual(ws.auto_filter.ref,'A3:P22');self.assertEqual(ws.freeze_panes,'A4');self.assertEqual(ws.print_title_rows,'$1:$3')
  rows=list(ws.values);self.assertNotIn('secret-private',str(rows));line=next(row for row in list(ws.iter_rows(min_row=4)) if row[1].value==str(self.c.pk))
  self.assertEqual(line[5].value,'=2+3');self.assertEqual(line[5].data_type,'s');self.assertEqual(line[9].value,'9000000000000000');self.assertEqual(line[9].data_type,'s');self.assertEqual(line[8].value,'0011223344556677');self.assertEqual(line[15].value,'پیگیری توسط سامانه')
  self.assertEqual(ws['A3'].fill.fgColor.rgb,'00A6D4F4');self.assertEqual(ws['A4'].border.left.style,'thin')
  filt=self.client.get(reverse('dashboard_export'),{'format':'excel','q':'=2+3'});ws=load_workbook(io.BytesIO(filt.content)).active
  self.assertEqual(ws.max_row,6);self.assertEqual(ws['B4'].value,str(self.c.pk))
  self.assertEqual(self.client.get(reverse('dashboard_export'),{'format':'bogus'}).status_code,404)
  self.client.logout();self.assertEqual(self.client.get(reverse('dashboard_export'),{'format':'excel'}).status_code,302)
 def test_excel_page_and_stamp_for_all_existing_export_pages(self):
  from unittest.mock import patch
  from openpyxl import load_workbook
  from django.utils import timezone
  import io
  j=jdatetime.date.fromgregorian(date=self.c.due_date)
  with patch('core.export_headers.export_stamp',return_value=('1405/09/10','14:05:07')):
   responses=[(self.client.post(reverse('calculator'),{'action':'excel','selected':[self.c.pk]}),'ماشین‌حساب'),(self.client.get(reverse('blacklist_excel')),'لیست سیاه'),(self.client.get(reverse('watch_report'),{'period':'year','format':'excel','report_year':j.year}),'دیده‌بان'),(self.client.get(reverse('dashboard_export'),{'format':'excel'}),'دفتر چک')]
  for response,title in responses:
   self.assertEqual(response.status_code,200);ws=load_workbook(io.BytesIO(response.content)).active
   self.assertEqual(ws['A1'].value,title);self.assertEqual(ws['A2'].value,'تاریخ دانلود: 1405/09/10');self.assertEqual(ws['B2'].value,'ساعت دانلود: 14:05:07')
 def test_pdf_headers_and_dashboard_contains_filtered_results(self):
  from unittest.mock import patch
  from .ras_views import visual, calculate, pdf_receipt
  from .calculator_views import cheque_pdf
  from pypdf import PdfReader
  import io
  with patch('core.export_headers.export_stamp',return_value=('1405/09/10','14:05:07')):
   with patch('core.calculator_views.canvas.Canvas') as mock:
    cheque_pdf([self.c],page_name='دفتر چک',dashboard=True)
    text=[c.args[2] for c in mock.return_value.drawRightString.call_args_list]
    self.assertIn(visual('دفتر چک'),text);self.assertTrue(any(visual('تاریخ دانلود:') in s for s in text));self.assertTrue(any(visual('پیگیری سررسید: پیگیری توسط سامانه') in s for s in text))
   result,errors=calculate([{'received':'1405/01/01','due':'1405/01/02','amount':'1000','bank':'ملی'}]);self.assertFalse(errors)
   with patch('core.ras_views.canvas.Canvas') as mock:
    pdf_receipt(result);text=[c.args[2] for c in mock.return_value.drawCentredString.call_args_list]
    self.assertIn(visual('سیستم رأس‌گیری'),text);self.assertTrue(any(visual('تاریخ دانلود:') in s for s in text))
  r=self.client.get(reverse('dashboard_export'),{'format':'pdf','q':'=2+3'});self.assertTrue(r.content.startswith(b'%PDF'));self.assertGreaterEqual(len(PdfReader(io.BytesIO(r.content)).pages),1);self.assertIn('no-store',r['Cache-Control'])
 def test_update_stored_drafts_accepts_root_url_without_sending(self):
  from django.core.management import call_command
  from django.core.management.base import CommandError
  from .models import FollowupDraft
  import io
  d=FollowupDraft.objects.create(cheque=self.c,purpose='due',channel='sms',due_date=self.c.due_date,recipient_phone='09123456789',callback_phone='09127770001',message='قدیمی')
  call_command('update_followup_texts',site_url='https://example.test/',stdout=io.StringIO());d.refresh_from_db()
  self.assertTrue(d.message.startswith('اطلاعیه شماره 1\n'));self.assertTrue(d.message.endswith('\nhttps://example.test/'))
  with self.assertRaises(CommandError):call_command('update_followup_texts',site_url='javascript:alert(1)',stdout=io.StringIO())

class SharedBackNavigationTests(TestCase):
 def test_public_pages_receive_shared_back_script(self):
  for url in ('/','/about/','/login/'):
   r=self.client.get(url)
   self.assertEqual(r.status_code,200)
   self.assertContains(r,'__rascheck_back_home_v1')
   self.assertContains(r,"window.location.replace(home.href)")
   self.assertContains(r,"if (window.location.pathname === home.pathname) return;")
 def test_authenticated_pages_receive_shared_back_script(self):
  user=get_user_model().objects.create_user(username='09125550222');self.client.force_login(user)
  for url in ('/panel/','/panel/cheques/','/panel/watch/','/panel/blacklist/','/panel/followup/','/panel/followup/sms/','/panel/followup/call/','/rasgiri/','/calculator/'):
   r=self.client.get(url);self.assertEqual(r.status_code,200);self.assertContains(r,'__rascheck_back_home_v1')

class CalculatorBackNavigationTemplateTests(TestCase):
 def test_calculator_loads_navigation_configuration_and_versioned_scripts(self):
  user=get_user_model().objects.create_user(username='09125550333');self.client.force_login(user)
  response=self.client.get(reverse('calculator'));self.assertEqual(response.status_code,200)
  self.assertContains(response,'id="calculator-back-config"')
  self.assertContains(response,'data-home="/"')
  self.assertContains(response,'data-calculator="/calculator/"')
  self.assertContains(response,'/static/js/calculator.js?v=back2')
  self.assertContains(response,'/static/js/app.js?v=filter2')
