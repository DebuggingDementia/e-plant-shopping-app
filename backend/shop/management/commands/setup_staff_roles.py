"""Create least-privilege dashboard groups; assign members in Admin as a superuser."""
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

ROLE_PERMISSIONS = {
    'Catalog manager': {'view_product', 'add_product', 'change_product', 'view_category', 'add_category', 'change_category', 'delete_category', 'view_productimage', 'add_productimage', 'change_productimage', 'delete_productimage'},
    'Order manager': {'view_order', 'change_order', 'view_orderitem', 'view_user', 'view_address'},
    'Analyst': {'view_analyticssession', 'view_analyticsevent'},
}
ROLE_PERMISSIONS['Administrator'] = set().union(*ROLE_PERMISSIONS.values(), {'view_auditlog'})

class Command(BaseCommand):
    help = 'Create exact dashboard permissions for Administrator, Catalog manager, Order manager, and Analyst.'

    def handle(self, *args, **options):
        for name, codenames in ROLE_PERMISSIONS.items():
            group, _ = Group.objects.get_or_create(name=name)
            permissions = Permission.objects.filter(content_type__app_label='shop', codename__in=codenames)
            found = set(permissions.values_list('codename', flat=True))
            missing = codenames - found
            if missing:
                raise RuntimeError(f'Missing permissions for {name}: {sorted(missing)}')
            group.permissions.set(permissions)
            self.stdout.write(f'{name}: {len(found)} permissions')
