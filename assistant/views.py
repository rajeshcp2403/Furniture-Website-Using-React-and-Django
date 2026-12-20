import os
import uuid
import json
import logging

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404

from catalog.models import Product, ProductVariant
from .models import AgentAction, AgentConversation, AgentDocument, AgentMessage
from .serializers import (
    AgentActionApproveSerializer,
    AgentActionCreateSerializer,
    AgentActionRejectSerializer,
    AgentActionSerializer,
    AgentChatSerializer,
)
from .services import (
    approve_agent_action,
    build_pending_actions,
    create_pending_action_for_product,
    extract_pdf_text,
    extract_text_document,
    prepare_stream_state,
    reject_agent_action,
    run_furniture_agent,
    stream_furniture_agent,
)


logger = logging.getLogger(__name__)


class AgentMessageThrottle(UserRateThrottle):
    rate = "30/minute"


class AgentDocumentThrottle(UserRateThrottle):
    rate = "10/minute"


class AgentChatView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AgentMessageThrottle, AnonRateThrottle]

    def post(self, request):
        serializer = AgentChatSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        image = data.get("image")
        document = data.get("document")
        document_text = ""
        uploaded_document = None

        if document:
            if document.size > 10 * 1024 * 1024:
                return Response(
                    {"detail": "Documents must be 10 MB or smaller."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            name = document.name.lower()
            if name.endswith(".pdf"):
                try:
                    document_text = extract_pdf_text(document)
                except Exception:
                    return Response(
                        {"detail": "The PDF could not be read."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            elif name.endswith(".txt"):
                document_text = extract_text_document(document)
            else:
                return Response(
                    {"detail": "Upload a PDF or TXT document."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            document.seek(0)
            uploaded_document = AgentDocument.objects.create(
                user=request.user if request.user.is_authenticated else None,
                title=document.name,
                file=document,
                extracted_text=document_text,
            )

        if image and image.size > 8 * 1024 * 1024:
            return Response(
                {"detail": "Images must be 8 MB or smaller."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        session_id = data.get("session_id") or uuid.uuid4()
        conversation, _ = AgentConversation.objects.get_or_create(
            session_id=session_id,
            defaults={
                "user": request.user if request.user.is_authenticated else None,
            },
        )

        question = data.get("question", "").strip()
        AgentMessage.objects.create(
            conversation=conversation,
            role=AgentMessage.Role.USER,
            content=question or ("Describe this furniture" if image else ""),
            image=image if image else None,
        )

        pending_actions = []
        requires_approval = False
        try:
            result = run_furniture_agent(
                question=question,
                image=image,
                document_text=document_text,
            )
            answer = result.get("answer", "I could not answer that request.")
            suggested_products = result.get("suggested_products", [])
            pending_actions = build_pending_actions(
                conversation=conversation,
                user=request.user,
                state=result,
            )
            requires_approval = bool(pending_actions) or bool(
                result.get("requires_approval")
            )
        except Exception:
            logger.exception("Assistant chat request failed")
            answer = "The assistant is temporarily unavailable. Please try again."
            suggested_products = []

        AgentMessage.objects.create(
            conversation=conversation,
            role=AgentMessage.Role.ASSISTANT,
            content=answer,
        )
        conversation.title = question[:200] or "Furniture assistant"
        conversation.save(update_fields=["title", "updated_at"])

        return Response(
            {
                "session_id": str(conversation.session_id),
                "answer": answer,
                "document_id": uploaded_document.id if uploaded_document else None,
                "suggested_products": suggested_products,
                "requires_approval": requires_approval,
                "pending_actions": AgentActionSerializer(
                    pending_actions, many=True
                ).data,
            }
        )


class AgentStreamView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AgentMessageThrottle, AnonRateThrottle]

    def post(self, request):
        serializer = AgentChatSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        question = data.get("question", "").strip()
        session_id = data.get("session_id") or uuid.uuid4()
        conversation, _ = AgentConversation.objects.get_or_create(
            session_id=session_id,
            defaults={
                "user": request.user if request.user.is_authenticated else None,
            },
        )
        AgentMessage.objects.create(
            conversation=conversation,
            role=AgentMessage.Role.USER,
            content=question,
        )
        state = prepare_stream_state(question)
        suggested_products = state.get("suggested_products", [])
        pending_actions = build_pending_actions(
            conversation=conversation,
            user=request.user,
            state=state,
        )
        serialized_actions = AgentActionSerializer(pending_actions, many=True).data
        requires_approval = bool(pending_actions) or bool(
            state.get("requires_approval")
        )

        def event_stream():
            answer_parts = []
            for chunk in stream_furniture_agent(question, state=state):
                answer_parts.append(chunk)
                yield f"data: {json.dumps({'type': 'delta', 'text': chunk}, ensure_ascii=False)}\n\n"
            answer = "".join(answer_parts)
            AgentMessage.objects.create(
                conversation=conversation,
                role=AgentMessage.Role.ASSISTANT,
                content=answer,
            )
            conversation.title = question[:200] or "Furniture assistant"
            conversation.save(update_fields=["title", "updated_at"])
            yield (
                "data: "
                + json.dumps(
                    {
                        "type": "done",
                        "suggested_products": suggested_products,
                        "requires_approval": requires_approval,
                        "pending_actions": serialized_actions,
                        "session_id": str(session_id),
                    },
                    ensure_ascii=False,
                )
                + "\n\n"
            )

        response = StreamingHttpResponse(
            event_stream(),
            content_type="text/event-stream",
        )
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response


class AgentActionCreateView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AgentMessageThrottle, AnonRateThrottle]

    def post(self, request):
        serializer = AgentActionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        session_id = data.get("session_id") or uuid.uuid4()
        conversation, _ = AgentConversation.objects.get_or_create(
            session_id=session_id,
            defaults={
                "user": request.user if request.user.is_authenticated else None,
            },
        )
        if (
            conversation.user_id is not None
            and (not request.user.is_authenticated or conversation.user_id != request.user.pk)
        ):
            return Response(
                {"detail": "You do not have permission to use this conversation."},
                status=status.HTTP_403_FORBIDDEN,
            )

        product = get_object_or_404(
            Product.objects.select_related("category").prefetch_related("variants"),
            pk=data["product_id"],
            is_active=True,
        )
        variant = None
        if data.get("variant_id") is not None:
            variant = get_object_or_404(
                ProductVariant,
                pk=data["variant_id"],
                product=product,
                is_active=True,
            )

        action = create_pending_action_for_product(
            conversation=conversation,
            user=request.user,
            product=product,
            variant=variant,
            quantity=data.get("quantity", 1),
            reason=data.get("reason", ""),
        )
        return Response(
            {
                "session_id": str(conversation.session_id),
                "action": AgentActionSerializer(action).data,
            },
            status=status.HTTP_201_CREATED,
        )


class AgentActionApproveView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [AgentMessageThrottle]

    def post(self, request, pk):
        serializer = AgentActionApproveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        action = get_object_or_404(AgentAction, pk=pk)
        action, cart_item = approve_agent_action(
            action=action,
            user=request.user,
            session_id=data.get("session_id"),
            quantity=data.get("quantity"),
            variant_id=data.get("variant_id"),
            variant_provided="variant_id" in data,
        )
        return Response(
            {
                "action": AgentActionSerializer(action).data,
                "cart_item": {
                    "id": cart_item.id,
                    "product": cart_item.product_id,
                    "variant": cart_item.variant_id,
                    "quantity": cart_item.quantity,
                },
            }
        )


class AgentActionRejectView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AgentMessageThrottle, AnonRateThrottle]

    def post(self, request, pk):
        serializer = AgentActionRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        action = get_object_or_404(AgentAction, pk=pk)
        action = reject_agent_action(
            action=action,
            user=request.user,
            session_id=data.get("session_id"),
            note=data.get("note", ""),
        )
        return Response({"action": AgentActionSerializer(action).data})
