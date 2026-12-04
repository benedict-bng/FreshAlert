from django.db import transaction

from .models import StockAction, StockBatch


class ActionError(ValueError):
    """Raised when an action cannot be applied to a batch."""


@transaction.atomic
def record_action(batch, action_type, quantity=0, new_price=None, notes="", created_at=None):
    """Apply an action to a batch and log it.

    - sold / removed / disposed / donated: reduce quantity_remaining
    - discounted: lower the selling price (stock quantity unchanged)
    """
    batch = StockBatch.objects.select_for_update().get(pk=batch.pk)
    previous_price = batch.selling_price

    if action_type in StockAction.REDUCING:
        if not quantity or quantity <= 0:
            raise ActionError("Enter a quantity greater than zero.")
        if quantity > batch.quantity_remaining:
            raise ActionError(f"Only {batch.quantity_remaining} unit(s) remaining in this batch.")
        batch.quantity_remaining -= quantity
        new_price = None
        previous_price = None
    elif action_type == StockAction.DISCOUNTED:
        if new_price is None or new_price <= 0:
            raise ActionError("Enter the new (discounted) selling price.")
        if new_price >= batch.selling_price:
            raise ActionError(f"The new price must be lower than the current price (KSh {batch.selling_price}).")
        if batch.quantity_remaining == 0:
            raise ActionError("This batch has no stock left to discount.")
        quantity = quantity or batch.quantity_remaining
        batch.selling_price = new_price
    else:
        raise ActionError("Unknown action type.")

    batch.is_actioned = True
    batch.save()

    kwargs = {}
    if created_at is not None:
        kwargs["created_at"] = created_at
    return StockAction.objects.create(
        batch=batch,
        action_type=action_type,
        quantity=quantity,
        previous_price=previous_price,
        new_price=new_price,
        notes=notes,
        **kwargs,
    )
