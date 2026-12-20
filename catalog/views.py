from django.db.models import Q
from rest_framework import filters, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from rest_framework.viewsets import ModelViewSet

from .models import Category, Product
from .serializers import (
    CategorySerializer,
    ProductReviewSerializer,
    ProductSerializer,
)
from .models import ProductReview
from orders.models import Order


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.prefetch_related("subcategories")
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "slug", "description", "sku", "material", "category__name"]
    ordering_fields = ["name", "price", "created_at"]

    def get_queryset(self):
        queryset = (
            Product.objects.filter(is_active=True)
            .select_related("category")
            .prefetch_related("images", "variants")
        )
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(
                Q(category__slug=category) | Q(category__name__iexact=category)
            )
        return queryset


class ProductReviewViewSet(ModelViewSet):
    serializer_class = ProductReviewSerializer

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsAuthenticated()]
        return [AllowAny()]

    def get_queryset(self):
        queryset = ProductReview.objects.select_related(
            "product",
            "user",
            "order",
        )
        product = self.request.query_params.get("product")
        if product:
            queryset = queryset.filter(product_id=product)
        return queryset

    def perform_create(self, serializer):
        product_id = serializer.validated_data["product"].pk
        order = serializer.validated_data["order"]
        if order.user_id != self.request.user.pk:
            raise ValidationError({"order": "This order does not belong to you."})
        if order.status in (Order.Status.PENDING, Order.Status.CANCELLED):
            raise ValidationError(
                {"order": "Reviews require a completed or paid order."}
            )
        if not order.items.filter(product_id=product_id).exists():
            raise ValidationError(
                {"product": "You can only review a product from this order."}
            )
        if ProductReview.objects.filter(
            user=self.request.user,
            product_id=product_id,
            order=order,
        ).exists():
            raise ValidationError({"detail": "You have already reviewed this product for this order."})
        serializer.save(user=self.request.user)

    def get_object(self):
        review = super().get_object()
        if self.action in ("update", "partial_update", "destroy"):
            if review.user_id != self.request.user.pk:
                raise ValidationError({"detail": "You can only edit your own review."})
        return review
