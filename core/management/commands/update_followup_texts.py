from django.core.management.base import BaseCommand, CommandError
from urllib.parse import urlsplit
from django.db import transaction
from core.followup_views import message_for
from core.models import FollowupDraft

class Command(BaseCommand):
    help = 'Update local draft text including invalidated drafts; never sends messages.'
    def add_arguments(self, parser):
        parser.add_argument('--site-url', default='', help='Public site root, e.g. https://example.com/')
    def handle(self, *args, **options):
        site_url=options['site_url'].strip()
        if site_url:
            try:parsed=urlsplit(site_url)
            except ValueError:raise CommandError('Use an absolute http(s) site root URL.')
            if parsed.scheme not in ('http','https') or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ('','/'):
                raise CommandError('Use an absolute http(s) site root URL.')
            site_url=site_url.rstrip('/')+'/'
        count=0
        with transaction.atomic():
            for draft in FollowupDraft.objects.select_for_update().select_related('cheque').filter(cheque__deleted_at__isnull=True).iterator(chunk_size=500):
                # Without an explicit site URL, keep any previously saved URL.
                last=draft.message.splitlines()[-1] if draft.message.splitlines() else ''
                try:previous=urlsplit(last)
                except ValueError:previous=urlsplit('')
                url=site_url or (last if previous.scheme in ('http','https') and previous.netloc else '')
                text=message_for(draft.cheque,draft.purpose,site_url=url)
                if draft.message!=text:
                    draft.message=text;draft.save(update_fields=['message']);count+=1
        self.stdout.write(self.style.SUCCESS(f'Updated {count} local drafts. Nothing was sent.'))
