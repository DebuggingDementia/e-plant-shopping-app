import uuid
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('Email is required')
        user = self.model(email=self.normalize_email(email).lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('email_verified', True)
        if not extra_fields['is_staff'] or not extra_fields['is_superuser']:
            raise ValueError('A superuser must have staff and superuser permissions')
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = None
    email = models.EmailField(unique=True)
    email_verified = models.BooleanField(default=False)
    pending_email = models.EmailField(blank=True)
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        constraints = [models.UniqueConstraint(Lower('email'), name='unique_lower_user_email')]

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        if self.pending_email:
            self.pending_email = self.pending_email.strip().lower()
        super().save(*args, **kwargs)


class EmailToken(models.Model):
    class Purpose(models.TextChoices):
        VERIFY = 'verify', 'Verify email'
        RESET = 'reset', 'Reset password'
        CHANGE = 'change', 'Change email'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='email_tokens')
    purpose = models.CharField(max_length=12, choices=Purpose.choices)
    token_hash = models.CharField(max_length=64, unique=True)
    target_email = models.EmailField()
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def valid(self):
        return self.used_at is None and self.expires_at > timezone.now()


class AuthThrottle(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    count = models.PositiveIntegerField(default=0)
    window_started = models.DateTimeField(default=timezone.now)
    locked_until = models.DateTimeField(null=True, blank=True)


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=110, unique=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'categories'

    def __str__(self):
        return self.name


class Product(models.Model):
    class PublicationStatus(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        PUBLISHED = 'published', 'Published'
        ARCHIVED = 'archived', 'Archived'

    id = models.CharField(max_length=80, primary_key=True)
    slug = models.SlugField(max_length=100, unique=True)
    name = models.CharField(max_length=160)
    short_description = models.CharField(max_length=240)
    full_description = models.TextField()
    price = models.DecimalField(max_digits=9, decimal_places=2, validators=[MinValueValidator(0)])
    currency = models.CharField(max_length=3, default='USD')
    stock_quantity = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)
    publication_status = models.CharField(max_length=12, choices=PublicationStatus.choices, default=PublicationStatus.PUBLISHED, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)
    categories = models.ManyToManyField(Category, related_name='products')
    botanical_name = models.CharField(max_length=160, blank=True)
    light_needs = models.CharField(max_length=160, blank=True)
    watering_guidance = models.TextField(blank=True)
    size_information = models.CharField(max_length=160, blank=True)
    pet_safety = models.CharField(max_length=160, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['sort_order', 'name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.active = self.publication_status == self.PublicationStatus.PUBLISHED
        if kwargs.get('update_fields') is not None and 'publication_status' in kwargs['update_fields']:
            kwargs['update_fields'] = set(kwargs['update_fields']) | {'active'}
        super().save(*args, **kwargs)


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='products/', blank=True)
    static_path = models.CharField(max_length=255, blank=True)
    alt_text = models.CharField(max_length=200)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['position', 'id']

    def __str__(self):
        return f'{self.product.name} image {self.position + 1}'


class Address(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    label = models.CharField(max_length=60, blank=True)
    recipient_name = models.CharField(max_length=160)
    line1 = models.CharField(max_length=200)
    line2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=100)
    region = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=30)
    country = models.CharField(max_length=2)
    phone = models.CharField(max_length=40, blank=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_default', '-id']

    def __str__(self):
        return f'{self.label or self.recipient_name} — {self.city}'

    def snapshot(self):
        return {key: getattr(self, key) for key in ('recipient_name', 'line1', 'line2', 'city', 'region', 'postal_code', 'country', 'phone')}


class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='cart')
    updated_at = models.DateTimeField(auto_now=True)


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        constraints = [models.UniqueConstraint(fields=['cart', 'product'], name='unique_cart_product')]


class CartImport(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    import_key = models.UUIDField()
    result = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'import_key'], name='unique_cart_import')]


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        CONFIRMED = 'confirmed', 'Confirmed'
        PREPARING = 'preparing', 'Preparing'
        SHIPPED = 'shipped', 'Shipped'
        DELIVERED = 'delivered', 'Delivered'
        CANCELLED = 'cancelled', 'Cancelled'

    class PaymentStatus(models.TextChoices):
        UNPAID = 'unpaid', 'Unpaid demo order'

    ALLOWED_TRANSITIONS = {
        Status.PENDING: {Status.CONFIRMED, Status.CANCELLED},
        Status.CONFIRMED: {Status.PREPARING, Status.CANCELLED},
        Status.PREPARING: {Status.SHIPPED, Status.CANCELLED},
        Status.SHIPPED: {Status.DELIVERED},
        Status.DELIVERED: set(),
        Status.CANCELLED: set(),
    }

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='orders')
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    payment_status = models.CharField(max_length=12, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID)
    currency = models.CharField(max_length=3, default='USD')
    subtotal = models.DecimalField(max_digits=11, decimal_places=2)
    delivery_address = models.JSONField()
    idempotency_key = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [models.UniqueConstraint(fields=['user', 'idempotency_key'], name='unique_order_request')]

    def can_transition_to(self, target):
        return target in self.ALLOWED_TRANSITIONS[self.status]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    product_id_snapshot = models.CharField(max_length=80)
    product_name = models.CharField(max_length=160)
    unit_price = models.DecimalField(max_digits=9, decimal_places=2)
    quantity = models.PositiveIntegerField()
    currency = models.CharField(max_length=3)
    line_total = models.DecimalField(max_digits=11, decimal_places=2)


class AuditLog(models.Model):
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='staff_actions')
    action = models.CharField(max_length=60)
    target_type = models.CharField(max_length=40)
    target_id = models.CharField(max_length=100)
    summary = models.CharField(max_length=240)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at', '-id']


class AnalyticsSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    started_at = models.DateTimeField(default=timezone.now, db_index=True)
    last_seen_at = models.DateTimeField(default=timezone.now)
    entry_route = models.CharField(max_length=60, default='unknown')
    source = models.CharField(max_length=60, default='direct / unknown')
    medium = models.CharField(max_length=60, blank=True)
    campaign = models.CharField(max_length=60, blank=True)
    device_category = models.CharField(max_length=12, default='desktop')

    class Meta:
        indexes = [models.Index(fields=['started_at', 'source']), models.Index(fields=['entry_route', 'started_at'])]


class AnalyticsEvent(models.Model):
    class Kind(models.TextChoices):
        PAGE_VIEW = 'page_view', 'Page view'
        PRODUCT_VIEW = 'product_view', 'Product view'
        SEARCH = 'search_performed', 'Search performed'
        CATEGORY = 'category_selected', 'Category selected'
        ADD = 'add_to_cart', 'Add to cart'
        REMOVE = 'remove_from_cart', 'Remove from cart'
        CHECKOUT = 'checkout_started', 'Checkout started'
        REGISTER = 'registration_created', 'Registration created'
        ORDER = 'order_created', 'Order created'

    event_id = models.UUIDField(unique=True)
    session = models.ForeignKey(AnalyticsSession, on_delete=models.CASCADE, related_name='events')
    kind = models.CharField(max_length=32, choices=Kind.choices)
    route = models.CharField(max_length=60)
    product_id = models.CharField(max_length=80, blank=True)
    category_slug = models.SlugField(max_length=110, blank=True)
    query_length = models.PositiveSmallIntegerField(null=True, blank=True)
    result_count = models.PositiveSmallIntegerField(null=True, blank=True)
    order = models.OneToOneField(Order, null=True, blank=True, on_delete=models.SET_NULL, related_name='analytics_event')
    occurred_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['occurred_at', 'id']
        indexes = [models.Index(fields=['session', 'occurred_at']), models.Index(fields=['kind', 'occurred_at']), models.Index(fields=['product_id', 'occurred_at'])]
