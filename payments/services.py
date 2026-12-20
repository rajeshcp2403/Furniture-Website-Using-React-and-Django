from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from orders.models import Order
from orders.services import cancel_order
from .models import Payment


@transaction.atomic
def initiate_payment(user, order_id, method, provider=""):
    order = (
        Order.objects.select_for_update()
        .filter(pk=order_id, user=user)
        .first()
    )
    if order is None:
        raise ValidationError({"order_id": "Order not found."})
    if order.status == Order.Status.CANCELLED:
        raise ValidationError({"order_id": "Cannot pay a cancelled order."})
    if hasattr(order, "payment"):
        raise ValidationError({"order_id": "A payment already exists for this order."})

    payment = Payment.objects.create(
        order=order,
        method=method,
        amount=order.total,
        currency="INR",
        provider=provider,
    )
    return payment


@transaction.atomic
def complete_payment(payment, provider_order_id="", provider_payment_id=""):
    payment = Payment.objects.select_for_update().select_related("order").get(pk=payment.pk)
    if payment.status in (
        Payment.Status.CANCELLED,
        Payment.Status.REFUNDED,
        Payment.Status.PARTIALLY_REFUNDED,
    ):
        raise ValidationError({"status": "Payment can no longer be completed."})
    if payment.status == Payment.Status.SUCCEEDED:
        raise ValidationError({"status": "Payment is already completed."})

    payment.status = Payment.Status.SUCCEEDED
    payment.provider_order_id = provider_order_id or payment.provider_order_id
    payment.provider_payment_id = provider_payment_id or payment.provider_payment_id
    payment.failure_reason = ""
    payment.paid_at = timezone.now()
    payment.save()

    if payment.order.status not in (
        Order.Status.SHIPPED,
        Order.Status.DELIVERED,
        Order.Status.CANCELLED,
    ):
        payment.order.status = Order.Status.PAID
        payment.order.save(update_fields=["status", "updated_at"])
    return payment


@transaction.atomic
def fail_payment(payment, reason=""):
    payment = Payment.objects.select_for_update().select_related("order").get(pk=payment.pk)
    if payment.status in (
        Payment.Status.SUCCEEDED,
        Payment.Status.REFUNDED,
        Payment.Status.PARTIALLY_REFUNDED,
    ):
        raise ValidationError({"status": "This payment can no longer be failed."})
    payment.status = Payment.Status.FAILED
    payment.failure_reason = reason[:500]
    payment.save(update_fields=["status", "failure_reason", "updated_at"])
    return payment


@transaction.atomic
def cancel_payment(payment):
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.status == Payment.Status.SUCCEEDED:
        raise ValidationError({"status": "Succeeded payments must be refunded."})
    if payment.status in (
        Payment.Status.CANCELLED,
        Payment.Status.REFUNDED,
        Payment.Status.PARTIALLY_REFUNDED,
    ):
        raise ValidationError({"status": "Payment cannot be cancelled."})
    payment.status = Payment.Status.CANCELLED
    payment.save(update_fields=["status", "updated_at"])
    return payment


@transaction.atomic
def refund_payment(payment, amount):
    payment = (
        Payment.objects.select_for_update()
        .select_related("order")
        .get(pk=payment.pk)
    )
    if payment.status not in (
        Payment.Status.SUCCEEDED,
        Payment.Status.PARTIALLY_REFUNDED,
    ):
        raise ValidationError({"status": "Only completed payments can be refunded."})

    remaining = payment.amount - payment.refunded_amount
    if amount > remaining:
        raise ValidationError({"amount": "Refund amount exceeds the remaining balance."})

    payment.refunded_amount += amount
    if payment.refunded_amount == payment.amount:
        payment.status = Payment.Status.REFUNDED
    else:
        payment.status = Payment.Status.PARTIALLY_REFUNDED
    payment.refunded_at = timezone.now()
    payment.save()

    if payment.status == Payment.Status.REFUNDED:
        if payment.order.status in (
            Order.Status.PENDING,
            Order.Status.PAID,
            Order.Status.PROCESSING,
        ):
            cancel_order(payment.order)
    return payment
