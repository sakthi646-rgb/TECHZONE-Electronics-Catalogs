from django.core.management.base import BaseCommand

from catalog.services import process_price_alerts


class Command(BaseCommand):
    help = 'Process active customer price drop alerts and send notifications for matching prices.'

    def handle(self, *args, **options):
        count = process_price_alerts()
        self.stdout.write(
            self.style.SUCCESS(f'Processed price alerts successfully. Triggered {count} alert(s).')
        )
