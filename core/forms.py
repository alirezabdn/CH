import re
import jdatetime
from django import forms
from .models import Cheque

DIGITS = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')
def normalize(value):
    return str(value or '').translate(DIGITS).strip()

BANKS = [('', 'لطفاً بانک را انتخاب کنید'), ('ملی','ملی'), ('ملت','ملت'), ('صادرات','صادرات'), ('سپه','سپه'), ('تجارت','تجارت'), ('کشاورزی','کشاورزی'), ('مسکن','مسکن'), ('پست بانک','پست بانک'), ('رفاه کارگران','رفاه کارگران'), ('توسعه تعاون','توسعه تعاون'), ('صنعت و معدن','صنعت و معدن'), ('توسعه صادرات','توسعه صادرات'), ('پاسارگاد','پاسارگاد'), ('پارسیان','پارسیان'), ('سامان','سامان'), ('اقتصاد نوین','اقتصاد نوین'), ('کارآفرین','کارآفرین'), ('شهر','شهر'), ('دی','دی'), ('سینا','سینا'), ('خاورمیانه','خاورمیانه'), ('گردشگری','گردشگری'), ('ایران زمین','ایران زمین'), ('قرض الحسنه مهر ایران','قرض الحسنه مهر ایران'), ('قرض الحسنه رسالت','قرض الحسنه رسالت'), ('سایر','سایر')]

def date_part(label, placeholder, length):
    return forms.CharField(label=label, max_length=length, widget=forms.TextInput(attrs={'placeholder':placeholder, 'inputmode':'numeric', 'autocomplete':'off', 'aria-label':label}))

class ChequeForm(forms.ModelForm):
    received_year = date_part('سال تاریخ دریافت چک', 'سال', 4)
    received_month = date_part('ماه تاریخ دریافت چک', 'ماه', 2)
    received_day = date_part('روز تاریخ دریافت چک', 'روز', 2)
    due_year = date_part('سال تاریخ سررسید', 'سال', 4)
    due_month = date_part('ماه تاریخ سررسید', 'ماه', 2)
    due_day = date_part('روز تاریخ سررسید', 'روز', 2)
    bank = forms.ChoiceField(label='انتخاب بانک', choices=BANKS)
    sayad_id = forms.CharField(label='شناسه صیادی', max_length=19, widget=forms.TextInput(attrs={'inputmode':'numeric', 'placeholder':'شناسه ۱۶ رقمی صیاد', 'autocomplete':'off'}))
    serial = forms.CharField(label='شماره سریال چک', max_length=80, widget=forms.TextInput(attrs={'placeholder':'مثال: AB۱۲۳۴۵۶۷۸'}))
    amount = forms.CharField(label='مبلغ چک', max_length=30, widget=forms.TextInput(attrs={'placeholder':'مثال: ۱۰٬۰۰۰٬۰۰۰', 'inputmode':'numeric'}))
    issuer = forms.CharField(label='از کی گرفتی', max_length=150, widget=forms.TextInput(attrs={'placeholder':'نام شخصی که چک را از او دریافت کردید', 'list':'contact-names'}))
    beneficiary = forms.CharField(label='به کی می‌خوای خرجش کنی', max_length=150, widget=forms.TextInput(attrs={'placeholder':'نام شخصی که می‌خواهید چک را به او واگذار کنید', 'list':'contact-names'}))
    notes = forms.CharField(label='شرح چک', required=False, widget=forms.Textarea(attrs={'rows':2, 'placeholder':'مثلاً بابت خرید کالا / تسویه حساب / ...'}))
    class Meta:
        model = Cheque
        fields = ['bank', 'sayad_id', 'serial', 'amount', 'issuer', 'beneficiary', 'notes']
    def clean_amount(self):
        value = normalize(self.cleaned_data['amount']).replace(',', '').replace('٬', '').replace(' ', '')
        if not re.fullmatch(r'[0-9]+', value) or not 0 < int(value) <= 9_000_000_000_000_000:
            raise forms.ValidationError('مبلغ معتبر و بزرگ‌تر از صفر را به تومان وارد کنید.')
        return int(value)
    def clean_sayad_id(self):
        value = normalize(self.cleaned_data['sayad_id']).replace(' ', '')
        if not re.fullmatch(r'[0-9]{16}', value):
            raise forms.ValidationError('شناسه صیادی باید دقیقاً ۱۶ رقم باشد.')
        return value
    def clean(self):
        data = super().clean()
        for prefix, label in [('received', 'تاریخ دریافت چک'), ('due', 'تاریخ سررسید')]:
            keys = [f'{prefix}_year', f'{prefix}_month', f'{prefix}_day']
            if not all(data.get(key) for key in keys):
                continue
            try:
                parts = [normalize(data[key]) for key in keys]
                if not all(re.fullmatch(r'[0-9]+', x) for x in parts): raise ValueError
                year, month, day = map(int, parts)
                if not 1300 <= year <= 1500: raise ValueError
                data[f'{prefix}_date'] = jdatetime.date(year, month, day).togregorian()
            except ValueError:
                self.add_error(f'{prefix}_day', f'{label} شمسی معتبر نیست.')
        return data

class ChequeEditForm(ChequeForm):
    status = forms.ChoiceField(label='وضعیت چک', choices=Cheque._meta.get_field('status').choices)
    registered_checked = forms.ChoiceField(label='وضعیت ثبت به نام من (اعلام شخصی)', choices=[('yes','ثبت شده'),('no','ثبت نشده / بررسی نکرده‌ام')])
    class Meta(ChequeForm.Meta):
        fields = ChequeForm.Meta.fields + ['status', 'registered_checked']
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cheque = self.instance
        if cheque and cheque.pk:
            for prefix, date in [('received', cheque.received_date), ('due', cheque.due_date)]:
                if date:
                    jalali_date = jdatetime.date.fromgregorian(date=date)
                    self.initial[f'{prefix}_year'] = jalali_date.year
                    self.initial[f'{prefix}_month'] = f'{jalali_date.month:02}'
                    self.initial[f'{prefix}_day'] = f'{jalali_date.day:02}'
            self.initial['registered_checked'] = 'yes' if cheque.registered_checked else 'no'
    def clean_registered_checked(self):
        return self.cleaned_data['registered_checked'] == 'yes'

class PartyDetailsForm(forms.Form):
    name = forms.CharField(label='نام شخص یا شرکت', max_length=150)
    mobile = forms.CharField(label='شماره همراه', max_length=11, required=False, widget=forms.TextInput(attrs={'inputmode':'numeric','placeholder':'اختیاری، مانند ۰۹۱۲۳۴۵۶۷۸۹'}))
    def clean_mobile(self):
        value=normalize(self.cleaned_data.get('mobile'))
        if value and not re.fullmatch(r'09[0-9]{9}',value):
            raise forms.ValidationError('شماره همراه ایرانی باید ۱۱ رقم و با ۰۹ شروع شود.')
        return value

class ChequeCreateForm(ChequeForm):
    issuer = forms.CharField(label='نام صادر کننده چک', max_length=150, required=False, widget=forms.TextInput(attrs={'placeholder':'نام صادر کننده چک'}))
    beneficiary = forms.CharField(label='نام شخص/شرکت', max_length=150, required=False, widget=forms.TextInput(attrs={'placeholder':'نام شخص/شرکت'}))
    receiving_type = forms.ChoiceField(label='از کی گرفتی', choices=[('', 'لطفاً انتخاب کنید'),('received','نوع دریافتی')])
    receiving_source = forms.ChoiceField(label='انتخاب نوع دریافتی', choices=[('self','چک برای خودم می‌باشد'),('other','شخص/شرکت دیگر')], required=False, initial='self', widget=forms.RadioSelect)
    self_phone = forms.CharField(label='شماره تلفن خود', max_length=20, required=False, widget=forms.TextInput(attrs={'placeholder':'شماره تلفن خود را وارد کنید','inputmode':'tel'}))
    spending_owner_phone = forms.CharField(label='شماره تلفن خودم', max_length=20, required=False, widget=forms.TextInput(attrs={'placeholder':'شماره تلفن خود را وارد کنید','inputmode':'tel'}))
    spending_type = forms.ChoiceField(label='به کی می‌خوای خرجش کنی', choices=[('', 'لطفاً انتخاب کنید'),('payment','نوع پرداختی'),('undecided','هنوز تصمیم نگرفتم')])
    spending_destination = forms.ChoiceField(label='انتخاب نوع پرداختی', choices=[('self','به خودم خرج می‌کنم'),('other','شخص/شرکت دیگر')], required=False, initial='self', widget=forms.RadioSelect)
    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        for i in range(1,11):
            self.fields[f'other_phone_{i}'] = forms.CharField(label=f'شماره تلفن {i}', max_length=20, required=False, widget=forms.TextInput(attrs={'placeholder':'شماره تلفن','inputmode':'tel','data-phone-index':i}))
    @staticmethod
    def clean_phone(value):
        value=normalize(value).replace(' ','').replace('-','')
        if value and not re.fullmatch(r'0[1-9][0-9]{9}',value):
            raise forms.ValidationError('شماره تلفن ایرانی ۱۱ رقمی معتبر وارد کنید، مانند ۰۹۱۲۳۴۵۶۷۸۹ یا ۰۲۱۱۲۳۴۵۶۷۸.')
        return value
    def clean(self):
        data=super().clean()
        source=data.get('receiving_source')
        destination=data.get('spending_destination')
        if data.get('receiving_type') == 'received':
            if source not in ('self','other'):
                self.add_error('receiving_source','لطفاً یکی از دو گزینه را انتخاب کنید.')
            elif source == 'self':
                data['issuer']='چک برای خودم می‌باشد'
                try:
                    phone=self.clean_phone(data.get('self_phone'))
                    if not phone:self.add_error('self_phone','شماره تلفن را وارد کنید.')
                    data['receiving_phones']=[phone] if phone else []
                except forms.ValidationError as e:self.add_error('self_phone',e)
            else:
                if not data.get('issuer'):self.add_error('issuer','نام صادر کننده چک را وارد کنید.')
                phones=[]
                for i in range(1,11):
                    name=f'other_phone_{i}'
                    try:
                        phone=self.clean_phone(data.get(name))
                        if phone and phone not in phones:phones.append(phone)
                    except forms.ValidationError as e:self.add_error(name,e)
                if not data.get('other_phone_1') and 'other_phone_1' not in self.errors:self.add_error('other_phone_1','شماره تلفن اول را وارد کنید.')
                data['receiving_phones']=phones
        if data.get('spending_type') == 'undecided':
            data['spending_destination']='undecided';data['beneficiary']='هنوز تصمیم نگرفتم'
            try:
                phone=self.clean_phone(data.get('spending_owner_phone'))
                if not phone:self.add_error('spending_owner_phone','شماره تلفن خود را وارد کنید.')
                data['spending_owner_phone']=phone
            except forms.ValidationError as e:self.add_error('spending_owner_phone',e)
        else:
            data['spending_owner_phone']=''
        if data.get('spending_type') == 'payment':
            if destination not in ('self','other'):
                self.add_error('spending_destination','لطفاً یکی از دو گزینه را انتخاب کنید.')
            elif destination == 'self':data['beneficiary']='به خودم خرج می‌کنم'
            elif not data.get('beneficiary'):self.add_error('beneficiary','نام شخص یا شرکت را وارد کنید.')
        return data

class PartyAssignmentForm(PartyDetailsForm):
    party_choice=forms.ChoiceField(label='انتخاب شخص یا شرکت', choices=[])
    name=forms.CharField(label='نام شخص جدید', max_length=150, required=False)
    def __init__(self, *args, user, **kwargs):
        from .models import Party
        super().__init__(*args, **kwargs)
        self.parties=list(Party.objects.filter(owner=user).order_by('name','pk'))
        self.fields['party_choice'].choices=[('','انتخاب کنید'),('new','+ ایجاد شخص یا شرکت جدید')]+[(str(p.pk),f'{p.name} — کد {p.pk}' + (f' — {p.mobile}' if p.mobile else '')) for p in self.parties]
        self.party_map={str(p.pk):p for p in self.parties}
    def clean_mobile(self):
        if self.data.get('party_choice') != 'new': return ''
        return super().clean_mobile()
    def clean(self):
        data=super().clean()
        if data.get('party_choice')=='new' and not data.get('name'):
            self.add_error('name','نام شخص یا شرکت جدید را وارد کنید.')
        return data
