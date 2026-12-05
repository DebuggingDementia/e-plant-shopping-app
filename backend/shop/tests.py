import json
import uuid
from decimal import Decimal
from urllib.parse import parse_qs, urlparse
from django.core import mail
from django.test import Client, TestCase
from django.urls import reverse
from .models import Address, Cart, CartItem, Order, Product, User

class StoreApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user_a = User.objects.create_user('a@example.com', 'careful-pass-123')
        cls.user_b = User.objects.create_user('b@example.com', 'careful-pass-123')
        cls.plant = Product.objects.create(id='snake-plant', slug='snake-plant', name='Snake Plant', short_description='Original description', full_description='Original description', price=Decimal('15.00'), stock_quantity=5)
        cls.address_b = Address.objects.create(user=cls.user_b, recipient_name='B Person', line1='2 Test St', city='Test', region='ON', postal_code='A1A 1A1', country='CA')

    def api(self, method, path, data=None, client=None):
        return getattr(client or self.client, method)(path, data=json.dumps(data or {}), content_type='application/json')

    def login_a(self):
        self.client.force_login(self.user_a)

    def add_plant(self, quantity=1):
        self.api('post', '/api/cart/', {'product_id': self.plant.id, 'quantity': quantity})

    def address(self):
        return {'recipient_name': 'A Person', 'line1': '1 Main St', 'city': 'Toronto', 'region': 'ON', 'postal_code': 'M1M 1M1', 'country': 'CA'}

    def test_registration_login_session_logout_and_csrf(self):
        csrf = Client(enforce_csrf_checks=True)
        csrf.get('/api/auth/session/')
        self.assertEqual(self.api('post', '/api/auth/register/', {'email': 'new@example.com', 'password': 'careful-pass-123'}, csrf).status_code, 403)
        token = csrf.cookies['csrftoken'].value
        response = csrf.post('/api/auth/register/', data=json.dumps({'email': 'new@example.com', 'password': 'careful-pass-123'}), content_type='application/json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(csrf.get('/api/auth/session/').json()['user']['email'], 'new@example.com')
        self.assertEqual(self.api('post', '/api/auth/logout/', client=csrf).status_code, 403)
        token = csrf.cookies['csrftoken'].value
        self.assertEqual(csrf.post('/api/auth/logout/', data='{}', content_type='application/json', HTTP_X_CSRFTOKEN=token).status_code, 200)
        self.assertIsNone(csrf.get('/api/auth/session/').json()['user'])
        self.assertEqual(self.api('post', '/api/auth/login/', {'email': 'new@example.com', 'password': 'careful-pass-123'}, csrf).status_code, 403)
        self.assertEqual(csrf.post('/api/auth/login/', data=json.dumps({'email': 'new@example.com', 'password': 'careful-pass-123'}), content_type='application/json', HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_catalog_filters_deduplicated(self):
        from .models import Category
        a = Category.objects.create(name='A', slug='a')
        b = Category.objects.create(name='B', slug='b')
        self.plant.categories.set([a, b])
        result = self.client.get('/api/products/?category=A&category=B&q=snake&min=10&max=20&sort=price-desc').json()
        self.assertEqual(result['count'], 1)
        self.assertEqual(result['results'][0]['price'], '15.00')
        other = Product.objects.create(id='zz-plant', slug='zz-plant', name='ZZ Plant', short_description='Other plant', full_description='Other plant', price=Decimal('25.00'), stock_quantity=2)
        other.categories.add(b)
        sorted_page = self.client.get('/api/products/?category=B&min=10&max=30&sort=price-desc&page_size=1').json()
        self.assertEqual(sorted_page['count'], 2)
        self.assertEqual([p['id'] for p in sorted_page['results']], ['zz-plant'])
        self.assertEqual([p['id'] for p in self.client.get('/api/products/?category=B&min=10&max=30&sort=price-desc&page_size=1&page=2').json()['results']], ['snake-plant'])

    def test_private_cart_address_and_orders(self):
        self.client.force_login(self.user_b)
        self.add_plant()
        order = self.api('post', '/api/checkout/', {'idempotency_key': str(uuid.uuid4()), 'address_id': self.address_b.id}).json()
        self.client.logout(); self.login_a()
        self.assertEqual(self.client.get('/api/cart/').json()['items'], [])
        self.assertEqual(self.api('delete', f'/api/cart/items/{self.plant.id}/').status_code, 404)
        self.assertEqual(self.client.get('/api/addresses/').json(), [])
        self.assertEqual(self.api('patch', f'/api/addresses/{self.address_b.id}/', self.address()).status_code, 404)
        self.assertEqual(self.api('delete', f'/api/addresses/{self.address_b.id}/').status_code, 404)
        self.assertEqual(self.client.get('/api/orders/').json(), [])
        self.assertEqual(self.client.get(f'/api/orders/{order["id"]}/').status_code, 404)
        self.assertEqual(self.api('post', '/api/checkout/', {'idempotency_key': str(uuid.uuid4()), 'address_id': self.address_b.id}).status_code, 400)

    def test_server_prices_snapshots_and_idempotency(self):
        self.login_a(); self.add_plant(2)
        key = str(uuid.uuid4())
        payload = {'idempotency_key': key, 'delivery_address': self.address(), 'subtotal': '0.01', 'items': [{'price': '0.01'}]}
        response = self.api('post', '/api/checkout/', payload)
        self.assertEqual(response.status_code, 201, response.content)
        order = response.json()
        self.assertEqual(order['subtotal'], '30.00')
        self.assertEqual(order['payment_status'], 'unpaid')
        self.assertEqual(self.api('post', '/api/checkout/', payload).json()['id'], order['id'])
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(self.client.get('/api/cart/').json()['items'], [])
        self.plant.name = 'Changed name'; self.plant.price = Decimal('99.00'); self.plant.save()
        detail = self.client.get(f'/api/orders/{order["id"]}/').json()
        self.assertEqual(detail['items'][0]['name'], 'Snake Plant')
        self.assertEqual(detail['items'][0]['unit_price'], '15.00')
        self.assertEqual(detail['delivery_address']['line1'], '1 Main St')

    def test_invalid_quantity_and_insufficient_stock(self):
        self.login_a()
        for quantity in (0, -1, 1.5, '2.5', True):
            self.assertEqual(self.api('post', '/api/cart/', {'product_id': self.plant.id, 'quantity': quantity}).status_code, 400)
        self.assertEqual(self.api('post', '/api/cart/', {'product_id': self.plant.id, 'quantity': 6}).status_code, 409)
        self.add_plant(5)
        self.plant.stock_quantity = 4; self.plant.save()
        response = self.api('post', '/api/checkout/', {'idempotency_key': str(uuid.uuid4()), 'delivery_address': self.address()})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(CartItem.objects.get(cart__user=self.user_a).quantity, 5)

    def test_guest_cart_merge_once_and_stock_limit(self):
        self.login_a(); self.add_plant(2)
        key = str(uuid.uuid4())
        payload = {'import_key': key, 'items': [{'id': self.plant.id, 'quantity': 4}, {'id': 'missing', 'quantity': 1}]}
        first = self.api('post', '/api/cart/merge/', payload)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()['cart']['items'][0]['quantity'], 5)
        self.assertEqual(len(first.json()['merge']['unavailable']), 2)
        repeat = self.api('post', '/api/cart/merge/', payload)
        self.assertEqual(repeat.status_code, 200)
        self.assertEqual(CartItem.objects.get(cart__user=self.user_a).quantity, 5)

    def test_password_reset_generic_response_and_single_use(self):
        self.assertEqual(self.api('post', '/api/auth/password/reset/', {'email': 'missing@example.com'}).json()['message'], 'If an account exists, a reset link has been sent.')
        self.assertEqual(self.api('post', '/api/auth/password/reset/', {'email': self.user_a.email}).status_code, 200)
        from .models import EmailToken
        self.assertEqual(EmailToken.objects.filter(user=self.user_a, purpose='reset').count(), 1)
        token = parse_qs(urlparse(mail.outbox[-1].body.split('Use this link within one hour: ')[1].splitlines()[0]).query)['token'][0]
        payload = {'token': token, 'new_password': 'A-new-careful-pass-123'}
        self.assertEqual(self.api('post', '/api/auth/password/reset/confirm/', payload).status_code, 200)
        self.assertEqual(self.api('post', '/api/auth/password/reset/confirm/', payload).status_code, 400)
        self.user_a.refresh_from_db()
        self.assertTrue(self.user_a.check_password(payload['new_password']))

    def test_auth_attempts_are_throttled(self):
        for _ in range(5):
            self.assertEqual(self.api('post', '/api/auth/login/', {'email': self.user_a.email, 'password': 'wrong'}).status_code, 400)
        self.assertEqual(self.api('post', '/api/auth/login/', {'email': self.user_a.email, 'password': 'wrong'}).status_code, 429)

    def test_saved_address_changes_do_not_rewrite_order(self):
        self.login_a(); self.add_plant()
        address = self.api('post', '/api/addresses/', self.address()).json()
        order = self.api('post', '/api/checkout/', {'idempotency_key': str(uuid.uuid4()), 'address_id': address['id']}).json()
        self.assertEqual(self.api('patch', f'/api/addresses/{address["id"]}/', {**self.address(), 'line1': '9 Changed St'}).status_code, 200)
        detail = self.client.get(f'/api/orders/{order["id"]}/').json()
        self.assertEqual(detail['delivery_address']['line1'], '1 Main St')

    def test_email_verification_and_verified_change(self):
        self.login_a()
        self.assertEqual(self.api('post', '/api/auth/email/verify/resend/').status_code, 200)
        token = parse_qs(urlparse(mail.outbox[-1].body.split('Use this link within one hour: ')[1].splitlines()[0]).query)['token'][0]
        self.assertEqual(self.api('post', '/api/auth/email/verify/confirm/', {'token': token}).status_code, 200)
        self.assertEqual(self.api('post', '/api/auth/email/verify/confirm/', {'token': token}).status_code, 400)
        response = self.api('post', '/api/auth/email/change/', {'email': 'new-a@example.com', 'password': 'careful-pass-123'})
        self.assertEqual(response.status_code, 200)
        self.user_a.refresh_from_db()
        self.assertEqual(self.user_a.email, 'a@example.com')
        token = parse_qs(urlparse(mail.outbox[-1].body.split('Use this link within one hour: ')[1].splitlines()[0]).query)['token'][0]
        self.assertEqual(self.api('post', '/api/auth/email/change/confirm/', {'token': token}).status_code, 200)
        self.user_a.refresh_from_db()
        self.assertEqual(self.user_a.email, 'new-a@example.com')
        self.assertTrue(self.user_a.email_verified)

    def test_order_status_transition_validation(self):
        from .admin import OrderAdminForm
        self.login_a(); self.add_plant()
        result = self.api('post', '/api/checkout/', {'idempotency_key': str(uuid.uuid4()), 'delivery_address': self.address()}).json()
        order = Order.objects.get(pk=result['id'])
        form = OrderAdminForm(data={'status': Order.Status.DELIVERED}, instance=order)
        form.is_valid()
        self.assertIn('status', form.errors)

    def test_staff_admin_pages_load(self):
        staff = User.objects.create_superuser('staff@example.com', 'careful-admin-pass-123')
        self.client.force_login(staff)
        self.assertEqual(self.client.get('/admin/shop/user/add/').status_code, 200)
        self.assertEqual(self.client.get('/admin/shop/product/').status_code, 200)
