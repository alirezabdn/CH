"""Shared purpose/channel eligibility. Empty channel is legacy compatibility."""
from django.db.models import Q


def eligible_q(channel, purpose, prefix=''):
    if channel not in ('sms','call') or purpose not in ('due','registration'):raise ValueError
    allowed=('',channel,'both')  # Existing service choices predate channel selection.
    if purpose=='due':
        return Q(**{prefix+'status__in':('pending','bounced'),prefix+'unpaid_reported':True,
                   prefix+'followup_choice':'service',prefix+'due_followup_channels__in':allowed})
    return Q(**{prefix+'registered_checked':False,prefix+'registration_followup_choice':'service',
                prefix+'registration_followup_channels__in':allowed}) & ~Q(**{prefix+'status__in':('paid','void')})


def allowed(cheque, purpose, channel):
    if cheque.status in ('paid','void'):return False
    if purpose=='due':
        return cheque.status in ('pending','bounced') and cheque.unpaid_reported and cheque.followup_choice=='service' and cheque.due_followup_channels in ('',channel,'both')
    return not cheque.registered_checked and cheque.registration_followup_choice=='service' and cheque.registration_followup_channels in ('',channel,'both')
