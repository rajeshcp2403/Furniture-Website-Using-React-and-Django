from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from catalog.models import Category, Product
from orders.models import Order
from .models import Payment


class PaymentAPITestCase(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="payment@example.com",
            password="password",
        )
        self.staff = get_user_model().objects.create_superuser(
            email="staff@example.com",
            password="password",
        )
        self.category = Category.objects.create(name="Payments")
        self.product = Product.objects.create(
            category=self.category,
            name="Chair",
            sku="CHAIR-001",
            description="Chair",
            price=Decimal("100.00"),
            stock_quantity=10,
        )
        self.order = Order.objects.create(
            user=self.user,
            shipping_name="Buyer",
            shipping_email="payment@example.com",
            shipping_phone="1234567890",
            shipping_address="1 Main Street",
            shipping_city="Mumbai",
            shipping_postal_code="400001",
            shipping_country="India",
            subtotal=Decimal("100.00"),
            shipping_cost=Decimal("0.00"),
            total=Decimal("100.00"),
        )

    def initiate(self):
        self.client.force_authenticate(self.user)
        return self.client.post(
            "/api/payments/initiate/",
            {
                "order_id": self.order.id,
                "method": "upi",
                "provider": "test",
            },
            format="json",
        )

    def test_initiate_payment(self):
        response = self.initiate()
        self.assertEqual(response.status_code, 201)
        payment = Payment.objects.get(order=self.order)
        self.assertEqual(payment.status, Payment.Status.PENDING)
        self.assertEqual(payment.amount, Decimal("100.00"))

    def test_complete_payment_marks_order_paid(self):
        self.initiate()
        payment = Payment.objects.get(order=self.order)
        self.client.force_authenticate(self.staff)
        response = self.client.post(
            f"/api/payments/{payment.id}/complete/",
            {
                "provider_order_id": "order-1",
                "provider_payment_id": "payment-1",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)
        self.assertEqual(self.order.status, Order.Status.PAID)

    def test_partial_and_full_refund(self):
        self.initiate()
        payment = Payment.objects.get(order=self.order)
        self.client.force_authenticate(self.staff)
        self.client.post(
            f"/api/payments/{payment.id}/complete/",
            format="json",
        )
        response = self.client.post(
            f"/api/payments/{payment.id}/refund/",
            {"amount": "40.00"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PARTIALLY_REFUNDED)
        self.assertEqual(payment.refunded_amount, Decimal("40.00"))

        response = self.client.post(
            f"/api/payments/{payment.id}/refund/",
            {"amount": "60.00"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.REFUNDED)
        self.assertEqual(self.order.status, Order.Status.CANCELLED)
