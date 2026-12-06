"""Session-authenticated storefront API. All writes use explicit CSRF protection."""
import hashlib
import secrets
import uuid
from functools import wraps
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode
from django.conf import settings
from django.contrib.auth import authenticate, login, logout, password_validation
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404
from django.middleware.csrf import get_token
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .models import Address, AuthThrottle, Cart, CartImport, CartItem, Category, EmailToken, Order, OrderItem, Product, User


def strict_csrf(view):
    # DRF's api_view marks its wrapper csrf_exempt. Remove that marker before
    # applying Django's CSRF middleware so anonymous writes are protected too.
    @wraps(view)
    def nonexempt(request, *args, **kwargs):
        return view(request, *args, **kwargs)
    nonexempt.csrf_exempt = False
    protected = csrf_protect(nonexempt)
    protected.csrf_exempt = False
    return protected


def error(message, status=400, **extra):
    return Response({'error': message, **extra}, status=status)


def user_data(user):
    return {'id': user.id, 'email': user.email, 'email_verified': user.email_verified,
            'pending_email': user.pending_email, 'first_name': user.first_name, 'last_name': user.last_name,
            'is_staff': user.is_staff}


def image_data(image, request):
    if image.image:
        url = request.build_absolute_uri(image.image.url)
    else:
        url = settings.FRONTEND_BASE_PATH + image.static_path.lstrip('/')
    return {'url': url, 'alt': image.alt_text}


def product_data(product, request):
    images = [image_data(image, request) for image in product.images.all()]
    return {'id': product.id, 'slug': product.slug, 'name': product.name,
            'short_description': product.short_description, 'full_description': product.full_description,
            'description': product.short_description, 'price': str(product.price), 'currency': product.currency,
            'stock_quantity': product.stock_quantity, 'available': product.active and product.stock_quantity > 0,
            'active': product.active, 'categories': [c.name for c in product.categories.all()],
            'images': images, 'image': images[0]['url'] if images else '',
            'botanical_name': product.botanical_name, 'light_needs': product.light_needs,
            'watering_guidance': product.watering_guidance, 'size_information': product.size_information,
            'pet_safety': product.pet_safety}


def cart_for(user):
    return Cart.objects.get_or_create(user=user)[0]


def cart_data(cart, request):
    items = []
    subtotal = Decimal('0.00')
    for item in cart.items.select_related('product').prefetch_related('product__images', 'product__categories').order_by('id'):
        product = item.product
        line = product.price * item.quantity
        subtotal += line
        items.append({'product': product_data(product, request), 'quantity': item.quantity, 'line_total': str(line)})
    return {'items': items, 'quantity': sum(i['quantity'] for i in items), 'subtotal': str(subtotal), 'currency': 'USD'}


def address_data(address):
    return {'id': address.id, 'label': address.label, 'recipient_name': address.recipient_name,
            'line1': address.line1, 'line2': address.line2, 'city': address.city,
            'region': address.region, 'postal_code': address.postal_code, 'country': address.country,
            'phone': address.phone, 'is_default': address.is_default}


def order_data(order, detail=False):
    value = {'id': str(order.id), 'status': order.status, 'payment_status': order.payment_status,
             'currency': order.currency, 'subtotal': str(order.subtotal), 'created_at': order.created_at.isoformat()}
    if detail:
        value['delivery_address'] = order.delivery_address
        value['items'] = [{'product_id': i.product_id_snapshot, 'name': i.product_name, 'unit_price': str(i.unit_price),
                           'quantity': i.quantity, 'currency': i.currency, 'line_total': str(i.line_total)}
                          for i in order.items.all()]
    return value


def throttle(request, action, identity, limit=5, minutes=15):
    ip = request.META.get('REMOTE_ADDR', '')
    key = hashlib.sha256(f'{action}|{ip}|{identity.lower()}'.encode()).hexdigest()
    now = timezone.now()
    with transaction.atomic():
        entry, _ = AuthThrottle.objects.select_for_update().get_or_create(key=key, defaults={'window_started': now})
        if entry.locked_until and entry.locked_until > now:
            return False
        if entry.window_started < now - timedelta(minutes=minutes):
            entry.count = 0
            entry.window_started = now
        entry.count += 1
        entry.locked_until = now + timedelta(minutes=minutes) if entry.count > limit else None
        entry.save(update_fields=['count', 'window_started', 'locked_until'])
    return entry.count <= limit


def send_token(user, purpose, target):
    raw = secrets.token_urlsafe(32)
    token = EmailToken.objects.create(user=user, purpose=purpose, target_email=target,
                                     token_hash=hashlib.sha256(raw.encode()).hexdigest(),
                                     expires_at=timezone.now() + timedelta(hours=1))
    query = urlencode({'view': 'account', 'action': purpose, 'token': raw})
    url = f'{settings.FRONTEND_ORIGIN}{settings.FRONTEND_BASE_PATH}?{query}'
    send_mail(f'Paradise Nursery: {purpose.replace("_", " ").title()}',
              f'Use this link within one hour: {url}\nIf you did not request it, you can ignore this email.',
              settings.DEFAULT_FROM_EMAIL, [target])
    return token


def consume_token(raw, purpose):
    digest = hashlib.sha256(str(raw).encode()).hexdigest()
    token = EmailToken.objects.select_for_update().select_related('user').filter(token_hash=digest, purpose=purpose).first()
    if not token or not token.valid:
        return None
    token.used_at = timezone.now()
    token.save(update_fields=['used_at'])
    return token


@ensure_csrf_cookie
@api_view(['GET'])
@permission_classes([AllowAny])
def session_view(request):
    get_token(request)
    return Response({'user': user_data(request.user) if request.user.is_authenticated else None})


@strict_csrf
@api_view(['POST'])
@permission_classes([AllowAny])
def register_view(request):
    email = str(request.data.get('email', '')).strip().lower()
    password = request.data.get('password', '')
    if not throttle(request, 'register', email, 5, 60):
        return error('Too many attempts. Try again later.', 429)
    if not email or not password:
        return error('Email and password are required.')
    if User.objects.filter(email__iexact=email).exists():
        return error('An account with this email already exists.', 409)
    user = User(email=email, first_name=str(request.data.get('first_name', '')).strip(), last_name=str(request.data.get('last_name', '')).strip())
    try:
        user.full_clean(exclude=['password'])
        password_validation.validate_password(password, user)
    except ValidationError as exc:
        return error(exc.messages[0])
    user.set_password(password)
    try:
        user.save()
    except IntegrityError:
        return error('An account with this email already exists.', 409)
    login(request, user)
    send_token(user, EmailToken.Purpose.VERIFY, user.email)
    from .analytics import safe_record_authoritative
    safe_record_authoritative(request, 'registration_created')
    return Response({'user': user_data(user), 'message': 'Account created. Check your email to verify it.'}, status=201)


@strict_csrf
@api_view(['POST'])
@permission_classes([AllowAny])
def login_view(request):
    email = str(request.data.get('email', '')).strip().lower()
    if not throttle(request, 'login', email):
        return error('Too many attempts. Try again later.', 429)
    user = authenticate(request, email=email, password=request.data.get('password', ''))
    if user is None:
        return error('Invalid email or password.', 400)
    switching_accounts = request.user.is_authenticated and request.user.pk != user.pk
    login(request, user)
    response = Response({'user': user_data(user)})
    if switching_accounts:
        from .analytics import clear_session_cookie
        clear_session_cookie(response)
    return response


@strict_csrf
@api_view(['POST'])
def logout_view(request):
    logout(request)
    from .analytics import clear_session_cookie
    return clear_session_cookie(Response({'user': None}))


@strict_csrf
@api_view(['PATCH'])
def profile_view(request):
    user = request.user
    for field in ('first_name', 'last_name'):
        if field in request.data:
            setattr(user, field, str(request.data[field]).strip()[:150])
    user.save(update_fields=['first_name', 'last_name'])
    return Response({'user': user_data(user)})


@strict_csrf
@api_view(['POST'])
def password_change_view(request):
    user = request.user
    if not user.check_password(request.data.get('current_password', '')):
        return error('Current password is incorrect.')
    password = request.data.get('new_password', '')
    try:
        password_validation.validate_password(password, user)
    except ValidationError as exc:
        return error(exc.messages[0])
    user.set_password(password)
    user.save(update_fields=['password'])
    from django.contrib.auth import update_session_auth_hash
    update_session_auth_hash(request, user)
    return Response({'message': 'Password updated.'})


@strict_csrf
@api_view(['POST'])
@permission_classes([AllowAny])
def reset_request_view(request):
    email = str(request.data.get('email', '')).strip().lower()
    if not throttle(request, 'reset', email, 3, 60):
        return error('Too many attempts. Try again later.', 429)
    user = User.objects.filter(email__iexact=email, is_active=True).first()
    if user:
        send_token(user, EmailToken.Purpose.RESET, user.email)
    return Response({'message': 'If an account exists, a reset link has been sent.'})


@strict_csrf
@api_view(['POST'])
@permission_classes([AllowAny])
def reset_confirm_view(request):
    with transaction.atomic():
        token = consume_token(request.data.get('token', ''), EmailToken.Purpose.RESET)
        if not token:
            return error('This link is invalid or expired.')
        password = request.data.get('new_password', '')
        try:
            password_validation.validate_password(password, token.user)
        except ValidationError as exc:
            token.used_at = None
            token.save(update_fields=['used_at'])
            return error(exc.messages[0])
        user = token.user
        user.set_password(password)
        user.save(update_fields=['password'])
        user.email_tokens.filter(purpose=EmailToken.Purpose.RESET, used_at__isnull=True).update(used_at=timezone.now())
    return Response({'message': 'Password updated. Sign in with your new password.'})


@strict_csrf
@api_view(['POST'])
def verification_resend_view(request):
    if request.user.email_verified:
        return Response({'message': 'Email is already verified.'})
    if not throttle(request, 'verify', request.user.email, 3, 60):
        return error('Too many attempts. Try again later.', 429)
    send_token(request.user, EmailToken.Purpose.VERIFY, request.user.email)
    return Response({'message': 'Verification link sent.'})


@strict_csrf
@api_view(['POST'])
@permission_classes([AllowAny])
def verification_confirm_view(request):
    with transaction.atomic():
        token = consume_token(request.data.get('token', ''), EmailToken.Purpose.VERIFY)
        if not token or token.target_email != token.user.email:
            return error('This link is invalid or expired.')
        token.user.email_verified = True
        token.user.save(update_fields=['email_verified'])
    return Response({'message': 'Email verified.'})


@strict_csrf
@api_view(['POST'])
def email_change_view(request):
    email = str(request.data.get('email', '')).strip().lower()
    if not request.user.check_password(request.data.get('password', '')):
        return error('Password is incorrect.')
    if not email or User.objects.filter(email__iexact=email).exists():
        return error('Choose a different email address.')
    if not throttle(request, 'email-change', request.user.email, 3, 60):
        return error('Too many attempts. Try again later.', 429)
    request.user.pending_email = email
    try:
        request.user.full_clean(exclude=['password'])
    except ValidationError as exc:
        return error(exc.messages[0])
    request.user.save(update_fields=['pending_email'])
    send_token(request.user, EmailToken.Purpose.CHANGE, email)
    return Response({'message': 'A confirmation link was sent to the new address.', 'user': user_data(request.user)})


@strict_csrf
@api_view(['POST'])
@permission_classes([AllowAny])
def email_change_confirm_view(request):
    with transaction.atomic():
        token = consume_token(request.data.get('token', ''), EmailToken.Purpose.CHANGE)
        if not token or token.target_email != token.user.pending_email:
            return error('This link is invalid or expired.')
        if User.objects.filter(email__iexact=token.target_email).exclude(pk=token.user_id).exists():
            return error('This email is already in use.')
        user = token.user
        user.email = token.target_email
        user.pending_email = ''
        user.email_verified = True
        user.save(update_fields=['email', 'pending_email', 'email_verified'])
    return Response({'message': 'Email address updated.'})


@api_view(['GET'])
@permission_classes([AllowAny])
def categories_view(request):
    return Response([{'name': c.name, 'slug': c.slug} for c in Category.objects.all()])


@api_view(['GET'])
@permission_classes([AllowAny])
def products_view(request):
    queryset = Product.objects.filter(active=True).prefetch_related('categories', 'images')
    q = request.query_params.get('q', '').strip()
    if q:
        queryset = queryset.filter(Q(name__icontains=q) | Q(short_description__icontains=q) | Q(full_description__icontains=q))
    categories = request.query_params.getlist('category')
    if categories:
        queryset = queryset.filter(categories__name__in=categories).distinct()
    try:
        if request.query_params.get('min'):
            queryset = queryset.filter(price__gte=Decimal(request.query_params['min']))
        if request.query_params.get('max'):
            queryset = queryset.filter(price__lte=Decimal(request.query_params['max']))
    except InvalidOperation:
        return error('Invalid price filter.')
    ordering = {'name': ('name', 'id'), 'price-asc': ('price', 'name'), 'price-desc': ('-price', 'name')}.get(request.query_params.get('sort'))
    queryset = queryset.order_by(*(ordering or ('sort_order', 'name')))
    try:
        page = max(1, int(request.query_params.get('page', 1)))
        page_size = min(48, max(1, int(request.query_params.get('page_size', 12))))
    except ValueError:
        return error('Invalid page.')
    count = queryset.count()
    return Response({'count': count, 'page': page, 'page_size': page_size,
                     'results': [product_data(p, request) for p in queryset[(page-1)*page_size:page*page_size]]})


@api_view(['GET'])
@permission_classes([AllowAny])
def product_view(request, slug):
    product = Product.objects.filter(Q(slug=slug) | Q(id=slug), active=True).prefetch_related('categories', 'images').first()
    if not product:
        raise Http404
    return Response(product_data(product, request))


def valid_quantity(value):
    if isinstance(value, bool):
        return None
    try:
        quantity = int(value)
        return quantity if str(value) == str(quantity) and quantity > 0 else None
    except (TypeError, ValueError):
        return None


@strict_csrf
@api_view(['GET', 'POST'])
def cart_view(request):
    cart = cart_for(request.user)
    if request.method == 'GET':
        return Response(cart_data(cart, request))
    quantity = valid_quantity(request.data.get('quantity', 1))
    if quantity is None:
        return error('Quantity must be a positive whole number.')
    with transaction.atomic():
        product = Product.objects.select_for_update().filter(pk=request.data.get('product_id'), active=True).first()
        if not product:
            return error('Product is unavailable.', 404)
        item = CartItem.objects.select_for_update().filter(cart=cart, product=product).first()
        desired = quantity + (item.quantity if item else 0)
        if desired > product.stock_quantity:
            return error('Requested quantity exceeds available stock.', 409)
        if item:
            item.quantity = desired
            item.save(update_fields=['quantity'])
        else:
            CartItem.objects.create(cart=cart, product=product, quantity=desired)
    return Response(cart_data(cart, request))


@strict_csrf
@api_view(['PATCH', 'DELETE'])
def cart_item_view(request, product_id):
    cart = cart_for(request.user)
    with transaction.atomic():
        item = CartItem.objects.select_for_update().filter(cart=cart, product_id=product_id).first()
        if not item:
            return error('Item not in cart.', 404)
        if request.method == 'DELETE':
            item.delete()
        else:
            quantity = valid_quantity(request.data.get('quantity'))
            if quantity is None:
                return error('Quantity must be a positive whole number.')
            product = Product.objects.select_for_update().get(pk=product_id)
            if not product.active or quantity > product.stock_quantity:
                return error('Requested quantity exceeds available stock.', 409)
            item.quantity = quantity
            item.save(update_fields=['quantity'])
    return Response(cart_data(cart, request))


@strict_csrf
@api_view(['POST'])
def cart_merge_view(request):
    try:
        import_key = uuid.UUID(str(request.data.get('import_key', '')))
    except ValueError:
        return error('A valid import key is required.')
    incoming = request.data.get('items', [])
    if not isinstance(incoming, list):
        return error('Items must be a list.')
    with transaction.atomic():
        cart = Cart.objects.select_for_update().get_or_create(user=request.user)[0]
        previous = CartImport.objects.filter(user=request.user, import_key=import_key).first()
        if previous:
            return Response({'cart': cart_data(cart, request), 'merge': previous.result})
        unavailable = []
        for entry in incoming:
            if not isinstance(entry, dict):
                return error('Invalid cart item.')
            quantity = valid_quantity(entry.get('quantity'))
            if quantity is None:
                return error('Quantity must be a positive whole number.')
            product = Product.objects.select_for_update().filter(pk=entry.get('id'), active=True).first()
            if not product or product.stock_quantity == 0:
                unavailable.append({'id': entry.get('id'), 'reason': 'unavailable'})
                continue
            item = CartItem.objects.select_for_update().filter(cart=cart, product=product).first()
            existing = item.quantity if item else 0
            imported = min(quantity, max(0, product.stock_quantity - existing))
            if imported < quantity:
                unavailable.append({'id': product.id, 'reason': 'inventory limit', 'requested': quantity, 'imported': imported})
            if imported:
                if item:
                    item.quantity += imported
                    item.save(update_fields=['quantity'])
                else:
                    CartItem.objects.create(cart=cart, product=product, quantity=imported)
        result = {'unavailable': unavailable}
        CartImport.objects.create(user=request.user, import_key=import_key, result=result)
    return Response({'cart': cart_data(cart, request), 'merge': result})


ADDRESS_FIELDS = ('recipient_name', 'line1', 'line2', 'city', 'region', 'postal_code', 'country', 'phone', 'label')

def validate_address(data):
    values = {field: str(data.get(field, '')).strip() for field in ADDRESS_FIELDS}
    limits = {'recipient_name': 160, 'line1': 200, 'line2': 200, 'city': 100,
              'region': 100, 'postal_code': 30, 'country': 2, 'phone': 40, 'label': 60}
    for field, maximum in limits.items():
        if len(values[field]) > maximum:
            raise ValueError(f'{field.replace("_", " ").title()} is too long.')
    for field in ('recipient_name', 'line1', 'city', 'region', 'postal_code', 'country'):
        if not values[field]:
            raise ValueError(f'{field.replace("_", " ").title()} is required.')
    if len(values['country']) != 2:
        raise ValueError('Country must be a two-letter code.')
    values['country'] = values['country'].upper()
    return values


@strict_csrf
@api_view(['GET', 'POST'])
def addresses_view(request):
    if request.method == 'GET':
        return Response([address_data(a) for a in request.user.addresses.all()])
    try:
        values = validate_address(request.data)
    except ValueError as exc:
        return error(str(exc))
    with transaction.atomic():
        is_default = bool(request.data.get('is_default')) or not request.user.addresses.exists()
        if is_default:
            request.user.addresses.update(is_default=False)
        address = Address.objects.create(user=request.user, is_default=is_default, **values)
    return Response(address_data(address), status=201)


@strict_csrf
@api_view(['PATCH', 'DELETE'])
def address_view(request, address_id):
    address = request.user.addresses.filter(pk=address_id).first()
    if not address:
        return error('Address not found.', 404)
    if request.method == 'DELETE':
        address.delete()
        return Response(status=204)
    data = {field: request.data.get(field, getattr(address, field)) for field in ADDRESS_FIELDS}
    try:
        values = validate_address(data)
    except ValueError as exc:
        return error(str(exc))
    with transaction.atomic():
        if request.data.get('is_default'):
            request.user.addresses.update(is_default=False)
            address.is_default = True
        for field, value in values.items():
            setattr(address, field, value)
        address.save()
    return Response(address_data(address))


def selected_address(request):
    address_id = request.data.get('address_id')
    if address_id:
        address = request.user.addresses.filter(pk=address_id).first()
        if not address:
            raise ValueError('Address not found.')
        return address.snapshot()
    data = request.data.get('delivery_address')
    if not isinstance(data, dict):
        raise ValueError('Choose an address or enter delivery information.')
    return {key: value for key, value in validate_address(data).items() if key != 'label'}


@api_view(['GET'])
def checkout_quote_view(request):
    cart = cart_for(request.user)
    info = cart_data(cart, request)
    invalid = [{'id': item['product']['id'], 'reason': 'unavailable, insufficient stock, or unsupported currency'} for item in info['items']
               if not item['product']['available'] or item['quantity'] > item['product']['stock_quantity']
               or item['product']['currency'] != 'USD']
    return Response({**info, 'issues': invalid, 'payment_status': 'unpaid', 'message': 'Demo order. No payment will be taken.'})


@strict_csrf
@api_view(['POST'])
def checkout_view(request):
    try:
        key = uuid.UUID(str(request.data.get('idempotency_key', '')))
    except (ValueError, TypeError) as exc:
        return error(str(exc) if str(exc) else 'A valid idempotency key is required.')
    with transaction.atomic():
        # Serialize a customer's submissions before the idempotency lookup.
        # A second simultaneous request then observes the committed order.
        User.objects.select_for_update().get(pk=request.user.pk)
        previous = Order.objects.filter(user=request.user, idempotency_key=key).first()
        if previous:
            return Response(order_data(previous, True))
        try:
            delivery = selected_address(request)
        except (ValueError, TypeError) as exc:
            return error(str(exc))
        cart = Cart.objects.select_for_update().get_or_create(user=request.user)[0]
        lines = list(CartItem.objects.filter(cart=cart).select_related('product').order_by('product_id'))
        if not lines:
            return error('Your cart is empty.')
        products = {p.id: p for p in Product.objects.select_for_update().filter(pk__in=[i.product_id for i in lines]).order_by('id')}
        issues = []
        for line in lines:
            product = products.get(line.product_id)
            if not product or not product.active or product.currency != 'USD' or line.quantity < 1 or line.quantity > product.stock_quantity:
                issues.append({'id': line.product_id, 'reason': 'unavailable or insufficient stock'})
        if issues:
            return error('Cart items need attention.', 409, issues=issues)
        subtotal = sum((products[i.product_id].price * i.quantity for i in lines), Decimal('0.00'))
        order = Order.objects.create(user=request.user, idempotency_key=key, subtotal=subtotal, delivery_address=delivery)
        for line in lines:
            product = products[line.product_id]
            OrderItem.objects.create(order=order, product=product, product_id_snapshot=product.id,
                                     product_name=product.name, unit_price=product.price, quantity=line.quantity,
                                     currency=product.currency, line_total=product.price * line.quantity)
            product.stock_quantity -= line.quantity
            product.save(update_fields=['stock_quantity'])
        CartItem.objects.filter(cart=cart).delete()
    from .analytics import safe_record_authoritative
    safe_record_authoritative(request, 'order_created', order=order)
    return Response(order_data(order, True), status=201)


@api_view(['GET'])
def orders_view(request):
    return Response([order_data(o) for o in request.user.orders.all()])


@api_view(['GET'])
def order_view(request, order_id):
    order = request.user.orders.prefetch_related('items').filter(pk=order_id).first()
    if not order:
        return error('Order not found.', 404)
    return Response(order_data(order, True))
