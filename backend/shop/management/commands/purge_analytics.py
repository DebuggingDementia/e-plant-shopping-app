from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone
from shop.models import AnalyticsSession

class Command(BaseCommand):
    help = 'Delete analytics sessions and cascading events older than ANALYTICS_RETENTION_DAYS.'
    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(days=settings.ANALYTICS_RETENTION_DAYS)
        count, _ = AnalyticsSession.objects.filter(started_at__lt=cutoff).delete()
        self.stdout.write(f'Deleted {count} analytics rows older than {settings.ANALYTICS_RETENTION_DAYS} days.')
