from rest_framework.serializers import ModelSerializer
from cart.models import Cart, CartItem


class CartItemSerializer(ModelSerializer):
    class Meta:
        model = CartItem
        fields = ["id", "cart", "product", "variant", "quantity"]
        read_only_fields = ["cart"]
        validators = []  # the service handles duplicate products


class CartSerializer(ModelSerializer):
    cart_items = CartItemSerializer(many=True, read_only=True, source="items")

    class Meta:
        model = Cart
        fields = ["id", "user", "cart_items"]
        read_only_fields = ["user"]