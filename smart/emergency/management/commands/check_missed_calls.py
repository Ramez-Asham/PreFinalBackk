from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
import logging

from emergency.models import CallRecord
from shared.utils import send_expo_push

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Mark calls still ringing after 45 seconds as missed'

    def handle(self, *args, **options):
        timeout = timedelta(seconds=45)
        cutoff = timezone.now() - timeout

        stale_calls = CallRecord.objects(
            status__in=['initiated', 'ringing'],
            started_at__lt=cutoff
        )

        count = 0
        for call in stale_calls:
            call.status = 'missed'
            call.ended_at = timezone.now()
            call.end_reason = 'timeout'
            call.save()
            logger.info(f"[CALL] Auto-missed call {call.id} (stale since {call.started_at})")

            caller_fcm = getattr(call.caller, 'fcm_token', None)
            if caller_fcm:
                try:
                    send_expo_push(caller_fcm, data={
                        'type': 'call_missed',
                        'call_id': str(call.id),
                        'reason': 'timeout',
                    })
                except Exception as e:
                    logger.error(f"[CALL] Error notifying caller of missed call: {e}")

            count += 1

        if count:
            self.stdout.write(self.style.SUCCESS(f"Missed {count} stale call(s)"))
