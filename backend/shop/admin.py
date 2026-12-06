from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.core.exceptions import ValidationError
from django.forms import ModelForm
from .models import Address, AnalyticsEvent, AnalyticsSession, AuditLog, Cart, CartImport, CartItem, Category, EmailToken, Order, OrderItem, Product, ProductImage, User
from .services import transition_order

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ('email',)
    list_display = ('email', 'first_name', 'last_name', 'email_verified', 'is_staff')
    search_fields = ('email', 'first_name', 'last_name')
    fieldsets = ((None, {'fields': ('email', 'password')}), ('Personal info', {'fields': ('first_name', 'last_name', 'pending_email', 'email_verified')}), ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}), ('Dates', {'fields': ('last_login', 'date_joined')}))
    add_fieldsets = ((None, {'classes': ('wide',), 'fields': ('email', 'usable_password', 'password1', 'password2', 'is_staff', 'is_superuser')}),)

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        AuditLog.objects.create(actor=request.user, action='category_updated' if change else 'category_created',
                                target_type='category', target_id=str(obj.id), summary=f'{"Updated" if change else "Created"} category {obj.name}.')

class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'price', 'currency', 'stock_quantity', 'publication_status', 'sort_order')
    list_filter = ('publication_status', 'categories')
    search_fields = ('id', 'name', 'slug')
    readonly_fields = ('active',)
    filter_horizontal = ('categories',)
    inlines = (ProductImageInline,)

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        AuditLog.objects.create(actor=request.user, action='product_updated' if change else 'product_created',
                                target_type='product', target_id=obj.id, summary=f'{"Updated" if change else "Created"} {obj.name}; status {obj.publication_status}.')

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ('product', 'product_id_snapshot', 'product_name', 'unit_price', 'quantity', 'currency', 'line_total')

class OrderAdminForm(ModelForm):
    class Meta:
        model = Order
        fields = '__all__'

    def clean_status(self):
        status = self.cleaned_data['status']
        if self.instance.pk:
            previous = Order.objects.get(pk=self.instance.pk)
            if previous.status != status and not previous.can_transition_to(status):
                raise ValidationError('This fulfillment status transition is not allowed.')
        return status

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    form = OrderAdminForm
    list_display = ('id', 'user', 'status', 'payment_status', 'subtotal', 'currency', 'created_at')
    list_filter = ('status', 'payment_status', 'created_at')
    search_fields = ('id', 'user__email')
    readonly_fields = ('id', 'user', 'payment_status', 'currency', 'subtotal', 'delivery_address', 'idempotency_key', 'created_at')
    inlines = (OrderItemInline,)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if change and 'status' in form.changed_data:
            updated = transition_order(obj.pk, obj.status, request.user)
            obj.status = updated.status


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

@admin.register(AuditLog)
class AuditLogAdmin(ReadOnlyAdmin):
    list_display = ('created_at', 'actor', 'action', 'target_type', 'target_id', 'summary')
    def has_view_permission(self, request, obj=None): return request.user.is_superuser

@admin.register(AnalyticsSession)
class AnalyticsSessionAdmin(ReadOnlyAdmin):
    list_display = ('id', 'started_at', 'entry_route', 'source', 'device_category')
    def has_view_permission(self, request, obj=None): return request.user.is_superuser

@admin.register(AnalyticsEvent)
class AnalyticsEventAdmin(ReadOnlyAdmin):
    list_display = ('event_id', 'session', 'kind', 'route', 'occurred_at')
    def has_view_permission(self, request, obj=None): return request.user.is_superuser

@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('user', 'label', 'recipient_name', 'city', 'country', 'is_default')
    search_fields = ('user__email', 'recipient_name', 'city')
    readonly_fields = ('user',)
    def has_add_permission(self, request):
        return False

@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('user', 'updated_at')
    readonly_fields = ('user', 'updated_at')
    def has_add_permission(self, request):
        return False

@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ('cart', 'product', 'quantity')
    readonly_fields = ('cart', 'product', 'quantity')
    def has_add_permission(self, request):
        return False
    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(CartImport)
class CartImportAdmin(admin.ModelAdmin):
    list_display = ('user', 'import_key', 'created_at')
    readonly_fields = ('user', 'import_key', 'result', 'created_at')
    def has_add_permission(self, request):
        return False

@admin.register(EmailToken)
class EmailTokenAdmin(admin.ModelAdmin):
    list_display = ('user', 'purpose', 'target_email', 'expires_at', 'used_at')
    readonly_fields = ('user', 'purpose', 'token_hash', 'target_email', 'expires_at', 'used_at', 'created_at')
    def has_add_permission(self, request):
        return False
