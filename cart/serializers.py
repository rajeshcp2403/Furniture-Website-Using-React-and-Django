from rest_framework import serializers
from rest_framework.serializers import ModelSerializer
from cart.models import Cart, CartItem


class CartItemSerializer(ModelSerializer):
    product_details = serializers.SerializerMethodField()

    def get_product_details(self, item):
        price = item.product.price
        if item.variant_id:
            price += item.variant.price_adjustment
        return {"id": item.product_id, "name": item.product.name, "price": str(price)}

    class Meta:
        model = CartItem
        fields = ["id", "cart", "product", "variant", "quantity", "product_details"]
        read_only_fields = ["cart"]
        validators = []  # the service handles duplicate products


class CartSerializer(ModelSerializer):
    cart_items = CartItemSerializer(many=True, read_only=True, source="items")

    class Meta:
        model = Cart
        fields = ["id", "user", "cart_items"]
        read_only_fields = ["user"]