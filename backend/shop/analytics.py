"""Consent-aware first-party observations; never stores PII or auth secrets."""
import re
import logging
import uuid
from datetime import timedelta
from django.conf import settings
from django.core import signing
from django.utils import timezone
from .models import AnalyticsEvent, AnalyticsSession

SESSION_COOKIE = 'pn_analytics'
CONSENT_COOKIE = 'pn_analytics_consent'
SESSION_MINUTES = 30
BROWSER_KINDS = {
    AnalyticsEvent.Kind.PAGE_VIEW, AnalyticsEvent.Kind.PRODUCT_VIEW,
    AnalyticsEvent.Kind.SEARCH, AnalyticsEvent.Kind.CATEGORY,
    AnalyticsEvent.Kind.ADD, AnalyticsEvent.Kind.REMOVE, AnalyticsEvent.Kind.CHECKOUT,
}
ROUTES = {'home', 'catalog', 'product', 'checkout', 'account'}
CAMPAIGN_RE = re.compile(r'^[a-zA-Z0-9 _.-]{1,60}$')
PRODUCT_RE = re.compile(r'^[a-z0-9-]{1,80}$')
logger = logging.getLogger(__name__)


def tracking_allowed(request):
    excluded = {value.strip() for value in settings.ANALYTICS_EXCLUDE_IPS if value.strip()}
    if (not settings.ANALYTICS_ENABLED or request.user.is_staff
            or request.user.is_authenticated and request.user.pk in settings.ANALYTICS_EXCLUDE_USER_IDS
            or request.META.get('REMOTE_ADDR') in excluded):
        return False
    if request.META.get('HTTP_DNT') == '1' or request.META.get('HTTP_SEC_GPC') == '1':
        return False
    try:
        return signing.loads(request.COOKIES.get(CONSENT_COOKIE, ''), salt='pn-consent') == 'yes'
    except signing.BadSignature:
        return False


def session_from_cookie(request):
    try:
        raw = signing.loads(request.COOKIES.get(SESSION_COOKIE, ''), salt='pn-session', max_age=SESSION_MINUTES * 60)
        session = AnalyticsSession.objects.filter(pk=uuid.UUID(raw)).first()
        if session and session.last_seen_at >= timezone.now() - timedelta(minutes=SESSION_MINUTES):
            return session
    except (signing.BadSignature, ValueError):
        pass
    return None


def device_category(request):
    agent = request.META.get('HTTP_USER_AGENT', '').lower()[:300]
    if 'tablet' in agent or 'ipad' in agent: return 'tablet'
    if 'mobile' in agent or 'iphone' in agent or 'android' in agent: return 'mobile'
    return 'desktop'


def campaign_value(value):
    value = str(value or '').strip()
    return value if not value or CAMPAIGN_RE.fullmatch(value) else ''


def create_session(request, first):
    campaign = first.get('campaign') or {}
    source = campaign_value(campaign.get('source')) or 'direct / unknown'
    session = AnalyticsSession.objects.create(
        entry_route=first.get('route', 'unknown'), source=source,
        medium=campaign_value(campaign.get('medium')),
        campaign=campaign_value(campaign.get('campaign')),
        device_category=device_category(request),
    )
    return session


def set_session_cookie(response, session):
    response.set_cookie(SESSION_COOKIE, signing.dumps(str(session.id), salt='pn-session'),
                        max_age=SESSION_MINUTES * 60, httponly=True, secure=not settings.DEBUG, samesite='Lax')


def clear_session_cookie(response):
    response.delete_cookie(SESSION_COOKIE, samesite='Lax')
    return response


def record_authoritative(request, kind, order=None):
    """Attach verified server actions only to an already observed consented session."""
    if not tracking_allowed(request): return
    session = session_from_cookie(request)
    if not session: return
    if order and AnalyticsEvent.objects.filter(order=order).exists(): return
    AnalyticsEvent.objects.create(event_id=uuid.uuid4(), session=session, kind=kind,
                                  route='checkout' if order else 'account', order=order)
    session.last_seen_at = timezone.now()
    session.save(update_fields=['last_seen_at'])


def safe_record_authoritative(request, kind, order=None):
    try:
        record_authoritative(request, kind, order)
    except Exception:
        logger.exception('Analytics recording failed after a commerce action')
