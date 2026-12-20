from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Payment
from .serializers import (
    CompletePaymentSerializer,
    InitiatePaymentSerializer,
    PaymentSerializer,
    RefundPaymentSerializer,
)
from .services import (
    initiate_payment,
    complete_payment,
    fail_payment,
    refund_payment,
)


class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = PaymentSerializer

    def get_queryset(self):
        if self.request.user.is_staff:
            return (
                Payment.objects.all()
                .select_related("order")
                .order_by("-created_at")
            )
        return (
            Payment.objects.filter(order__user=self.request.user)
            .select_related("order")
            .order_by("-created_at")
        )

    @action(detail=False, methods=["post"])
    def initiate(self, request):
        serializer = InitiatePaymentSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        payment = initiate_payment(
            user=request.user,
            order_id=serializer.validated_data["order_id"],
            method=serializer.validated_data["method"],
            provider=serializer.validated_data.get("provider", ""),
        )
        return Response(
            PaymentSerializer(payment).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        if not request.user.is_staff:
            return Response(
                {"detail": "You do not have permission to complete payments."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = CompletePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = complete_payment(
            self.get_object(),
            provider_order_id=serializer.validated_data.get("provider_order_id", ""),
            provider_payment_id=serializer.validated_data.get(
                "provider_payment_id",
                "",
            ),
        )
        return Response(PaymentSerializer(payment).data)

    @action(detail=True, methods=["post"])
    def fail(self, request, pk=None):
        if not request.user.is_staff:
            return Response(
                {"detail": "You do not have permission to update payments."},
                status=status.HTTP_403_FORBIDDEN,
            )
        reason = request.data.get("reason", "")
        payment = fail_payment(self.get_object(), reason)
        return Response(PaymentSerializer(payment).data)

    @action(detail=True, methods=["post"])
    def refund(self, request, pk=None):
        if not request.user.is_staff:
            return Response(
                {"detail": "You do not have permission to refund payments."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = RefundPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = refund_payment(
            self.get_object(),
            serializer.validated_data["amount"],
        )
        return Response(PaymentSerializer(payment).data)
