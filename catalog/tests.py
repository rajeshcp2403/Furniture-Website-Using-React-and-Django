from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import Category, Product, ProductReview
from orders.models import Order, OrderItem


class ProductReviewTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="review@example.com",
            password="StrongPass123!",
        )
        self.category = Category.objects.create(name="Dining")
        self.product = Product.objects.create(
            category=self.category,
            name="Roma Dining Set",
            sku="DIN-001",
            description="Compact dining set",
            price=Decimal("24999.00"),
            stock_quantity=5,
        )
        self.order = Order.objects.create(
            user=self.user,
            status=Order.Status.PAID,
            shipping_name="Buyer",
            shipping_email="review@example.com",
            shipping_phone="1234567890",
            shipping_address="Address",
            shipping_city="City",
            shipping_postal_code="123",
            shipping_country="India",
            subtotal=Decimal("24999.00"),
            total=Decimal("24999.00"),
        )
        OrderItem.objects.create(
            order=self.order,
            product=self.product,
            product_name=self.product.name,
            sku=self.product.sku,
            unit_price=self.product.price,
            quantity=1,
            line_total=self.product.price,
        )

    def test_guest_cannot_review(self):
        response = self.client.post(
            "/api/catalog/reviews/",
            {
                "product": self.product.id,
                "order": self.order.id,
                "rating": 5,
                "title": "Excellent",
                "comment": "Very comfortable.",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    def test_verified_buyer_can_review(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            "/api/catalog/reviews/",
            {
                "product": self.product.id,
                "order": self.order.id,
                "rating": 5,
                "title": "Excellent",
                "comment": "Very comfortable.",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(
            ProductReview.objects.filter(
                user=self.user,
                product=self.product,
                order=self.order,
            ).exists()
        )
