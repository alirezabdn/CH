from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from core.models import LoginOTP, AuthThrottle

class Command(BaseCommand):
    help='Remove old expired login challenges and throttle buckets (schedule daily).'
    def handle(self,*args,**options):
        now=timezone.now()
        challenges,_=LoginOTP.objects.filter(expires_at__lt=now-timedelta(days=1)).delete()
        # Failed delivery can leave an empty challenge row.
        empty,_=LoginOTP.objects.filter(expires_at__isnull=True).delete()
        buckets,_=AuthThrottle.objects.filter(window_started_at__lt=now-timedelta(days=2)).delete()
        self.stdout.write(f'Deleted {challenges+empty} old challenges and {buckets} old throttle buckets.')
