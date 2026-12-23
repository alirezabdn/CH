from django.db import migrations
from datetime import date

SOURCE = "https://chapato.ir/admintemplate/files/images/20251210164523_1405_calendar.pdf"
DATA = [('2026-03-21', 'آغاز نوروز و عید سعید فطر', 'mixed', True), ('2026-03-22', 'عید نوروز و تعطیلی عید سعید فطر', 'mixed', True), ('2026-03-23', 'عید نوروز', 'national', True), ('2026-03-24', 'عید نوروز', 'national', True), ('2026-04-01', 'روز جمهوری اسلامی ایران', 'national', True), ('2026-04-02', 'روز طبیعت', 'national', True), ('2026-04-14', 'شهادت امام جعفر صادق (ع)', 'religious', True), ('2026-05-27', 'عید سعید قربان', 'religious', True), ('2026-06-04', 'رحلت امام خمینی (ره) و عید سعید غدیر خم', 'mixed', True), ('2026-06-05', 'قیام ۱۵ خرداد', 'national', True), ('2026-06-24', 'تاسوعای حسینی', 'religious', True), ('2026-06-25', 'عاشورای حسینی', 'religious', True), ('2026-08-04', 'اربعین حسینی', 'religious', True), ('2026-08-12', 'رحلت پیامبر اکرم (ص) و شهادت امام حسن مجتبی (ع)', 'religious', True), ('2026-08-13', 'شهادت امام رضا (ع)', 'religious', True), ('2026-08-21', 'شهادت امام حسن عسکری (ع)', 'observance', False), ('2026-08-30', 'ولادت پیامبر اکرم (ص) و امام جعفر صادق (ع)', 'religious', True), ('2026-11-13', 'شهادت حضرت فاطمه زهرا (س)', 'religious', True), ('2026-12-23', 'ولادت امام علی (ع)', 'religious', True), ('2027-01-06', 'مبعث پیامبر اکرم (ص)', 'religious', True), ('2027-01-24', 'ولادت حضرت قائم (عج) و نیمه شعبان', 'religious', True), ('2027-02-11', 'پیروزی انقلاب اسلامی ایران', 'national', True), ('2027-02-28', 'شهادت امام علی (ع)', 'religious', True), ('2027-03-10', 'عید سعید فطر', 'religious', True), ('2027-03-11', 'تعطیلی عید سعید فطر', 'religious', True), ('2027-03-20', 'روز ملی شدن صنعت نفت ایران', 'national', True)]

def load_1405(apps,schema_editor):
    Holiday=apps.get_model('core','IranianHoliday')
    Coverage=apps.get_model('core','HolidayCoverage')
    Coverage.objects.get_or_create(year=1405,defaults={'source_name':'تقویم رسمی کشور ۱۴۰۵؛ شورای مرکز تقویم دانشگاه تهران، نسخه بازنشر چپاتو','source_url':SOURCE,'note':'نسخه تقویم اولیه؛ تغییرات بعدی و تعطیلات موردی به‌صورت خودکار دریافت نمی‌شوند.'})
    for iso,title,kind,public in DATA:
        Holiday.objects.get_or_create(date=date.fromisoformat(iso),defaults={'title':title,'category':kind,'is_public_holiday':public,'source_url':SOURCE})

class Migration(migrations.Migration):
    dependencies=[('core','0004_holidaycoverage_iranianholiday')]
    operations=[migrations.RunPython(load_1405,migrations.RunPython.noop)]
