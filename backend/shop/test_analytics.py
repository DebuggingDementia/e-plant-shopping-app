import json
import uuid
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import Client, TestCase
from django.utils import timezone
from .analytics_views import funnel_data, summary_data
from .models import AnalyticsEvent, AnalyticsSession, Order, Product, User

class AnalyticsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('setup_staff_roles', verbosity=0)
        cls.shopper = User.objects.create_user('shopper@example.com', 'careful-pass-123')
        cls.analyst = User.objects.create_user('analyst@example.com', 'careful-pass-123', is_staff=True)
        cls.analyst.groups.add(Group.objects.get(name='Analyst'))
        cls.plant = Product.objects.create(id='test-plant', slug='test-plant', name='Test Plant', short_description='A plant', full_description='A plant.', price=Decimal('12.00'), stock_quantity=2)

    def post(self, client, path, payload, **headers):
        return client.post(path, data=json.dumps(payload), content_type='application/json', **headers)

    def event(self, kind, **extra):
        return {'event_id': str(uuid.uuid4()), 'kind': kind, 'route': 'catalog', **extra}

    def test_consent_validation_deduplication_and_privacy(self):
        browser = Client()
        payload = {'events': [self.event('product_view', product_id=self.plant.id)]}
        self.assertEqual(self.post(browser, '/api/analytics/events/', payload).status_code, 403)
        self.assertEqual(self.post(browser, '/api/analytics/consent/', {'consent': True}, HTTP_DNT='1').status_code, 409)
        self.assertEqual(self.post(browser, '/api/analytics/consent/', {'consent': True}).status_code, 200)
        self.assertEqual(self.post(browser, '/api/analytics/events/', {'events': [{**payload['events'][0], 'email': 'private@example.com'}]}).status_code, 400)
        self.assertEqual(self.post(browser, '/api/analytics/events/', {'events': [self.event('order_created')]}).status_code, 400)
        self.assertEqual(self.post(browser, '/api/analytics/events/', payload).json()['accepted'], 1)
        self.assertEqual(self.post(browser, '/api/analytics/events/', payload).json()['duplicates'], 1)
        session_cookie = browser.cookies.pop('pn_analytics')
        self.assertEqual(self.post(browser, '/api/analytics/events/', payload).json()['duplicates'], 1)
        self.assertEqual(AnalyticsEvent.objects.count(), 1)
        self.assertEqual(AnalyticsSession.objects.count(), 1)
        browser.cookies['pn_analytics'] = session_cookie.value
        report = Client(); report.force_login(self.analyst)
        self.assertEqual(report.get('/api/dashboard/analytics/').json()['product_views'], 1)
        self.assertEqual(self.post(browser, '/api/analytics/delete/', {}).json()['deleted'], True)
        self.assertEqual(AnalyticsEvent.objects.count(), 0)
        self.assertEqual(AnalyticsSession.objects.count(), 0)

    def test_failed_cart_action_has_no_authoritative_add_event(self):
        browser = Client(); self.post(browser, '/api/analytics/consent/', {'consent': True})
        self.post(browser, '/api/analytics/events/', {'events': [self.event('page_view')]})
        browser.force_login(self.shopper)
        self.assertEqual(self.post(browser, '/api/cart/', {'product_id': self.plant.id, 'quantity': 99}).status_code, 409)
        self.assertEqual(AnalyticsEvent.objects.filter(kind='add_to_cart').count(), 0)

    def test_order_event_is_server_authored_and_demo_value_not_revenue(self):
        browser = Client(); self.post(browser, '/api/analytics/consent/', {'consent': True})
        self.post(browser, '/api/analytics/events/', {'events': [self.event('product_view', product_id=self.plant.id)]})
        browser.force_login(self.shopper)
        self.post(browser, '/api/cart/', {'product_id': self.plant.id, 'quantity': 1})
        result = self.post(browser, '/api/checkout/', {'idempotency_key': str(uuid.uuid4()), 'delivery_address': {'recipient_name': 'Customer', 'line1': '1 Street', 'city': 'City', 'region': 'ON', 'postal_code': 'M1M 1M1', 'country': 'CA'}})
        self.assertEqual(result.status_code, 201, result.content)
        self.assertEqual(AnalyticsEvent.objects.filter(kind='order_created', order_id=result.json()['id']).count(), 1)
        self.post(browser, '/api/checkout/', {'idempotency_key': result.json()['id'], 'delivery_address': {}})
        analyst_request = Client(); analyst_request.force_login(self.analyst)
        data = analyst_request.get('/api/dashboard/analytics/').json()
        self.assertEqual(data['created_orders'], 1)
        self.assertEqual(data['unpaid_demo_order_value'], '12.00')
        self.assertEqual(data['paid_revenue'], '0.00')
        self.assertEqual(data['observed_order_sessions'], 1)

    def test_funnel_respects_session_and_event_order(self):
        now = timezone.now()
        first = AnalyticsSession.objects.create(entry_route='catalog', started_at=now)
        second = AnalyticsSession.objects.create(entry_route='home', started_at=now)
        def insert(session, kind, offset):
            AnalyticsEvent.objects.create(event_id=uuid.uuid4(), session=session, kind=kind, route='catalog', occurred_at=now + timedelta(seconds=offset))
        for i, kind in enumerate(('product_view', 'add_to_cart', 'checkout_started', 'order_created')): insert(first, kind, i)
        for i, kind in enumerate(('add_to_cart', 'product_view', 'checkout_started', 'order_created')): insert(second, kind, i)
        request = self.client.get('/api/auth/session/').wsgi_request
        request.query_params = {}
        funnel = funnel_data(request)
        self.assertEqual([step['sessions'] for step in funnel['steps']], [2, 1, 1, 1])
        self.assertEqual(funnel['steps'][1]['drop_off'], 50.0)

    def test_staff_exclusion_and_retention(self):
        browser = Client(); browser.force_login(self.analyst)
        self.post(browser, '/api/analytics/consent/', {'consent': True})
        self.assertEqual(self.post(browser, '/api/analytics/events/', {'events': [self.event('page_view')]}).status_code, 403)
        old = AnalyticsSession.objects.create(started_at=timezone.now()-timedelta(days=100))
        AnalyticsEvent.objects.create(event_id=uuid.uuid4(), session=old, kind='page_view', route='home')
        call_command('purge_analytics', verbosity=0)
        self.assertFalse(AnalyticsSession.objects.filter(pk=old.pk).exists())

    def test_logout_starts_a_new_analytics_identity(self):
        browser = Client()
        self.post(browser, '/api/analytics/consent/', {'consent': True})
        self.post(browser, '/api/analytics/events/', {'events': [self.event('page_view')]})
        first = AnalyticsSession.objects.first().id
        browser.force_login(self.shopper)
        self.assertEqual(self.post(browser, '/api/auth/logout/', {}).status_code, 200)
        self.post(browser, '/api/analytics/events/', {'events': [self.event('page_view')]})
        self.assertEqual(AnalyticsSession.objects.count(), 2)
        self.assertNotEqual(AnalyticsSession.objects.latest('started_at').id, first)

    def test_session_timeline_paginates_with_previous_event_gap(self):
        session = AnalyticsSession.objects.create(entry_route='catalog')
        for offset in (0, 4, 12):
            AnalyticsEvent.objects.create(event_id=uuid.uuid4(), session=session, kind='page_view',
                                          route='catalog', occurred_at=session.started_at + timedelta(seconds=offset))
        report = Client(); report.force_login(self.analyst)
        result = report.get(f'/api/dashboard/journeys/sessions/{session.id}/?page=2&page_size=2').json()
        self.assertEqual(result['event_count'], 3)
        self.assertEqual(len(result['events']), 1)
        self.assertEqual(result['events'][0]['seconds_since_previous'], 8)

    def test_analytics_failure_does_not_block_checkout(self):
        browser = Client(); browser.force_login(self.shopper)
        self.post(browser, '/api/cart/', {'product_id': self.plant.id, 'quantity': 1})
        with patch('shop.analytics.record_authoritative', side_effect=RuntimeError('analytics offline')):
            result = self.post(browser, '/api/checkout/', {'idempotency_key': str(uuid.uuid4()),
                'delivery_address': {'recipient_name': 'Customer', 'line1': '1 Street', 'city': 'City',
                                     'region': 'ON', 'postal_code': 'M1M 1M1', 'country': 'CA'}})
        self.assertEqual(result.status_code, 201, result.content)
        self.assertEqual(Order.objects.count(), 1)
