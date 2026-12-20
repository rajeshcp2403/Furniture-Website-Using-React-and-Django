import uuid

from django.db import models


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH_ON_DELIVERY = "cod", "Cash on delivery"
        CARD = "card", "Card"
        UPI = "upi", "UPI"
        WALLET = "wallet", "Wallet"
        BANK_TRANSFER = "bank_transfer", "Bank transfer"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
        REFUNDED = "refunded", "Refunded"
        PARTIALLY_REFUNDED = "partially_refunded", "Partially refunded"

    order = models.OneToOneField(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="payment",
    )
    payment_number = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    method = models.CharField(
        max_length=20,
        choices=Method.choices,
        default=Method.CASH_ON_DELIVERY,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    provider = models.CharField(max_length=100, blank=True)
    provider_order_id = models.CharField(max_length=255, blank=True)
    provider_payment_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
    )
    failure_reason = models.CharField(max_length=500, blank=True)
    refunded_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
    )
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return str(self.payment_number)
