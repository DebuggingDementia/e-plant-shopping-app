"""Shared fulfillment transitions for dashboard and Django Admin."""
from django.db import transaction
from .models import AuditLog, Order, Product

class InvalidTransition(ValueError):
    pass

@transaction.atomic
def transition_order(order_id, target, actor):
    order = Order.objects.select_for_update().get(pk=order_id)
    if not order.can_transition_to(target):
        raise InvalidTransition('This fulfillment status transition is not allowed.')
    previous = order.status
    missing = []
    if target == Order.Status.CANCELLED:
        for item in order.items.order_by('product_id_snapshot'):
            product = Product.objects.select_for_update().filter(pk=item.product_id_snapshot).first()
            if product:
                product.stock_quantity += item.quantity
                product.save(update_fields=['stock_quantity'])
            else:
                missing.append(item.product_id_snapshot)
    order.status = target
    order.save(update_fields=['status'])
    summary = f'Changed fulfillment status from {previous} to {target}.'
    if missing:
        summary += f' Could not restock removed product IDs: {", ".join(missing)}.'
    AuditLog.objects.create(actor=actor, action='order_status', target_type='order', target_id=str(order.id), summary=summary[:240])
    return order
