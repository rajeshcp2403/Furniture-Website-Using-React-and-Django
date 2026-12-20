from rest_framework import serializers

from .models import AgentAction


class AgentChatSerializer(serializers.Serializer):
    question = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=4000,
        default="",
    )
    image = serializers.ImageField(required=False)
    document = serializers.FileField(required=False)
    session_id = serializers.UUIDField(required=False, allow_null=True)


class AgentActionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentAction
        fields = [
            "id",
            "action_type",
            "status",
            "product",
            "variant",
            "quantity",
            "reason",
            "payload",
            "decision_note",
            "created_at",
            "decided_at",
        ]
        read_only_fields = fields


class AgentActionCreateSerializer(serializers.Serializer):
    session_id = serializers.UUIDField(required=False, allow_null=True)
    product_id = serializers.IntegerField()
    variant_id = serializers.IntegerField(required=False, allow_null=True)
    quantity = serializers.IntegerField(required=False, min_value=1, max_value=20, default=1)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")


class AgentActionApproveSerializer(serializers.Serializer):
    session_id = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.IntegerField(required=False, min_value=1, max_value=20)
    variant_id = serializers.IntegerField(required=False, allow_null=True)


class AgentActionRejectSerializer(serializers.Serializer):
    session_id = serializers.UUIDField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")
