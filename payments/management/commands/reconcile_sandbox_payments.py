from django.core.management.base import BaseCommand
from payments.models import Attempt
from payments.services import check_attempt,recover_stale_requests
from payments.gateway import config,ConfigurationError
class Command(BaseCommand):
    help='Safely reconcile sandbox payments; does not initiate new payment attempts.'
    def handle(self,*args,**options):
        try:config()
        except ConfigurationError as exc:self.stderr.write(str(exc));return
        stale=recover_stale_requests();n=0
        for pk in Attempt.objects.filter(state__in=['pending','unknown'],authority__isnull=False).order_by('updated_at').values_list('pk',flat=True)[:100]:
            check_attempt(pk,inquiry_first=True);n+=1
        self.stdout.write(f'reconciled={n} manual_review={stale}')
