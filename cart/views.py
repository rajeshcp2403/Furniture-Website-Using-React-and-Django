# views.py
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from cart import services
from cart.models import Cart, CartItem
from .serializers import CartSerializer, CartItemSerializer
from rest_framework import generics

class CartViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = CartSerializer

    def get_queryset(self):
        return (
            Cart.objects
            .filter(user=self.request.user)
            .prefetch_related("items")
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CartItemViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = CartItemSerializer

    def get_queryset(self):
        return CartItem.objects.filter(cart__user=self.request.user)

    def perform_create(self, serializer):
        data = serializer.validated_data
        serializer.instance = services.add_item(
            self.request.user,
            data["product"],
            data.get("quantity", 1),
            data.get("variant"),
        )

    def perform_update(self, serializer):
        item = serializer.instance
        serializer.instance = services.update_quantity(
            item, serializer.validated_data.get("quantity", item.quantity)
        )



class MyCartView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CartSerializer

    def get_object(self):
        return services.get_cart(self.request.user)
