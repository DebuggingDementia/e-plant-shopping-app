"""Permission-scoped staff workspace endpoints."""
import uuid
from decimal import Decimal, InvalidOperation
from io import BytesIO
from PIL import Image, UnidentifiedImageError
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404
from django.utils.text import slugify
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Address, AuditLog, Category, Order, OrderItem, Product, ProductImage, User
from .views import error, image_data, order_data, product_data, strict_csrf
from .services import InvalidTransition, transition_order


def allowed(request, permission):
    return request.user.is_authenticated and request.user.is_active and request.user.is_staff and request.user.has_perm(f'shop.{permission}')


def guard(request, permission):
    return None if allowed(request, permission) else error('Dashboard access denied.', 403)


def audit(request, action, target_type, target_id, summary):
    AuditLog.objects.create(actor=request.user, action=action, target_type=target_type,
                            target_id=str(target_id), summary=summary[:240])


def page_args(request):
    try:
        page = max(1, int(request.query_params.get('page', 1)))
        size = min(50, max(1, int(request.query_params.get('page_size', 20))))
    except ValueError:
        raise ValueError('Invalid pagination values.')
    return page, size


def paginated(queryset, request, serialize):
    try:
        page, size = page_args(request)
    except ValueError as exc:
        return error(str(exc))
    count = queryset.count()
    return Response({'count': count, 'page': page, 'page_size': size,
                     'results': [serialize(value) for value in queryset[(page-1)*size:page*size]]})


def staff_product_data(product, request):
    data = product_data(product, request)
    data.update({'publication_status': product.publication_status,
                 'updated_at': product.updated_at.isoformat(),
                 'images': [{'id': image.id, 'url': image_data(image, request)['url'],
                             'alt': image.alt_text, 'position': image.position}
                            for image in product.images.all()]})
    return data


def product_form(data, existing=None):
    fields = ('name', 'slug', 'short_description', 'full_description', 'price', 'currency',
              'stock_quantity', 'publication_status', 'botanical_name', 'light_needs',
              'watering_guidance', 'size_information', 'pet_safety')
    product = existing or Product()
    for field in fields:
        if field not in data:
            continue
        value = data[field]
        if field == 'price':
            try:
                value = Decimal(str(value))
                if not value.is_finite() or value.as_tuple().exponent < -2:
                    return None, None, 'Price must be a nonnegative amount with at most two decimal places.'
            except (InvalidOperation, TypeError):
                return None, None, 'Invalid price.'
        elif field == 'stock_quantity':
            if isinstance(value, bool) or not str(value).isdigit():
                return None, None, 'Stock must be a nonnegative whole number.'
            value = int(value)
        elif field == 'publication_status':
            if value not in Product.PublicationStatus.values:
                return None, None, 'Invalid publication status.'
        elif field == 'currency':
            if value != 'USD':
                return None, None, 'This store currently supports USD products only.'
        elif not isinstance(value, str):
            return None, None, f'Invalid {field.replace("_", " ")}.'
        setattr(product, field, value)
    if existing is None:
        if not data.get('slug'):
            product.slug = slugify(product.name)
        product.id = product.slug
    if not product.slug or not product.name or not product.short_description or not product.full_description:
        return None, None, 'Name, slug, short description, and full description are required.'
    categories = data.get('category_ids', None)
    if categories is not None:
        if not isinstance(categories, list) or len(categories) > 30 or any(isinstance(c, bool) or not str(c).isdigit() for c in categories):
            return None, None, 'Invalid categories.'
        found = list(Category.objects.filter(pk__in=categories))
        if len(found) != len(set(map(int, categories))):
            return None, None, 'A selected category does not exist.'
    else:
        found = None
    try:
        product.full_clean()
    except ValidationError as exc:
        return None, None, '; '.join(exc.messages)
    return product, found, None


@api_view(['GET'])
def dashboard_me(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return error('Dashboard access denied.', 403)
    names = {'overview': 'view_analyticssession', 'catalog': 'view_product',
             'categories': 'view_category', 'orders': 'view_order',
             'customers': 'view_user', 'analytics': 'view_analyticssession',
             'journeys': 'view_analyticssession', 'activity': 'view_auditlog'}
    sections = [section for section, perm in names.items() if allowed(request, perm)]
    return Response({'email': request.user.email, 'sections': sections,
                     'can_edit_catalog': allowed(request, 'change_product'),
                     'can_add_catalog': allowed(request, 'add_product'),
                     'can_manage_orders': allowed(request, 'change_order')})


@strict_csrf
@api_view(['GET', 'POST'])
def staff_products(request):
    denied = guard(request, 'view_product' if request.method == 'GET' else 'add_product')
    if denied: return denied
    if request.method == 'GET':
        qs = Product.objects.all().prefetch_related('categories', 'images')
        q = request.query_params.get('q', '').strip()
        if q: qs = qs.filter(Q(name__icontains=q) | Q(id__icontains=q) | Q(slug__icontains=q))
        status = request.query_params.get('status', '')
        if status in Product.PublicationStatus.values: qs = qs.filter(publication_status=status)
        category = request.query_params.get('category', '')
        if category: qs = qs.filter(categories__slug=category)
        return paginated(qs.order_by('sort_order', 'name'), request, lambda p: staff_product_data(p, request))
    product, categories, problem = product_form(request.data)
    if problem: return error(problem)
    with transaction.atomic():
        product.save()
        if categories is not None: product.categories.set(categories)
        audit(request, 'product_created', 'product', product.id, f'Created {product.name} as {product.publication_status}.')
    return Response(staff_product_data(Product.objects.prefetch_related('categories', 'images').get(pk=product.pk), request), status=201)


@strict_csrf
@api_view(['GET', 'PATCH'])
def staff_product(request, product_id):
    denied = guard(request, 'view_product' if request.method == 'GET' else 'change_product')
    if denied: return denied
    product = Product.objects.filter(pk=product_id).prefetch_related('categories', 'images').first()
    if not product: return error('Product not found.', 404)
    if request.method == 'GET': return Response(staff_product_data(product, request))
    with transaction.atomic():
        product = Product.objects.select_for_update().get(pk=product_id)
        product, categories, problem = product_form(request.data, product)
        if problem: return error(problem)
        product.save()
        if categories is not None: product.categories.set(categories)
        audit(request, 'product_updated', 'product', product.id, f'Updated {product.name}; status {product.publication_status}, stock {product.stock_quantity}.')
    return Response(staff_product_data(Product.objects.prefetch_related('categories', 'images').get(pk=product_id), request))


@strict_csrf
@api_view(['POST'])
def staff_product_bulk(request):
    denied = guard(request, 'change_product')
    if denied: return denied
    ids = request.data.get('ids', [])
    status = request.data.get('publication_status')
    if not isinstance(ids, list) or not ids or len(ids) > 100 or any(not isinstance(i, str) for i in ids):
        return error('Select 1 to 100 products.')
    if status not in Product.PublicationStatus.values:
        return error('Invalid publication status.')
    with transaction.atomic():
        products = list(Product.objects.select_for_update().filter(pk__in=ids).order_by('id'))
        if len(products) != len(set(ids)):
            return error('Some products no longer exist.')
        for product in products:
            product.publication_status = status
            product.save(update_fields=['publication_status'])
            audit(request, 'product_bulk_status', 'product', product.id, f'Set {product.name} to {status}.')
    return Response({'updated': len(products), 'publication_status': status})


@strict_csrf
@api_view(['GET', 'POST'])
def staff_categories(request):
    denied = guard(request, 'view_category' if request.method == 'GET' else 'add_category')
    if denied: return denied
    if request.method == 'GET':
        return Response([{'id': c.id, 'name': c.name, 'slug': c.slug, 'product_count': c.products.count()}
                         for c in Category.objects.all()])
    name = str(request.data.get('name', '')).strip()
    slug = str(request.data.get('slug', '')).strip() or slugify(name)
    category = Category(name=name, slug=slug)
    try: category.full_clean()
    except ValidationError as exc: return error('; '.join(exc.messages))
    category.save()
    audit(request, 'category_created', 'category', category.id, f'Created category {category.name}.')
    return Response({'id': category.id, 'name': category.name, 'slug': category.slug, 'product_count': 0}, status=201)


@strict_csrf
@api_view(['PATCH', 'DELETE'])
def staff_category(request, category_id):
    denied = guard(request, 'change_category' if request.method == 'PATCH' else 'delete_category')
    if denied: return denied
    category = Category.objects.filter(pk=category_id).first()
    if not category: return error('Category not found.', 404)
    if request.method == 'DELETE':
        if category.products.exists(): return error('Remove products from this category before deleting it.', 409)
        name = category.name; category.delete()
        audit(request, 'category_deleted', 'category', category_id, f'Deleted empty category {name}.')
        return Response(status=204)
    category.name = str(request.data.get('name', category.name)).strip()
    category.slug = str(request.data.get('slug', category.slug)).strip()
    try: category.full_clean()
    except ValidationError as exc: return error('; '.join(exc.messages))
    category.save()
    audit(request, 'category_updated', 'category', category.id, f'Updated category {category.name}.')
    return Response({'id': category.id, 'name': category.name, 'slug': category.slug, 'product_count': category.products.count()})


def validate_upload(file):
    if not file or file.size > 5 * 1024 * 1024 or file.size == 0:
        raise ValueError('Choose an image smaller than 5 MB.')
    if file.content_type not in ('image/jpeg', 'image/png', 'image/webp'):
        raise ValueError('Use a JPEG, PNG, or WebP image.')
    data = file.read()
    try:
        opened = Image.open(BytesIO(data))
        image_format = opened.format
        if {'image/jpeg': 'JPEG', 'image/png': 'PNG', 'image/webp': 'WEBP'}[file.content_type] != image_format:
            raise ValueError('Declared image type does not match its content.')
        opened.verify()
        opened = Image.open(BytesIO(data))
        width, height = opened.size
        if image_format not in ('JPEG', 'PNG', 'WEBP') or width < 100 or height < 100 or width * height > 24000000:
            raise ValueError('Image dimensions or format are not supported.')
        opened.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError('The uploaded file is not a valid image.')
    file.seek(0)
    suffix = {'JPEG': '.jpg', 'PNG': '.png', 'WEBP': '.webp'}[image_format]
    file.name = uuid.uuid4().hex + suffix
    return file


@strict_csrf
@api_view(['POST'])
def staff_image_upload(request, product_id):
    denied = guard(request, 'add_productimage')
    if denied: return denied
    product = Product.objects.filter(pk=product_id).first()
    if not product: return error('Product not found.', 404)
    alt = str(request.data.get('alt_text', '')).strip()
    if not alt or len(alt) > 200: return error('Image alt text is required (up to 200 characters).')
    try: file = validate_upload(request.FILES.get('image'))
    except ValueError as exc: return error(str(exc))
    position = ProductImage.objects.filter(product=product).count()
    image = ProductImage.objects.create(product=product, image=file, alt_text=alt, position=position)
    audit(request, 'image_uploaded', 'product', product.id, f'Uploaded image for {product.name}.')
    return Response({'id': image.id, 'url': image_data(image, request)['url'], 'alt': image.alt_text, 'position': image.position}, status=201)


@strict_csrf
@api_view(['PATCH', 'DELETE'])
def staff_image(request, product_id, image_id):
    denied = guard(request, 'change_productimage' if request.method == 'PATCH' else 'delete_productimage')
    if denied: return denied
    image = ProductImage.objects.filter(pk=image_id, product_id=product_id).select_related('product').first()
    if not image: return error('Image not found.', 404)
    if request.method == 'DELETE':
        image.delete()
        if image.image: image.image.delete(save=False)
        audit(request, 'image_removed', 'product', product_id, f'Removed image from {image.product.name}.')
        return Response(status=204)
    alt = str(request.data.get('alt_text', image.alt_text)).strip()
    if not alt or len(alt) > 200: return error('Image alt text is required (up to 200 characters).')
    image.alt_text = alt; image.save(update_fields=['alt_text'])
    audit(request, 'image_updated', 'product', product_id, f'Updated image alt text for {image.product.name}.')
    return Response({'id': image.id, 'url': image_data(image, request)['url'], 'alt': image.alt_text, 'position': image.position})


@strict_csrf
@api_view(['POST'])
def staff_image_reorder(request, product_id):
    denied = guard(request, 'change_productimage')
    if denied: return denied
    ids = request.data.get('image_ids', [])
    images = list(ProductImage.objects.filter(product_id=product_id))
    if not isinstance(ids, list) or any(type(value) is not int for value in ids) or len(ids) != len(images) or set(ids) != {i.id for i in images}:
        return error('Provide every image ID exactly once.')
    with transaction.atomic():
        for position, image_id in enumerate(ids):
            ProductImage.objects.filter(pk=image_id, product_id=product_id).update(position=position)
        audit(request, 'image_reordered', 'product', product_id, f'Reordered product images; primary image {ids[0] if ids else "none"}.')
    return Response({'image_ids': ids})


@api_view(['GET'])
def staff_orders(request):
    denied = guard(request, 'view_order')
    if denied: return denied
    qs = Order.objects.select_related('user').all()
    q = request.query_params.get('q', '').strip()
    if q:
        condition = Q(user__email__icontains=q)
        try: condition |= Q(pk=uuid.UUID(q))
        except ValueError: pass
        qs = qs.filter(condition)
    status = request.query_params.get('status', '')
    if status in Order.Status.values: qs = qs.filter(status=status)
    payment = request.query_params.get('payment_status', '')
    if payment in Order.PaymentStatus.values: qs = qs.filter(payment_status=payment)
    return paginated(qs, request, lambda o: {**order_data(o), 'customer': o.user.email})


@api_view(['GET'])
def staff_order(request, order_id):
    denied = guard(request, 'view_order')
    if denied: return denied
    order = Order.objects.select_related('user').prefetch_related('items').filter(pk=order_id).first()
    if not order: return error('Order not found.', 404)
    return Response({**order_data(order, True), 'customer': order.user.email,
                     'allowed_transitions': sorted(order.ALLOWED_TRANSITIONS[order.status]) if allowed(request, 'change_order') else []})


@strict_csrf
@api_view(['POST'])
def staff_order_status(request, order_id):
    denied = guard(request, 'change_order')
    if denied: return denied
    target = request.data.get('status')
    try:
        order = transition_order(order_id, target, request.user)
    except Order.DoesNotExist:
        return error('Order not found.', 404)
    except InvalidTransition as exc:
        return error(str(exc), 409)
    return Response({**order_data(order, True), 'allowed_transitions': sorted(order.ALLOWED_TRANSITIONS[order.status])})


@api_view(['GET'])
def staff_customers(request):
    denied = guard(request, 'view_user')
    if denied: return denied
    q = request.query_params.get('q', '').strip()
    qs = User.objects.filter(is_staff=False).annotate(order_count_value=Count('orders'))
    if q: qs = qs.filter(Q(email__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q))
    return paginated(qs.order_by('-date_joined'), request,
                     lambda u: {'id': u.id, 'email': u.email, 'name': (u.first_name + ' ' + u.last_name).strip(),
                                'joined_at': u.date_joined.isoformat(), 'order_count': u.order_count_value})


@api_view(['GET'])
def staff_customer(request, user_id):
    denied = guard(request, 'view_user')
    if denied: return denied
    user = User.objects.filter(pk=user_id, is_staff=False).first()
    if not user: return error('Customer not found.', 404)
    try: page, size = page_args(request)
    except ValueError as exc: return error(str(exc))
    orders = user.orders.all()
    return Response({'id': user.id, 'email': user.email, 'name': (user.first_name + ' ' + user.last_name).strip(),
                     'joined_at': user.date_joined.isoformat(), 'order_count': orders.count(),
                     'orders_page': page, 'orders_page_size': size,
                     'orders': [order_data(o) for o in orders[(page-1)*size:page*size]]})


@api_view(['GET'])
def staff_activity(request):
    denied = guard(request, 'view_auditlog')
    if denied: return denied
    qs = AuditLog.objects.select_related('actor')
    return paginated(qs, request, lambda log: {'id': log.id, 'actor': log.actor.email if log.actor else 'Former staff',
                     'action': log.action, 'target_type': log.target_type, 'target_id': log.target_id,
                     'summary': log.summary, 'created_at': log.created_at.isoformat()})
