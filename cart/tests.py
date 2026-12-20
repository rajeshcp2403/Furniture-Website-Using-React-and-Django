from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from catalog.models import Category, Product
from payments.models import Payment


class CartCheckoutFlowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email="buyer@example.com")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        category = Category.objects.create(name="Living")
        self.product = Product.objects.create(
            category=category, name="Chair", sku="CHAIR", description="Chair",
            price="100.00", stock_quantity=5,
        )

    def test_cart_update_is_used_for_checkout_and_cod_payment(self):
        response = self.client.post("/api/cart/cart-items/", {
            "product": self.product.pk, "quantity": 1,
        }, format="json")
        self.assertEqual(response.status_code, 201)
        item_id = response.data["id"]
        response = self.client.patch(f"/api/cart/cart-items/{item_id}/", {
            "quantity": 3,
        }, format="json")
        self.assertEqual(response.status_code, 200)
        cart = self.client.get("/api/cart/").data
        self.assertEqual(cart["cart_items"][0]["quantity"], 3)
        self.assertEqual(cart["cart_items"][0]["product_details"]["name"], "Chair")
        order = self.client.post("/api/orders/checkout/", {
            "human_confirmed": True,
            "shipping_name": "Buyer", "shipping_email": "buyer@example.com",
            "shipping_phone": "1234567890", "shipping_address": "1 Main St",
            "shipping_city": "Pune", "shipping_postal_code": "411001",
            "shipping_country": "India",
        }, format="json")
        self.assertEqual(order.status_code, 201)
        self.assertEqual(order.data["total"], "300.00")
        payment = self.client.post("/api/payments/initiate/", {
            "order_id": order.data["id"], "method": "cod",
        }, format="json")
        self.assertEqual(payment.status_code, 201)
        self.assertEqual(payment.data["status"], Payment.Status.PENDING)
        self.assertEqual(self.client.get("/api/cart/").data["cart_items"], [])
