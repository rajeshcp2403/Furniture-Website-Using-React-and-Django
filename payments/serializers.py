from decimal import Decimal

from rest_framework import serializers

from orders.models import Order
from .models import Payment


class InitiatePaymentSerializer(serializers.Serializer):
    order_id = serializers.IntegerField(min_value=1)
    method = serializers.ChoiceField(choices=Payment.Method.choices)
    provider = serializers.CharField(max_length=100, required=False, allow_blank=True)

    def validate_order_id(self, value):
        request = self.context["request"]
        order = Order.objects.filter(pk=value, user=request.user).first()
        if order is None:
            raise serializers.ValidationError("Order not found.")
        if order.status == Order.Status.CANCELLED:
            raise serializers.ValidationError("Cannot pay a cancelled order.")
        if hasattr(order, "payment"):
            raise serializers.ValidationError("A payment already exists for this order.")
        return value


class CompletePaymentSerializer(serializers.Serializer):
    provider_order_id = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True,
    )
    provider_payment_id = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True,
    )


class RefundPaymentSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )


class PaymentSerializer(serializers.ModelSerializer):
    order_number = serializers.UUIDField(source="order.order_number", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "payment_number",
            "order",
            "order_number",
            "method",
            "status",
            "amount",
            "currency",
            "provider",
            "provider_order_id",
            "provider_payment_id",
            "failure_reason",
            "refunded_amount",
            "metadata",
            "created_at",
            "updated_at",
            "paid_at",
            "refunded_at",
        ]
        read_only_fields = fields
