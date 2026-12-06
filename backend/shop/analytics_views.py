"""Validated event intake and permission-scoped reporting."""
import uuid
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from decimal import Decimal
from django.conf import settings
from django.core import signing
from django.db.models import Count, Exists, OuterRef, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .analytics import (BROWSER_KINDS, CAMPAIGN_RE, CONSENT_COOKIE, PRODUCT_RE, ROUTES,
                        SESSION_COOKIE, clear_session_cookie, create_session,
                        session_from_cookie, set_session_cookie, tracking_allowed)
from .dashboard_views import guard, page_args, paginated
from .models import AnalyticsEvent, AnalyticsSession, Category, Order, Product
from .views import error, strict_csrf, throttle


@strict_csrf
@api_view(['POST'])
@permission_classes([AllowAny])
def consent_view(request):
    agree = request.data.get('consent') is True
    if agree and (request.META.get('HTTP_DNT') == '1' or request.META.get('HTTP_SEC_GPC') == '1'):
        return error('Browser tracking preference prevents analytics collection.', 409)
    response = Response({'consent': agree})
    if agree:
        response.set_cookie(CONSENT_COOKIE, signing.dumps('yes', salt='pn-consent'),
                            max_age=180 * 86400, httponly=True, secure=not settings.DEBUG, samesite='Lax')
    else:
        session = session_from_cookie(request)
        if session: session.delete()
        response.delete_cookie(CONSENT_COOKIE, samesite='Lax')
        clear_session_cookie(response)
    return response


@strict_csrf
@api_view(['POST'])
@permission_classes([AllowAny])
def delete_analytics_view(request):
    session = session_from_cookie(request)
    if session: session.delete()
    response = Response({'deleted': bool(session)})
    clear_session_cookie(response)
    return response


def validate_event(value):
    if not isinstance(value, dict) or set(value) - {'event_id', 'kind', 'route', 'product_id', 'category_slug', 'query_length', 'result_count', 'campaign'}:
        raise ValueError('Unrecognized event fields.')
    if value.get('kind') not in BROWSER_KINDS or value.get('route') not in ROUTES:
        raise ValueError('Unknown event type or route.')
    try: event_id = uuid.UUID(str(value.get('event_id', '')))
    except ValueError: raise ValueError('Valid event ID required.')
    product_id = value.get('product_id') or ''
    category_slug = value.get('category_slug') or ''
    if product_id and (not isinstance(product_id, str) or not PRODUCT_RE.fullmatch(product_id) or not Product.objects.filter(pk=product_id).exists()):
        raise ValueError('Invalid product reference.')
    if category_slug and (not isinstance(category_slug, str) or not Category.objects.filter(slug=category_slug).exists()):
        raise ValueError('Invalid category reference.')
    query_length = value.get('query_length')
    result_count = value.get('result_count')
    for name, number, maximum in (('query_length', query_length, 200), ('result_count', result_count, 10000)):
        if number is not None and (isinstance(number, bool) or not isinstance(number, int) or number < 0 or number > maximum):
            raise ValueError(f'Invalid {name}.')
    campaign = value.get('campaign') or {}
    if not isinstance(campaign, dict) or set(campaign) - {'source', 'medium', 'campaign'}:
        raise ValueError('Invalid campaign metadata.')
    for item in campaign.values():
        if item and (not isinstance(item, str) or not CAMPAIGN_RE.fullmatch(item)):
            raise ValueError('Invalid campaign metadata.')
    if value['kind'] in (AnalyticsEvent.Kind.PRODUCT_VIEW, AnalyticsEvent.Kind.ADD, AnalyticsEvent.Kind.REMOVE) and not product_id:
        raise ValueError('Product reference required.')
    if value['kind'] == AnalyticsEvent.Kind.CATEGORY and not category_slug:
        raise ValueError('Category reference required.')
    if value['kind'] == AnalyticsEvent.Kind.SEARCH and (query_length is None or result_count is None):
        raise ValueError('Search length and result count required.')
    return {'event_id': event_id, 'kind': value['kind'], 'route': value['route'],
            'product_id': product_id, 'category_slug': category_slug,
            'query_length': query_length, 'result_count': result_count}


@strict_csrf
@api_view(['POST'])
@permission_classes([AllowAny])
def ingest_view(request):
    if not tracking_allowed(request): return error('Analytics consent is not active.', 403)
    if int(request.META.get('CONTENT_LENGTH') or 0) > 16384:
        return error('Event batch is too large.', 413)
    if not throttle(request, 'analytics', 'events', limit=120, minutes=1):
        return error('Analytics rate limit reached.', 429)
    incoming = request.data.get('events')
    if not isinstance(incoming, list) or not 1 <= len(incoming) <= 20:
        return error('Send 1 to 20 events.')
    try: cleaned = [validate_event(item) for item in incoming]
    except ValueError as exc: return error(str(exc))
    existing_ids = set(AnalyticsEvent.objects.filter(event_id__in=[item['event_id'] for item in cleaned]).values_list('event_id', flat=True))
    if len(existing_ids) == len({item['event_id'] for item in cleaned}):
        return Response({'accepted': 0, 'duplicates': len(cleaned)})
    session = session_from_cookie(request)
    if not session:
        session = create_session(request, incoming[0])
    accepted = 0
    now = timezone.now()
    for item in cleaned:
        _, created = AnalyticsEvent.objects.get_or_create(event_id=item.pop('event_id'), defaults={**item, 'session': session, 'occurred_at': now})
        accepted += int(created)
    session.last_seen_at = now
    session.save(update_fields=['last_seen_at'])
    response = Response({'accepted': accepted, 'duplicates': len(cleaned) - accepted})
    set_session_cookie(response, session)
    return response


def date_bounds(request):
    today = timezone.now().date()
    try:
        end = date.fromisoformat(request.query_params.get('to', today.isoformat()))
        start = date.fromisoformat(request.query_params.get('from', (today - timedelta(days=29)).isoformat()))
    except ValueError: raise ValueError('Use ISO dates (YYYY-MM-DD).')
    if end < start or (end-start).days > 365 or end > today + timedelta(days=1):
        raise ValueError('Choose an ordered date range of at most 366 days.')
    return datetime.combine(start, time.min, dt_timezone.utc), datetime.combine(end + timedelta(days=1), time.min, dt_timezone.utc)


def cohort(request):
    start, end = date_bounds(request)
    sessions = AnalyticsSession.objects.filter(started_at__gte=start, started_at__lt=end)
    events = AnalyticsEvent.objects.filter(session__in=sessions, occurred_at__gte=start, occurred_at__lt=end)
    return start, end, sessions, events


def percent(numerator, denominator):
    return round(numerator * 100 / denominator, 1) if denominator else None


def event_session_count(events, kind):
    return events.filter(kind=kind).values('session_id').distinct().count()


def summary_data(request):
    start, end, sessions, events = cohort(request)
    order_qs = Order.objects.filter(created_at__gte=start, created_at__lt=end, user__is_staff=False).exclude(user_id__in=settings.ANALYTICS_EXCLUDE_USER_IDS)
    observed = sessions.count()
    order_sessions = event_session_count(events, AnalyticsEvent.Kind.ORDER)
    daily_sessions = {row['day'].isoformat(): row['count'] for row in sessions.annotate(day=TruncDate('started_at')).values('day').annotate(count=Count('id'))}
    daily_orders = {row['day'].isoformat(): row['count'] for row in order_qs.annotate(day=TruncDate('created_at')).values('day').annotate(count=Count('id'))}
    days = [(start.date() + timedelta(days=i)).isoformat() for i in range((end.date()-start.date()).days)]
    product_counts = list(events.filter(kind=AnalyticsEvent.Kind.PRODUCT_VIEW).exclude(product_id='').values('product_id').annotate(count=Count('id')).order_by('-count', 'product_id')[:10])
    product_names = dict(Product.objects.filter(pk__in=[p['product_id'] for p in product_counts]).values_list('id', 'name'))
    return {
        'timezone': 'UTC', 'from': start.date().isoformat(), 'to': (end.date()-timedelta(days=1)).isoformat(),
        'observed_sessions': observed,
        'product_views': events.filter(kind=AnalyticsEvent.Kind.PRODUCT_VIEW).count(),
        'add_to_cart_sessions': event_session_count(events, AnalyticsEvent.Kind.ADD),
        'checkout_starts': events.filter(kind=AnalyticsEvent.Kind.CHECKOUT).count(),
        'created_orders': order_qs.count(),
        'observed_order_sessions': order_sessions,
        'session_to_order_conversion': percent(order_sessions, observed),
        'unpaid_demo_order_value': str(order_qs.filter(payment_status=Order.PaymentStatus.UNPAID).aggregate(total=Sum('subtotal'))['total'] or Decimal('0.00')),
        'paid_revenue': '0.00',
        'top_products': [{'id': p['product_id'], 'name': product_names.get(p['product_id'], p['product_id']), 'views': p['count']} for p in product_counts],
        'top_entry_pages': list(sessions.values('entry_route').annotate(count=Count('id')).order_by('-count', 'entry_route')[:10]),
        'traffic_sources': list(sessions.values('source').annotate(count=Count('id')).order_by('-count', 'source')[:10]),
        'daily': [{'date': day, 'sessions': daily_sessions.get(day, 0), 'orders': daily_orders.get(day, 0)} for day in days],
    }


@api_view(['GET'])
def summary_view(request):
    denied = guard(request, 'view_analyticssession')
    if denied: return denied
    try: return Response(summary_data(request))
    except ValueError as exc: return error(str(exc))


STEPS = [AnalyticsEvent.Kind.PRODUCT_VIEW, AnalyticsEvent.Kind.ADD, AnalyticsEvent.Kind.CHECKOUT, AnalyticsEvent.Kind.ORDER]

def funnel_data(request):
    _, _, sessions, events = cohort(request)
    counts = [0, 0, 0, 0]
    current_id = None; progress = 0
    for session_id, kind in events.order_by('session_id', 'occurred_at', 'id').values_list('session_id', 'kind').iterator(chunk_size=1000):
        if session_id != current_id:
            current_id = session_id; progress = 0
        if progress < len(STEPS) and kind == STEPS[progress]:
            counts[progress] += 1; progress += 1
    return {'timezone': 'UTC', 'eligible_sessions': sessions.count(),
            'steps': [{'kind': kind, 'sessions': count,
                       'step_conversion': percent(count, counts[i-1]) if i else percent(count, sessions.count()),
                       'drop_off': round(100 - count * 100 / counts[i-1], 1) if i and counts[i-1] else None}
                      for i, (kind, count) in enumerate(zip(STEPS, counts))],
            'definition': 'Sessions starting in the selected UTC range. Each later step must be observed after the preceding step within that same session and date range.'}


@api_view(['GET'])
def funnel_view(request):
    denied = guard(request, 'view_analyticssession')
    if denied: return denied
    try: return Response(funnel_data(request))
    except ValueError as exc: return error(str(exc))


def outcome_annotations(sessions, events):
    return sessions.annotate(
        has_order=Exists(events.filter(session_id=OuterRef('pk'), kind=AnalyticsEvent.Kind.ORDER)),
        has_checkout=Exists(events.filter(session_id=OuterRef('pk'), kind=AnalyticsEvent.Kind.CHECKOUT)),
        has_cart=Exists(events.filter(session_id=OuterRef('pk'), kind=AnalyticsEvent.Kind.ADD)),
    )


def outcome(session):
    return 'order' if session.has_order else 'checkout' if session.has_checkout else 'cart' if session.has_cart else 'browse'


@api_view(['GET'])
def sessions_view(request):
    denied = guard(request, 'view_analyticssession')
    if denied: return denied
    try: _, _, sessions, events = cohort(request)
    except ValueError as exc: return error(str(exc))
    for field in ('entry_route', 'source', 'device_category'):
        value = request.query_params.get(field, '')
        if value: sessions = sessions.filter(**{field: value})
    sessions = outcome_annotations(sessions, events)
    selected = request.query_params.get('outcome', '')
    if selected == 'order': sessions = sessions.filter(has_order=True)
    elif selected == 'checkout': sessions = sessions.filter(has_order=False, has_checkout=True)
    elif selected == 'cart': sessions = sessions.filter(has_order=False, has_checkout=False, has_cart=True)
    elif selected == 'browse': sessions = sessions.filter(has_order=False, has_checkout=False, has_cart=False)
    path = request.query_params.get('path', '')
    if path:
        allowed_paths = {p['path'] for p in common_paths_data(request)['paths']}
        if path not in allowed_paths: return error('Unknown path filter.')
        matching = []
        for sid, steps in grouped_paths(events):
            if path == ' > '.join(steps): matching.append(sid)
        sessions = sessions.filter(pk__in=matching)
    sessions = sessions.order_by('-started_at')
    return paginated(sessions, request, lambda s: {'id': str(s.id), 'started_at': s.started_at.isoformat(),
        'last_seen_at': s.last_seen_at.isoformat(), 'entry_route': s.entry_route,
        'source': s.source, 'device_category': s.device_category, 'outcome': outcome(s)})


@api_view(['GET'])
def session_detail_view(request, session_id):
    denied = guard(request, 'view_analyticssession')
    if denied: return denied
    session = AnalyticsSession.objects.filter(pk=session_id).first()
    if not session: return error('Session not found.', 404)
    try: page, size = page_args(request)
    except ValueError as exc: return error(str(exc))
    queryset = session.events.select_related('order').order_by('occurred_at', 'id')
    count = queryset.count()
    offset = (page - 1) * size
    previous_event = queryset[offset - 1] if offset else None
    previous = None; events = []
    if previous_event: previous = previous_event.occurred_at
    for event in queryset[offset:offset + size]:
        events.append({'event_id': str(event.event_id), 'kind': event.kind, 'route': event.route,
                       'product_id': event.product_id, 'category_slug': event.category_slug,
                       'query_length': event.query_length, 'result_count': event.result_count,
                       'order_id': str(event.order_id) if event.kind == AnalyticsEvent.Kind.ORDER and event.order_id else None,
                       'occurred_at': event.occurred_at.isoformat(),
                       'seconds_since_previous': round((event.occurred_at - previous).total_seconds()) if previous else None})
        previous = event.occurred_at
    return Response({'id': str(session.id), 'started_at': session.started_at.isoformat(),
                     'entry_route': session.entry_route, 'source': session.source,
                     'device_category': session.device_category, 'events': events,
                     'event_count': count, 'page': page, 'page_size': size,
                     'note': 'Time between observations does not indicate continuous attention.'})


def grouped_paths(events):
    current = None; steps = []
    for session_id, kind in events.order_by('session_id', 'occurred_at', 'id').values_list('session_id', 'kind').iterator(chunk_size=1000):
        if session_id != current:
            if current is not None: yield current, steps
            current = session_id; steps = []
        if kind in STEPS and (not steps or steps[-1] != kind) and len(steps) < 4:
            steps.append(kind)
    if current is not None: yield current, steps


def common_paths_data(request):
    _, _, sessions, events = cohort(request)
    counts = Counter(' > '.join(steps) for _, steps in grouped_paths(events) if steps)
    return {'eligible_sessions': sessions.count(),
            'paths': [{'path': path, 'sessions': count} for path, count in counts.most_common(10)]}


@api_view(['GET'])
def common_paths_view(request):
    denied = guard(request, 'view_analyticssession')
    if denied: return denied
    try: return Response(common_paths_data(request))
    except ValueError as exc: return error(str(exc))
