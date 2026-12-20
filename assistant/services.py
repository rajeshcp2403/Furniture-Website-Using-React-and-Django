import os
import re
from decimal import Decimal
from typing import TypedDict
import logging

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, StateGraph
from pypdf import PdfReader
from rest_framework.exceptions import PermissionDenied, ValidationError

from cart import services as cart_services
from catalog.models import Product, ProductVariant
from .models import AgentAction, AgentMessage


logger = logging.getLogger(__name__)


FURNITURE_TERMS = (
    "furniture", "chair", "table", "desk", "bed", "sofa", "couch", "cabinet",
    "wardrobe", "shelf", "shelves", "dining", "room", "wood", "wooden",
    "interior", "design", "matress", "mattress", "drawer", "armchair",
    "stool", "bench", "cupboard", "dining", "office", "living", "bedroom",
)


ADD_TO_CART_RE = re.compile(
    r"\b("
    r"add\s+(?:\w+\s+){0,5}to\s+(?:my\s+|the\s+)?(?:cart|bag)"
    r"|put\s+(?:\w+\s+){0,5}in\s+(?:my\s+|the\s+)?(?:cart|bag)"
    r"|i\s+(?:want|would\s+like|'d\s+like)\s+to\s+(?:buy|order|purchase|add)"
    r"|(?:buy|purchase|order)\s+(?:this|that|the|a|an|\d+)\b"
    r")\b",
    re.IGNORECASE,
)

ORDER_GUARD_RE = re.compile(
    r"\b("
    r"place\s+(?:my\s+|the\s+|an?\s+)?order"
    r"|check\s*out"
    r"|complete\s+(?:my\s+|the\s+)?(?:order|purchase)"
    r"|pay\s+(?:now|for\s+)"
    r"|cancel\s+(?:my\s+|the\s+)?order"
    r")\b",
    re.IGNORECASE,
)

QUANTITY_RE = re.compile(
    r"\b(?:add|buy|order|purchase|put|want|need|get)\s+(?:me\s+)?(\d{1,2})\b"
    r"|\b(\d{1,2})\s+(?:units?|pieces?|pcs?|items?|chairs?|tables?|sofas?|couches?|beds?|desks?|stools?|benches?|cabinets?|wardrobes?|shelves?|sets?)\b",
    re.IGNORECASE,
)


class AgentState(TypedDict, total=False):
    question: str
    image_mime: str
    image_bytes: bytes
    document_text: str
    allowed: bool
    product_context: str
    answer: str
    suggested_products: list
    action_intent: str | None
    requested_quantity: int
    requires_approval: bool
    approval_reason: str


def _detect_action_intent(question):
    text = (question or "").strip()
    if not text:
        return None, 1, ""

    quantity = 1
    qty_match = QUANTITY_RE.search(text)
    if qty_match:
        raw_qty = qty_match.group(1) or qty_match.group(2)
        parsed = int(raw_qty)
        if 1 <= parsed <= 20:
            quantity = parsed

    if ORDER_GUARD_RE.search(text):
        return (
            "order_confirmation",
            quantity,
            "Orders, payments, and cancellations require your explicit confirmation and cannot be executed automatically.",
        )

    if ADD_TO_CART_RE.search(text):
        return (
            "add_to_cart",
            quantity,
            "Review the product, finish, and quantity before adding it to your bag.",
        )

    return None, 1, ""


def _hitl_check(state):
    if not state.get("allowed"):
        return {
            "action_intent": None,
            "requested_quantity": 1,
            "requires_approval": False,
            "approval_reason": "",
        }
    intent, quantity, reason = _detect_action_intent(state.get("question", ""))
    has_products = bool(state.get("suggested_products"))
    requires_approval = intent == "order_confirmation" or (
        intent == "add_to_cart" and has_products
    )
    return {
        "action_intent": intent,
        "requested_quantity": quantity,
        "requires_approval": requires_approval,
        "approval_reason": reason if requires_approval else "",
    }


def _serialize_suggested_product(product):
    variants = [
        {
            "id": variant.id,
            "name": variant.name,
            "sku": variant.sku,
            "price_adjustment": str(variant.price_adjustment),
            "unit_price": str(product.price + variant.price_adjustment),
            "stock_quantity": variant.stock_quantity,
        }
        for variant in product.variants.all()
        if variant.is_active and variant.stock_quantity > 0
    ]
    return {
        "id": product.id,
        "name": product.name,
        "slug": product.slug,
        "price": str(product.price),
        "category": product.category.name,
        "stock_quantity": product.stock_quantity,
        "variants": variants,
    }


def _is_furniture_request(state):
    text = state.get("question", "").lower()
    if state.get("image_bytes") or state.get("document_text"):
        return True
    return any(term in text for term in FURNITURE_TERMS)


def _retrieve_products(state):
    text = state.get("question", "")
    lowered = text.lower()
    category_terms = {
        "dining": ("dining", "table", "chair"),
        "living": ("living", "sofa", "couch", "chair"),
        "bedroom": ("bed", "bedroom", "mattress", "nightstand"),
        "office": ("office", "desk", "workstation"),
        "outdoor": ("outdoor", "garden", "swing"),
        "storage": ("storage", "rack", "shelf", "cabinet"),
    }
    inferred_categories = [
        category
        for category, terms in category_terms.items()
        if any(term in lowered for term in terms)
    ]

    base_queryset = (
        Product.objects.filter(is_active=True, stock_quantity__gt=0)
        .select_related("category")
        .prefetch_related("images", "variants")
    )
    category_queryset = base_queryset
    if inferred_categories:
        category_queryset = base_queryset.filter(
            Q(category__name__icontains=inferred_categories[0])
            | Q(name__icontains=inferred_categories[0])
        )

    products = list(category_queryset.order_by("-created_at")[:12])
    if not products:
        products = list(
            base_queryset.filter(
                Q(name__icontains=text)
                | Q(description__icontains=text)
                | Q(material__icontains=text)
            )[:12]
        )
    if not products:
        products = list(base_queryset.order_by("-created_at")[:8])

    # Prioritize products whose name tokens appear directly in the user's request.
    tokens = {tok for tok in re.findall(r"[a-z0-9]+", lowered) if len(tok) >= 3}
    if tokens and len(products) > 1:
        def _score(product):
            name_tokens = set(re.findall(r"[a-z0-9]+", product.name.lower()))
            return len(tokens & name_tokens)

        products.sort(key=_score, reverse=True)

    lines = []
    for product in products:
        dimensions = " x ".join(
            str(value)
            for value in (
                product.width_cm,
                product.height_cm,
                product.depth_cm,
            )
            if value is not None
        )
        variants = ", ".join(
            variant.name
            for variant in product.variants.all()
            if variant.is_active and variant.stock_quantity > 0
        )
        lines.append(
            f"{product.name} | SKU: {product.sku} | Category: {product.category.name} "
            f"| Price: INR {product.price} "
            f"| Material: {product.material or 'N/A'} "
            f"| Dimensions cm (W x H x D): {dimensions or 'Not listed'} "
            f"| Variants: {variants or 'Standard'} "
            f"| Details: {product.description[:180]}"
        )
    return {
        "product_context": "\n".join(lines),
        "suggested_products": [
            _serialize_suggested_product(product) for product in products[:6]
        ],
    }


def _generate_answer(state):
    if not state.get("allowed"):
        return {
            "answer": (
                "I can only help with furniture, home furnishing, interior design, "
                "product dimensions, materials, care, and shopping questions."
            )
        }

    if state.get("action_intent") == "order_confirmation":
        return {
            "answer": (
                "HUMAN APPROVAL REQUIRED\n"
                "I cannot place orders, take payments, or cancel orders automatically.\n"
                "Please review the item below before adding it to your bag, "
                "then complete checkout and confirm your delivery details manually."
            )
        }

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return {
            "answer": (
                "The AI service is not configured yet. Add GEMINI_API_KEY to the "
                "server .env file, restart Django, and try again."
            )
        }

    model = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        google_api_key=api_key,
        max_retries=2,
        timeout=60,
    )
    system_prompt = (
        "You are Furno's premium furniture shopping designer. "
        "Answer only furniture, room layout, interior design, material, care, "
        "dimension, assembly, catalog, and uploaded-document questions. "
        "Lead with one warm, direct recommendation. Then show 2 or 3 genuinely "
        "similar catalog alternatives from the supplied context, ranked by the "
        "user's constraints. Never invent products, prices, dimensions, or stock. "
        "Do not mention stock quantities or remaining units. "
        "Do not mention availability or stock status. "
        "Do not invent an order, payment, or booking; only recommend and link products. "
        "Never present a variant or repeated catalog row as a separate alternative "
        "unless it is clearly a distinct product in the supplied context. If fewer "
        "than two distinct alternatives exist, omit the Similar options section. "
        "Use this exact clean structure and do not use Markdown symbols:\n"
        "BEST MATCH\n"
        "Product Name - short reason it suits the request\n"
        "Price: INR amount\n"
        "Material: material | Dimensions: width x height x depth cm\n"
        "DESIGNER TIP\n"
        "One concise, useful styling or measurement tip.\n"
        "Keep the response under 100 words. Do not repeat the same generic advice."
    )
    prompt = (
        f"{system_prompt}\n\nCatalog context:\n"
        f"{state.get('product_context', 'No catalog matches.')}\n\n"
        f"Uploaded document context:\n"
        f"{state.get('document_text', 'None')[:30000]}\n\n"
        f"User question:\n{state.get('question', 'Describe this furniture')}"
    )

    content = [{"type": "text", "text": prompt}]
    image_bytes = state.get("image_bytes")
    if image_bytes:
        import base64

        mime = state.get("image_mime", "image/jpeg")
        content.append(
            {
                "type": "image_url",
                "image_url": f"data:{mime};base64,{base64.b64encode(image_bytes).decode()}",
            }
        )

    try:
        response = model.invoke([HumanMessage(content=content)])
        if isinstance(response.content, list):
            answer = "\n".join(
                part.get("text", "")
                for part in response.content
                if isinstance(part, dict)
            )
        else:
            answer = str(response.content)
        return {"answer": answer.strip()}
    except Exception as exc:
        logger.exception("Gemini furniture assistant request failed")
        context_lines = state.get("product_context", "")
        if context_lines:
            first_line = context_lines.split("\n", 1)[0]
            parts = [part.strip() for part in first_line.split(" | ")]
            name = parts[0] if parts else "A catalog furniture piece"
            price = next(
                (part.split(": ", 1)[1] for part in parts if part.startswith("Price:")),
                "Not listed",
            )
            material = next(
                (part.split(": ", 1)[1] for part in parts if part.startswith("Material:")),
                "Not listed",
            )
            dimensions = next(
                (part.split(": ", 1)[1] for part in parts if part.startswith("Dimensions")),
                "Not listed",
            )
            return {
                "answer": (
                    "BEST MATCH\n"
                    f"{name} - A strong catalog option for your request.\n"
                    f"Price: {price}\n"
                    f"Material: {material} | Dimensions: {dimensions}\n\n"
                    "DESIGNER TIP\n"
                    "Measure your space first and leave comfortable clearance around the furniture."
                )
            }
        return {
            "answer": (
                "I could not generate a recommendation right now. "
                "Please retry your furniture question."
            )
        }


def build_graph():
    graph = StateGraph(AgentState)

    def classify(state):
        return {"allowed": _is_furniture_request(state)}

    graph.add_node("classify", classify)
    graph.add_node("retrieve", _retrieve_products)
    graph.add_node("hitl_check", _hitl_check)
    graph.add_node("generate", _generate_answer)
    graph.set_entry_point("classify")
    graph.add_edge("classify", "retrieve")
    graph.add_edge("retrieve", "hitl_check")
    graph.add_edge("hitl_check", "generate")
    graph.add_edge("generate", END)
    return graph.compile()


AGENT_GRAPH = build_graph()


def extract_pdf_text(upload):
    upload.seek(0)
    reader = PdfReader(upload)
    text = []
    for page in reader.pages[:20]:
        text.append(page.extract_text() or "")
    return "\n".join(text).strip()[:30000]


def extract_text_document(upload):
    upload.seek(0)
    data = upload.read()
    return data.decode("utf-8", errors="replace").strip()[:30000]


def run_furniture_agent(question, image=None, document_text=""):
    state = {
        "question": question or ("Describe this furniture" if image else ""),
        "document_text": document_text,
    }
    if image:
        image.seek(0)
        state["image_bytes"] = image.read()
        state["image_mime"] = getattr(image, "content_type", "") or "image/jpeg"
    return AGENT_GRAPH.invoke(state)


def prepare_stream_state(question, document_text=""):
    state = {
        "question": question or "Recommend a suitable furniture piece",
        "document_text": document_text,
    }
    allowed = _is_furniture_request(state)
    state["allowed"] = allowed
    if allowed:
        state.update(_retrieve_products(state))
        state.update(_hitl_check(state))
    else:
        state.update(
            {
                "action_intent": None,
                "requested_quantity": 1,
                "requires_approval": False,
                "approval_reason": "",
            }
        )
    return state


def _action_payload_for_product(product_dict, quantity, reason):
    return {
        "product_id": product_dict["id"],
        "product_name": product_dict["name"],
        "slug": product_dict["slug"],
        "category": product_dict["category"],
        "price": product_dict["price"],
        "stock_quantity": product_dict.get("stock_quantity", 0),
        "variants": product_dict.get("variants", []),
        "summary": (
            f"Add {quantity} × {product_dict['name']} to your bag. "
            "No order or payment will be placed."
        ),
        "reason": reason,
    }


def create_pending_action_for_product(
    conversation,
    user,
    product,
    variant=None,
    quantity=1,
    reason="",
):
    if quantity < 1:
        raise ValidationError({"quantity": "Quantity must be at least 1."})
    if not product.is_active:
        raise ValidationError({"product_id": "This product is not available."})
    if variant is not None:
        if variant.product_id != product.pk or not variant.is_active:
            raise ValidationError({"variant_id": "Variant is not available for this product."})

    serialized = _serialize_suggested_product(product)
    max_stock = variant.stock_quantity if variant is not None else product.stock_quantity
    clamped_qty = min(quantity, max_stock) if max_stock > 0 else quantity
    final_reason = reason or "Review the product, finish, and quantity before adding it to your bag."
    payload = _action_payload_for_product(serialized, clamped_qty, final_reason)
    if variant is not None:
        payload["variant_name"] = variant.name
        payload["unit_price"] = str(product.price + variant.price_adjustment)
    else:
        payload["unit_price"] = str(product.price)

    return AgentAction.objects.create(
        conversation=conversation,
        user=user if (user and user.is_authenticated) else None,
        action_type=AgentAction.ActionType.ADD_TO_CART,
        status=AgentAction.Status.PENDING,
        product=product,
        variant=variant,
        quantity=clamped_qty,
        reason=final_reason[:255],
        payload=payload,
    )


def build_pending_actions(conversation, user, state):
    if not state.get("requires_approval"):
        return []
    if state.get("action_intent") not in ("add_to_cart", "order_confirmation"):
        return []
    suggested = state.get("suggested_products") or []
    if not suggested:
        return []
    top = suggested[0]
    product = (
        Product.objects.filter(pk=top["id"], is_active=True)
        .select_related("category")
        .prefetch_related("variants")
        .first()
    )
    if product is None:
        return []
    quantity = max(1, int(state.get("requested_quantity") or 1))
    action = create_pending_action_for_product(
        conversation=conversation,
        user=user,
        product=product,
        quantity=quantity,
        reason=state.get("approval_reason", ""),
    )
    return [action]


def _check_action_access(action, user, session_id=None, require_auth=False):
    is_auth = bool(user and user.is_authenticated)
    if require_auth and not is_auth:
        raise PermissionDenied("Authentication is required to approve this action.")

    owner_id = action.user_id or action.conversation.user_id
    if owner_id is not None:
        if not is_auth or user.pk != owner_id:
            raise PermissionDenied("You do not have permission to act on this request.")
        return

    # Anonymous conversation: require matching session_id to prevent ID enumeration.
    if session_id is None or str(session_id) != str(action.conversation.session_id):
        raise PermissionDenied("Matching session_id is required for this action.")


@transaction.atomic
def approve_agent_action(action, user, session_id=None, quantity=None, variant_id=None, variant_provided=False):
    action = (
        AgentAction.objects.select_for_update(of=("self",))
        .select_related("conversation", "product", "variant")
        .get(pk=action.pk)
    )
    _check_action_access(action, user, session_id=session_id, require_auth=True)

    if action.status != AgentAction.Status.PENDING:
        raise ValidationError({"status": f"Action has already been {action.status}."})

    product = Product.objects.select_for_update().filter(pk=action.product_id, is_active=True).first()
    if product is None:
        raise ValidationError({"product": "This product is no longer available."})

    variant = action.variant
    if variant_provided:
        if variant_id is None:
            variant = None
        else:
            variant = (
                ProductVariant.objects.select_for_update()
                .filter(pk=variant_id, product=product, is_active=True)
                .first()
            )
            if variant is None:
                raise ValidationError({"variant_id": "Selected variant is not available."})
    elif variant is not None:
        variant = ProductVariant.objects.select_for_update().filter(pk=variant.pk, product=product, is_active=True).first()
        if variant is None:
            raise ValidationError({"variant_id": "Selected variant is no longer available."})

    final_qty = action.quantity if quantity is None else int(quantity)
    cart_item = cart_services.add_item(user, product, final_qty, variant=variant)

    unit_price = product.price + (variant.price_adjustment if variant else Decimal("0"))
    payload = dict(action.payload or {})
    payload["unit_price"] = str(unit_price)
    payload["variant_name"] = variant.name if variant else None
    payload["total_price"] = str(unit_price * final_qty)
    payload["summary"] = (
        f"Added {final_qty} × {product.name}"
        f"{f' ({variant.name})' if variant else ''} to your bag."
    )

    action.variant = variant
    action.quantity = final_qty
    action.user = user
    action.status = AgentAction.Status.APPROVED
    action.payload = payload
    action.decided_at = timezone.now()
    action.save(update_fields=["variant", "quantity", "user", "status", "payload", "decided_at"])

    if action.conversation.user_id is None:
        action.conversation.user = user
        action.conversation.save(update_fields=["user", "updated_at"])

    AgentMessage.objects.create(
        conversation=action.conversation,
        role=AgentMessage.Role.ASSISTANT,
        content=f"Approved by you: {payload['summary']}",
    )
    return action, cart_item


@transaction.atomic
def reject_agent_action(action, user=None, session_id=None, note=""):
    action = (
        AgentAction.objects.select_for_update(of=("self",))
        .select_related("conversation", "product")
        .get(pk=action.pk)
    )
    _check_action_access(action, user, session_id=session_id, require_auth=False)

    if action.status != AgentAction.Status.PENDING:
        raise ValidationError({"status": f"Action has already been {action.status}."})

    action.status = AgentAction.Status.REJECTED
    action.decision_note = (note or "").strip()[:255]
    action.decided_at = timezone.now()
    if user and user.is_authenticated and action.user_id is None:
        action.user = user
    action.save(update_fields=["status", "decision_note", "decided_at", "user"])

    product_name = action.product.name if action.product else "the item"
    AgentMessage.objects.create(
        conversation=action.conversation,
        role=AgentMessage.Role.ASSISTANT,
        content=f"Cancelled as requested: {product_name} was not added to your bag.",
    )
    return action


def stream_furniture_agent(question, state=None):
    state = state if state is not None else prepare_stream_state(question)
    if not state.get("allowed"):
        yield "I can only help with furniture, room design, materials, dimensions, care, and catalog questions."
        return

    if state.get("action_intent") == "order_confirmation":
        yield (
            "HUMAN APPROVAL REQUIRED\n"
            "I cannot place orders, take payments, or cancel orders automatically.\n"
            "Please review the item below before adding it to your bag, "
            "then complete checkout and confirm your delivery details manually."
        )
        return

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        yield "The furniture assistant is not configured yet. Please add GEMINI_API_KEY to the server environment."
        return

    model = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        google_api_key=api_key,
        max_retries=2,
        timeout=60,
    )
    prompt = (
        "You are Furno's premium furniture shopping designer. "
        "Respond only with furniture and interior advice. "
        "Use this exact clean structure and do not use Markdown symbols:\n"
        "BEST MATCH\n"
        "Product Name - one warm sentence explaining why it fits.\n"
        "Price: INR amount\n"
        "Material: material | Dimensions: width x height x depth cm\n"
        "DESIGNER TIP\n"
        "One concise, highly useful tip.\n"
        "Keep it under 100 words. Never mention stock or availability. "
        "Never invent product, price, material, or dimension values.\n\n"
        f"Catalog context:\n{state.get('product_context', 'No catalog matches.')}\n\n"
        f"User question:\n{question}"
    )
    content = [{"type": "text", "text": prompt}]
    try:
        for chunk in model.stream([HumanMessage(content=content)]):
            chunk_content = getattr(chunk, "content", "")
            if isinstance(chunk_content, list):
                text = "".join(
                    part.get("text", "")
                    for part in chunk_content
                    if isinstance(part, dict)
                )
            else:
                text = str(chunk_content)
            if text:
                yield text
    except Exception:
        logger.exception("Gemini streaming request failed")
        context_lines = state.get("product_context", "")
        if context_lines:
            first_line = context_lines.split("\n", 1)[0]
            parts = [part.strip() for part in first_line.split(" | ")]
            name = parts[0] if parts else "A catalog furniture piece"
            price = next(
                (part.split(": ", 1)[1] for part in parts if part.startswith("Price:")),
                "Not listed",
            )
            yield (
                "BEST MATCH\n"
                f"{name} - A strong catalog option for your request.\n"
                f"Price: {price}\n\n"
                "DESIGNER TIP\n"
                "Measure your space first and leave comfortable clearance around the furniture."
            )
        else:
            yield "Please retry your furniture question."
