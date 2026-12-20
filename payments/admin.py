from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "payment_number",
        "order",
        "method",
        "status",
        "amount",
        "currency",
        "created_at",
    )
    list_filter = ("status", "method", "currency", "created_at")
    search_fields = (
        "payment_number",
        "order__order_number",
        "provider_order_id",
        "provider_payment_id",
    )
    readonly_fields = (
        "payment_number",
        "amount",
        "currency",
        "refunded_amount",
        "paid_at",
        "refunded_at",
        "created_at",
        "updated_at",
    )
