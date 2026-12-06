import json
import uuid
from io import BytesIO
from tempfile import TemporaryDirectory
from decimal import Decimal
from PIL import Image
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.test import Client, override_settings
from .models import AuditLog, Category, Order, Product, User

class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('setup_staff_roles', verbosity=0)
        cls.customer = User.objects.create_user('customer@example.com', 'careful-pass-123')
        cls.plant = Product.objects.create(id='test-plant', slug='test-plant', name='Test Plant', short_description='A plant', full_description='A plant.', price=Decimal('12.00'), stock_quantity=4)
        cls.category = Category.objects.create(name='Desk', slug='desk')
        cls.plant.categories.add(cls.category)
        cls.staff = {}
        for role in ('Administrator', 'Catalog manager', 'Order manager', 'Analyst'):
            user = User.objects.create_user(role.lower().replace(' ', '-') + '@example.com', 'careful-pass-123', is_staff=True)
            user.groups.add(Group.objects.get(name=role))
            cls.staff[role] = user

    def request(self, method, path, body=None, user=None):
        if user: self.client.force_login(user)
        else: self.client.logout()
        if method == 'get':
            return self.client.get(path)
        return getattr(self.client, method)(path, data=json.dumps(body or {}), content_type='application/json')

    def test_customer_and_anonymous_cannot_use_dashboard(self):
        self.assertEqual(self.client.get('/api/dashboard/me/').status_code, 403)
        self.assertEqual(self.request('get', '/api/dashboard/products/', user=self.customer).status_code, 403)
        self.assertEqual(self.request('post', '/api/dashboard/products/', {'name': 'Unauthorized'}, self.customer).status_code, 403)

    def test_staff_roles_are_limited(self):
        catalog = self.staff['Catalog manager']; orders = self.staff['Order manager']; analyst = self.staff['Analyst']
        self.assertEqual(self.request('get', '/api/dashboard/products/', user=catalog).status_code, 200)
        self.assertEqual(self.request('get', '/api/dashboard/orders/', user=catalog).status_code, 403)
        self.assertEqual(self.request('get', '/api/dashboard/analytics/', user=catalog).status_code, 403)
        self.assertEqual(self.request('get', '/api/dashboard/orders/', user=orders).status_code, 200)
        self.assertEqual(self.request('get', '/api/dashboard/products/', user=orders).status_code, 403)
        self.assertEqual(self.request('get', '/api/dashboard/customers/', user=analyst).status_code, 403)
        self.assertEqual(self.request('get', '/api/dashboard/activity/', user=analyst).status_code, 403)
        self.client.force_login(orders)
        self.assertNotEqual(self.client.get('/admin/shop/user/').status_code, 200)

    def test_catalog_edits_reach_storefront_and_archive_keeps_order(self):
        staff = self.staff['Catalog manager']
        payload = {'name': 'New Plant', 'slug': 'new-plant', 'short_description': 'Small plant', 'full_description': 'A small plant.', 'price': '19.50', 'currency': 'USD', 'stock_quantity': 3, 'publication_status': 'published', 'category_ids': [self.category.id]}
        created = self.request('post', '/api/dashboard/products/', payload, staff)
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(self.client.get('/api/products/new-plant/').status_code, 200)
        changed = self.request('patch', '/api/dashboard/products/new-plant/', {'price': '21.00', 'stock_quantity': 2}, staff)
        self.assertEqual(changed.status_code, 200, changed.content)
        self.assertEqual(self.client.get('/api/products/new-plant/').json()['price'], '21.00')
        self.assertEqual(self.request('post', '/api/dashboard/products/bulk/', {'ids': ['new-plant'], 'publication_status': 'archived'}, staff).status_code, 200)
        self.assertEqual(self.client.get('/api/products/new-plant/').status_code, 404)
        self.assertEqual(Product.objects.get(pk='new-plant').active, False)
        self.assertTrue(AuditLog.objects.filter(target_id='new-plant').exists())

    def test_invalid_price_and_upload_rejected(self):
        staff = self.staff['Catalog manager']
        self.assertEqual(self.request('patch', '/api/dashboard/products/test-plant/', {'price': '-1.00'}, staff).status_code, 400)
        self.assertEqual(self.request('patch', '/api/dashboard/products/test-plant/', {'price': '12.345'}, staff).status_code, 400)
        self.client.force_login(staff)
        invalid = SimpleUploadedFile('plant.jpg', b'not-an-image', content_type='image/jpeg')
        response = self.client.post('/api/dashboard/products/test-plant/images/', {'image': invalid, 'alt_text': 'Plant photo'})
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(Product.objects.get(pk='test-plant').price, Decimal('12.00'))

    def test_image_upload_order_and_removal(self):
        staff = self.staff['Catalog manager']
        self.client.force_login(staff)
        with TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            ids = []
            for index in range(2):
                buffer = BytesIO()
                Image.new('RGB', (120, 140), (20 + index, 70, 45)).save(buffer, format='PNG')
                upload = SimpleUploadedFile(f'photo-{index}.png', buffer.getvalue(), content_type='image/png')
                response = self.client.post('/api/dashboard/products/test-plant/images/', {'image': upload, 'alt_text': f'Test plant view {index + 1}'})
                self.assertEqual(response.status_code, 201, response.content)
                ids.append(response.json()['id'])
            reorder = self.request('post', '/api/dashboard/products/test-plant/images/reorder/', {'image_ids': ids[::-1]}, staff)
            self.assertEqual(reorder.status_code, 200)
            self.assertEqual(self.client.get('/api/products/test-plant/').json()['images'][0]['alt'], 'Test plant view 2')
            self.assertEqual(self.request('delete', f'/api/dashboard/products/test-plant/images/{ids[0]}/', user=staff).status_code, 204)
            self.assertEqual(len(self.client.get('/api/products/test-plant/').json()['images']), 1)

    def test_dashboard_writes_require_csrf(self):
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.staff['Catalog manager'])
        csrf.get('/api/auth/session/')
        response = csrf.post('/api/dashboard/products/bulk/', data=json.dumps({'ids': [self.plant.id], 'publication_status': 'archived'}), content_type='application/json')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Product.objects.get(pk=self.plant.id).publication_status, 'published')

    def test_order_transition_restock_and_history(self):
        from .models import CartItem, Cart
        cart = Cart.objects.create(user=self.customer)
        CartItem.objects.create(cart=cart, product=self.plant, quantity=2)
        self.client.force_login(self.customer)
        order_data = self.request('post', '/api/checkout/', {'idempotency_key': str(uuid.uuid4()), 'delivery_address': {'recipient_name': 'Customer', 'line1': '1 Street', 'city': 'City', 'region': 'ON', 'postal_code': 'M1M 1M1', 'country': 'CA'}}, self.customer).json()
        order_id = order_data['id']
        self.assertEqual(Product.objects.get(pk='test-plant').stock_quantity, 2)
        manager = self.staff['Order manager']
        self.assertEqual(self.request('post', f'/api/dashboard/orders/{order_id}/status/', {'status': 'shipped'}, manager).status_code, 409)
        self.assertEqual(self.request('post', f'/api/dashboard/orders/{order_id}/status/', {'status': 'cancelled'}, manager).status_code, 200)
        self.assertEqual(Product.objects.get(pk='test-plant').stock_quantity, 4)
        self.assertEqual(self.request('post', f'/api/dashboard/orders/{order_id}/status/', {'status': 'cancelled'}, manager).status_code, 409)
        self.assertEqual(Product.objects.get(pk='test-plant').stock_quantity, 4)
        self.assertEqual(Order.objects.get(pk=order_id).items.first().product_name, 'Test Plant')
        catalog = self.staff['Catalog manager']
        self.assertEqual(self.request('post', '/api/dashboard/products/bulk/', {'ids': [self.plant.id], 'publication_status': 'archived'}, catalog).status_code, 200)
        self.assertEqual(self.client.get('/api/products/test-plant/').status_code, 404)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(f'/api/orders/{order_id}/').json()['items'][0]['name'], 'Test Plant')
        self.assertEqual(self.request('get', '/api/dashboard/customers/', user=manager).status_code, 200)
        self.assertEqual(self.request('get', '/api/dashboard/activity/', user=manager).status_code, 403)
