"""One-time import of a trusted Django JSON dump into a dedicated, empty PostgreSQL DB."""
import json
import importlib
from collections import Counter
from pathlib import Path
from django.apps import apps
from django.core.management import BaseCommand, CommandError, call_command
from django.db import connection, transaction

class Command(BaseCommand):
    help = 'Import a trusted legacy JSON dump into an empty dedicated PostgreSQL database.'

    def add_arguments(self, parser):
        parser.add_argument('fixture', help='Path to a trusted JSON fixture exported by the legacy installation')
        parser.add_argument('--confirm-empty-dedicated-db', action='store_true', help='Confirm the target is a new dedicated RasCheck database')

    def handle(self, *args, **options):
        if connection.vendor != 'postgresql':
            raise CommandError('The target must be PostgreSQL.')
        if not options['confirm_empty_dedicated_db']:
            raise CommandError('Confirm that the target is a new dedicated RasCheck database using --confirm-empty-dedicated-db.')
        path = Path(options['fixture']).resolve()
        if path.suffix.lower() != '.json' or not path.is_file():
            raise CommandError('The fixture must be an existing trusted JSON file.')
        try:
            with path.open(encoding='utf-8') as f:
                records = json.load(f)
            if not isinstance(records, list) or any(not isinstance(x, dict) or not isinstance(x.get('model'), str) for x in records):
                raise ValueError('Invalid fixture')
        except (ValueError, OSError, UnicodeError) as exc:
            raise CommandError('Could not read a valid JSON fixture.') from exc
        counts = Counter(item['model'].lower() for item in records)
        models = list(apps.get_models())
        allowed = {m._meta.label_lower for m in models if m._meta.app_label == 'core'} | {'auth.user', 'auth.group', 'admin.logentry'}
        unknown = set(counts) - allowed
        if unknown:
            raise CommandError('Fixture contains unexpected models: ' + ', '.join(sorted(unknown)))
        # A freshly migrated database contains Django metadata and the holiday seed only.
        checked = [m for m in models if m._meta.app_label == 'core' or m._meta.label_lower in {'auth.user', 'auth.group', 'admin.logentry', 'sessions.session'}]
        seed = {'core.iranianholiday', 'core.holidaycoverage'}
        with transaction.atomic():
            # Lock these tables so an accidental concurrent writer cannot invalidate the empty check.
            with connection.cursor() as cursor:
                tables = ', '.join(connection.ops.quote_name(m._meta.db_table) for m in checked)
                cursor.execute('LOCK TABLE ' + tables + ' IN ACCESS EXCLUSIVE MODE')
            for model in checked:
                if model._meta.label_lower not in seed and model._default_manager.exists():
                    raise CommandError('Target is not empty; import cancelled without changes: ' + model._meta.label_lower)
            # Never remove modified calendar data, even if the DB was mistakenly assumed empty.
            migration = importlib.import_module('core.migrations.0005_seed_holidays_1405')
            Holiday = apps.get_model('core', 'IranianHoliday')
            Coverage = apps.get_model('core', 'HolidayCoverage')
            expected = {(iso, title, category, public, migration.SOURCE) for iso, title, category, public in migration.DATA}
            actual = {(x.date.isoformat(), x.title, x.category, x.is_public_holiday, x.source_url) for x in Holiday.objects.all()}
            coverage = list(Coverage.objects.values_list('year', 'source_name', 'source_url', 'note'))
            expected_coverage = [(1405, 'تقویم رسمی کشور ۱۴۰۵؛ شورای مرکز تقویم دانشگاه تهران، نسخه بازنشر چپاتو', migration.SOURCE, 'نسخه تقویم اولیه؛ تغییرات بعدی و تعطیلات موردی به‌صورت خودکار دریافت نمی‌شوند.')]
            if actual != expected or coverage != expected_coverage:
                raise CommandError('Target calendar differs from the original seed; import cancelled without changes.')
            for label in seed:
                apps.get_model(label)._default_manager.all().delete()
            call_command('loaddata', str(path), verbosity=0)
            for model in checked:
                if model._meta.label_lower == 'sessions.session':
                    continue
                actual = model._default_manager.count()
                expected = counts.get(model._meta.label_lower, 0)
                if actual != expected:
                    raise CommandError(f'Imported row count mismatch for {model._meta.label_lower}: expected {expected}, found {actual}. Rolled back.')
        self.stdout.write(self.style.SUCCESS(f'Imported {len(records)} records. Existing sessions were not imported; users must sign in again.'))
