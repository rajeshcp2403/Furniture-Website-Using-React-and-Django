# cart/services.py
from django.db import transaction
from rest_framework.exceptions import ValidationError

from .models import Cart, CartItem


def get_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def _validate_quantity(quantity):
    if quantity < 1:
        raise ValidationError({"quantity": "Quantity must be at least 1."})


@transaction.atomic
def add_item(user, product, quantity=1, variant=None):
    """Add a product, or increase its quantity if already in the cart."""
    _validate_quantity(quantity)
    if variant is not None and variant.product_id != product.pk:
        raise ValidationError({"variant": "Variant does not belong to this product."})

    if variant is not None:
        available_stock = variant.stock_quantity
    else:
        available_stock = product.stock_quantity
    if quantity > available_stock:
        raise ValidationError({"quantity": "Not enough stock available."})

    item, created = CartItem.objects.select_for_update().get_or_create(
        cart=get_cart(user),
        product=product,
        variant=variant,
        defaults={"quantity": quantity},
    )
    if not created:
        new_quantity = item.quantity + quantity
        if new_quantity > available_stock:
            raise ValidationError({"quantity": "Not enough stock available."})
        item.quantity = new_quantity
        item.save(update_fields=["quantity"])
    return item


def update_quantity(item, quantity):
    _validate_quantity(quantity)
    available_stock = (
        item.variant.stock_quantity
        if item.variant_id is not None
        else item.product.stock_quantity
    )
    if quantity > available_stock:
        raise ValidationError({"quantity": "Not enough stock available."})
    item.quantity = quantity
    item.save(update_fields=["quantity"])
    return item


def clear_cart(user):
    CartItem.objects.filter(cart__user=user).delete()