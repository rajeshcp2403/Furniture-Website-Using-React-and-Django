from django.contrib import admin
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_name", "sku", "unit_price", "quantity", "line_total")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "user", "status", "total", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("order_number", "user__email", "shipping_email")
    readonly_fields = ("order_number", "subtotal", "shipping_cost", "total", "created_at", "updated_at")
    inlines = [OrderItemInline]
    def get_form(self, request, obj=None, change=False, **kwargs):
        base_form = super().get_form(request, obj, change=change, **kwargs)

        class OrderForm(base_form):
            def __init__(self, *args, **kw):
                super().__init__(*args, **kw)
                field = self.fields.get("user")
                if field:
                    if self.instance.pk is None:  # new order
                        self.initial["user"] = request.user.pk
                    field.disabled = True
                    field.widget.can_add_related = False
                    field.widget.can_change_related = False
                    field.widget.can_delete_related = False

        return OrderForm