from datetime import timedelta

from django.db.models import Count, OuterRef, Q, Subquery

from main.models import Bid

AUCTION_DURATION = timedelta(hours=24)
BID_EXTENSION = timedelta(minutes=30)


def format_rupiah(amount):
    formatted = f'{amount:,.2f}'.replace(',', '_').replace('.', ',').replace('_', '.')
    return 'Rp' + (formatted[:-3] if formatted.endswith(',00') else formatted)


def calculate_auction_end_at(first_bid_at, approved_bid_count):
    if first_bid_at is None:
        return None
    return first_bid_at + AUCTION_DURATION + BID_EXTENSION * max(approved_bid_count - 1, 0)


def annotate_auction_listings(queryset):
    highest_bid = Bid.objects.filter(
        listing_id=OuterRef('pk'), status=Bid.Status.APPROVED,
    ).order_by('-amount', 'approved_at', 'pk')
    first_bid = Bid.objects.filter(
        listing_id=OuterRef('pk'), status=Bid.Status.APPROVED,
    ).order_by('approved_at', 'pk')
    return queryset.annotate(
        auction_highest_bid=Subquery(highest_bid.values('amount')[:1]),
        auction_first_bid_at=Subquery(first_bid.values('approved_at')[:1]),
        auction_bid_count=Count('bids', filter=Q(bids__status=Bid.Status.APPROVED)),
        auction_pending_bid_count=Count('bids', filter=Q(bids__status=Bid.Status.PENDING)),
    )
