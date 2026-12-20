from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from catalog.models import Category, Product
from cart.models import Cart, CartItem
from .models import Order


class OrderAPITestCase(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="buyer@example.com",
            password="password",
        )
        self.client.force_authenticate(self.user)
        self.category = Category.objects.create(name="Tables")
        self.product = Product.objects.create(
            category=self.category,
            name="Dining Table",
            sku="TABLE-001",
            description="Wooden table",
            price=Decimal("250.00"),
            stock_quantity=5,
        )

    def checkout(self):
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product, quantity=2)
        return self.client.post(
            "/api/orders/checkout/",
            {
                "shipping_name": "Buyer",
                "shipping_email": "buyer@example.com",
                "shipping_phone": "1234567890",
                "shipping_address": "1 Main Street",
                "shipping_city": "Mumbai",
                "shipping_postal_code": "400001",
                "shipping_country": "India",
                "human_confirmed": True,
            },
            format="json",
        )

    def test_checkout_creates_order_and_decrements_stock(self):
        response = self.checkout()
        self.assertEqual(response.status_code, 201)
        order = Order.objects.get()
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.subtotal, Decimal("500.00"))
        self.assertEqual(order.total, Decimal("500.00"))
        self.assertEqual(order.items.count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 3)
        self.assertFalse(CartItem.objects.filter(cart__user=self.user).exists())

    def test_cancel_releases_stock(self):
        create_response = self.checkout()
        order_id = create_response.data["id"]
        response = self.client.post(f"/api/orders/{order_id}/cancel/")
        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 5)

    def test_collection_post_also_checks_out(self):
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product, quantity=1)
        response = self.client.post(
            "/api/orders/",
            {
                "shipping_name": "Buyer",
                "shipping_email": "buyer@example.com",
                "shipping_phone": "1234567890",
                "shipping_address": "1 Main Street",
                "shipping_city": "Mumbai",
                "shipping_postal_code": "400001",
                "shipping_country": "India",
                "human_confirmed": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)

    def test_checkout_requires_human_confirmation(self):
        Cart.objects.create(user=self.user)
        CartItem.objects.create(
            cart=Cart.objects.get(user=self.user),
            product=self.product,
            quantity=1,
        )
        response = self.client.post(
            "/api/orders/checkout/",
            {
                "shipping_name": "Buyer",
                "shipping_email": "buyer@example.com",
                "shipping_phone": "1234567890",
                "shipping_address": "1 Main Street",
                "shipping_city": "Mumbai",
                "shipping_postal_code": "400001",
                "shipping_country": "India",
                "human_confirmed": False,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Order.objects.filter(user=self.user).exists())
