from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from cart.models import Cart, CartItem
from catalog.models import Product, ProductVariant
from .models import Order, OrderItem


@transaction.atomic
def place_order(user, shipping_data):
    cart = (
        Cart.objects.select_for_update()
        .filter(user=user)
        .first()
    )
    if cart is None:
        raise ValidationError({"cart": "Cart is empty."})

    cart_items = list(
        CartItem.objects.select_for_update().filter(cart=cart)
    )
    if not cart_items:
        raise ValidationError({"cart": "Cart is empty."})

    line_rows = []
    subtotal = Decimal("0")

    for cart_item in cart_items:
        product = Product.objects.select_for_update().get(pk=cart_item.product_id)
        variant = None
        if cart_item.variant_id is not None:
            variant = (
                ProductVariant.objects.select_for_update()
                .get(pk=cart_item.variant_id)
            )

        if not product.is_active:
            raise ValidationError(
                {"cart": f'Product "{product.name}" is not available.'}
            )
        if variant is not None:
            if not variant.is_active:
                raise ValidationError(
                    {"cart": f'Variant "{variant.name}" is not available.'}
                )
            if variant.product_id != product.pk:
                raise ValidationError({"cart": "Invalid product variant."})
            available_stock = variant.stock_quantity
            unit_price = product.price + variant.price_adjustment
            sku = variant.sku
        else:
            available_stock = product.stock_quantity
            unit_price = product.price
            sku = product.sku

        if cart_item.quantity > available_stock:
            raise ValidationError(
                {"cart": f'Not enough stock for "{product.name}".'}
            )

        line_total = unit_price * cart_item.quantity
        subtotal += line_total
        line_rows.append((cart_item, product, variant, unit_price, sku, line_total))

    shipping_cost = shipping_data.get("shipping_cost", Decimal("0"))
    if shipping_cost is None:
        shipping_cost = Decimal("0")
    total = subtotal + Decimal(str(shipping_cost))

    order = Order.objects.create(
        user=user,
        subtotal=subtotal,
        shipping_cost=shipping_cost,
        total=total,
        **{
            key: shipping_data[key]
            for key in (
                "shipping_name",
                "shipping_email",
                "shipping_phone",
                "shipping_address",
                "shipping_city",
                "shipping_postal_code",
                "shipping_country",
            )
        },
    )

    for cart_item, product, variant, unit_price, sku, line_total in line_rows:
        OrderItem.objects.create(
            order=order,
            product=product,
            variant=variant,
            product_name=product.name,
            sku=sku,
            unit_price=unit_price,
            quantity=cart_item.quantity,
            line_total=line_total,
        )

        if variant is not None:
            variant.stock_quantity -= cart_item.quantity
            variant.save(update_fields=["stock_quantity"])
        else:
            product.stock_quantity -= cart_item.quantity
            product.save(update_fields=["stock_quantity"])

    cart_items_model = CartItem.objects.filter(cart=cart)
    cart_items_model.delete()
    return order


@transaction.atomic
def cancel_order(order):
    order = Order.objects.select_for_update().select_related("user").get(pk=order.pk)
    if order.status == Order.Status.CANCELLED:
        raise ValidationError({"status": "Order is already cancelled."})
    if order.status in (Order.Status.SHIPPED, Order.Status.DELIVERED):
        raise ValidationError({"status": "This order can no longer be cancelled."})

    for item in OrderItem.objects.select_for_update().filter(order=order):
        if item.product_id is None:
            continue
        if item.variant_id is not None:
            variant = (
                ProductVariant.objects.select_for_update()
                .filter(pk=item.variant_id)
                .first()
            )
            if variant is not None:
                variant.stock_quantity += item.quantity
                variant.save(update_fields=["stock_quantity"])
            continue
        product = Product.objects.select_for_update().filter(pk=item.product_id).first()
        if product is not None:
            product.stock_quantity += item.quantity
            product.save(update_fields=["stock_quantity"])

    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status", "updated_at"])
    return order


@transaction.atomic
def update_order_status(order, status):
    allowed = {choice for choice, _ in Order.Status.choices}
    if status not in allowed:
        raise ValidationError({"status": "Invalid order status."})
    if status == Order.Status.CANCELLED:
        return cancel_order(order)

    order = Order.objects.select_for_update().get(pk=order.pk)
    order.status = status
    order.save(update_fields=["status", "updated_at"])
    return order


create_order = place_order


def create_order_from_cart(user, shipping_data):
    return place_order(user, shipping_data)
