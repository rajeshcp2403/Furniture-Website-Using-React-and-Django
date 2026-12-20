from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from cart.models import CartItem
from catalog.models import Category, Product, ProductVariant
from orders.models import Order
from .models import AgentAction, AgentConversation


class AssistantAPITestCase(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="hitl@example.com",
            password="StrongPass123!",
        )
        self.other_user = get_user_model().objects.create_user(
            email="other@example.com",
            password="StrongPass123!",
        )
        category = Category.objects.create(name="Living Room")
        self.product = Product.objects.create(
            category=category,
            name="Milan Sofa",
            sku="SOFA-001",
            description="Compact three-seater sofa",
            price=Decimal("32999.00"),
            stock_quantity=4,
            material="Fabric",
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            name="Teak Grey",
            sku="SOFA-001-TG",
            price_adjustment=Decimal("2000.00"),
            stock_quantity=3,
        )

    @patch("assistant.views.run_furniture_agent")
    def test_chat_accepts_null_session_id(self, mock_agent):
        mock_agent.return_value = {
            "answer": "Try the Milan Sofa.",
            "suggested_products": [],
        }
        response = self.client.post(
            "/api/assistant/chat/",
            {"question": "Suggest a sofa", "session_id": None},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["answer"], "Try the Milan Sofa.")
        self.assertTrue(response.data["session_id"])
        self.assertFalse(response.data["requires_approval"])
        self.assertEqual(response.data["pending_actions"], [])
        self.assertEqual(AgentConversation.objects.count(), 1)

    @patch("assistant.views.stream_furniture_agent")
    def test_stream_accepts_null_session_id(self, mock_stream):
        mock_stream.return_value = iter(["Try the ", "Milan Sofa."])
        response = self.client.post(
            "/api/assistant/stream/",
            {"question": "Suggest a sofa", "session_id": None},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        body = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("Try the ", body)
        self.assertIn("Milan Sofa.", body)
        self.assertIn('"type": "done"', body)
        self.assertIn('"pending_actions": []', body)
        self.assertEqual(AgentConversation.objects.count(), 1)

    @patch("assistant.views.run_furniture_agent")
    def test_chat_accepts_omitted_session_id(self, mock_agent):
        mock_agent.return_value = {
            "answer": "Try the Milan Sofa.",
            "suggested_products": [],
        }
        response = self.client.post(
            "/api/assistant/chat/",
            {"question": "Suggest a sofa"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["session_id"])

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"})
    @patch("assistant.services.ChatGoogleGenerativeAI")
    def test_fallback_does_not_duplicate_inr_prefix(self, mock_llm_cls):
        mock_llm_cls.return_value.invoke.side_effect = RuntimeError("API error")
        response = self.client.post(
            "/api/assistant/chat/",
            {"question": "Suggest a sofa", "session_id": None},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("Price: INR 32999.00", response.data["answer"])
        self.assertNotIn("INR INR", response.data["answer"])

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"})
    @patch("assistant.services.ChatGoogleGenerativeAI")
    def test_add_to_cart_intent_creates_pending_action_without_mutating_cart(self, mock_llm_cls):
        mock_llm_cls.return_value.invoke.return_value.content = "BEST MATCH\nMilan Sofa"
        self.client.force_authenticate(self.user)
        response = self.client.post(
            "/api/assistant/chat/",
            {"question": "Add 2 Milan sofas to my cart", "session_id": None},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["requires_approval"])
        self.assertEqual(len(response.data["pending_actions"]), 1)
        action = response.data["pending_actions"][0]
        self.assertEqual(action["status"], AgentAction.Status.PENDING)
        self.assertEqual(action["quantity"], 2)
        self.assertEqual(action["product"], self.product.id)
        self.assertFalse(CartItem.objects.filter(cart__user=self.user).exists())

    def test_order_intent_blocks_auto_execution_and_requires_human_approval(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            "/api/assistant/chat/",
            {"question": "Please place my order for the Milan sofa now", "session_id": None},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["requires_approval"])
        self.assertIn("HUMAN APPROVAL REQUIRED", response.data["answer"])
        self.assertEqual(Order.objects.count(), 0)
        self.assertFalse(CartItem.objects.filter(cart__user=self.user).exists())

    def test_stream_includes_pending_action_for_add_intent(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            "/api/assistant/stream/",
            {"question": "Place my order for a sofa", "session_id": None},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        body = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("HUMAN APPROVAL REQUIRED", body)
        self.assertIn('"requires_approval": true', body)
        self.assertEqual(AgentAction.objects.filter(status=AgentAction.Status.PENDING).count(), 1)

    def test_approve_action_allows_variant_and_qty_edit_and_prevents_replay(self):
        self.client.force_authenticate(self.user)
        create = self.client.post(
            "/api/assistant/actions/",
            {"product_id": self.product.id, "quantity": 1},
            format="json",
        )
        self.assertEqual(create.status_code, 201)
        action_id = create.data["action"]["id"]
        session_id = create.data["session_id"]

        # Unauthenticated approve must fail.
        self.client.force_authenticate(None)
        anon = self.client.post(f"/api/assistant/actions/{action_id}/approve/", format="json")
        self.assertEqual(anon.status_code, 401)

        # Wrong user must fail.
        self.client.force_authenticate(self.other_user)
        other = self.client.post(f"/api/assistant/actions/{action_id}/approve/", format="json")
        self.assertEqual(other.status_code, 403)

        # Owner approves with edited variant and quantity.
        self.client.force_authenticate(self.user)
        approve = self.client.post(
            f"/api/assistant/actions/{action_id}/approve/",
            {
                "session_id": session_id,
                "variant_id": self.variant.id,
                "quantity": 2,
            },
            format="json",
        )
        self.assertEqual(approve.status_code, 200)
        self.assertEqual(approve.data["action"]["status"], AgentAction.Status.APPROVED)
        item = CartItem.objects.get(cart__user=self.user)
        self.assertEqual(item.product_id, self.product.id)
        self.assertEqual(item.variant_id, self.variant.id)
        self.assertEqual(item.quantity, 2)

        # Replaying approve must fail.
        replay = self.client.post(f"/api/assistant/actions/{action_id}/approve/", format="json")
        self.assertEqual(replay.status_code, 400)

    def test_reject_anonymous_action_requires_matching_session_id(self):
        create = self.client.post(
            "/api/assistant/actions/",
            {"product_id": self.product.id, "quantity": 1},
            format="json",
        )
        self.assertEqual(create.status_code, 201)
        action_id = create.data["action"]["id"]
        session_id = create.data["session_id"]

        denied = self.client.post(f"/api/assistant/actions/{action_id}/reject/", format="json")
        self.assertEqual(denied.status_code, 403)

        rejected = self.client.post(
            f"/api/assistant/actions/{action_id}/reject/",
            {"session_id": session_id, "note": "Changed my mind"},
            format="json",
        )
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(rejected.data["action"]["status"], AgentAction.Status.REJECTED)
        self.assertFalse(CartItem.objects.exists())
