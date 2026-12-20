from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import viewsets,mixins, permissions
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from django.utils import timezone
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from datetime import timedelta
from .models import User
from .serializers import RegisterSerializer, UserSerializer, LoginSerializer
from .otp import create_otp_challenge, verify_otp
from .models import OtpChallenge, PendingRegistration
from django.conf import settings


class RegisterViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        existing = User.objects.filter(email__iexact=email).first()
        if existing is not None:
            return Response(
                {"email": ["A user with this email already exists."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        password = serializer.validated_data["password"]
        pending, _ = PendingRegistration.objects.update_or_create(
            email=email,
            defaults={
                "password_hash": make_password(password),
                "first_name": serializer.validated_data.get("first_name", ""),
                "last_name": serializer.validated_data.get("last_name", ""),
                "phone": serializer.validated_data.get("phone", ""),
                "expires_at": timezone.now() + timedelta(minutes=15),
            },
        )
        try:
            challenge, code = create_otp_challenge(
                None,
                OtpChallenge.Purpose.REGISTRATION,
                recipient_email=email,
            )
        except Exception:
            pending.delete()
            return Response(
                {"detail": "OTP email could not be sent. Please verify the email address and try again."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        data = {
            "detail": "OTP sent to your email.",
            "email": email,
            "purpose": OtpChallenge.Purpose.REGISTRATION,
            "expires_at": challenge.expires_at,
        }
        if settings.DEBUG and settings.EMAIL_BACKEND.endswith("console.EmailBackend"):
            data["dev_otp"] = code
        return Response(data, status=status.HTTP_201_CREATED)

class LoginViewSet(viewsets.GenericViewSet):
    serializer_class = LoginSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        refresh = RefreshToken.for_user(user)
        return Response({
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "user": UserSerializer(user).data,
        })

    @action(detail=False, methods=["post"], url_path="verify")
    def verify(self, request):
        email = request.data.get("email")
        code = str(request.data.get("otp", request.data.get("code", ""))).strip()
        purpose = request.data.get("purpose")
        if purpose not in (
            OtpChallenge.Purpose.REGISTRATION,
            OtpChallenge.Purpose.LOGIN,
            OtpChallenge.Purpose.PASSWORD_RESET,
        ):
            return Response(
                {"detail": "Invalid OTP purpose."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = User.objects.filter(email__iexact=email).first()
        if purpose == OtpChallenge.Purpose.REGISTRATION:
            pending = PendingRegistration.objects.filter(email__iexact=email).first()
            if pending is None or pending.expires_at <= timezone.now():
                return Response(
                    {"detail": "Registration request expired. Please register again."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if purpose != OtpChallenge.Purpose.REGISTRATION and user is None:
            return Response(
                {"detail": "Invalid email or OTP."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            verify_otp(user, purpose, code, recipient_email=email)
        except ValueError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if purpose == OtpChallenge.Purpose.REGISTRATION:
            pending = PendingRegistration.objects.filter(email__iexact=email).first()
            if pending is None:
                return Response(
                    {"detail": "Registration request no longer exists."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user = User.objects.create(
                email=pending.email,
                password=pending.password_hash,
                first_name=pending.first_name,
                last_name=pending.last_name,
                phone=pending.phone,
                email_verified=True,
            )
            pending.delete()
            return Response({
                "detail": "Registration complete. Please sign in.",
                "registered": True,
                "email": user.email,
            })
        if purpose == OtpChallenge.Purpose.PASSWORD_RESET:
            return Response({
                "detail": "OTP verified. Enter your new password.",
                "password_reset_verified": True,
                "email": user.email,
            })
        refresh = RefreshToken.for_user(user)
        return Response({
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "user": UserSerializer(user).data,
        })

    @action(detail=False, methods=["post"], url_path="forgot")
    def forgot_password(self, request):
        email = str(request.data.get("email", "")).strip()
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            return Response(
                {"detail": "If the account exists, a reset OTP has been sent."},
                status=status.HTTP_200_OK,
            )
        try:
            challenge, code = create_otp_challenge(
                user,
                OtpChallenge.Purpose.PASSWORD_RESET,
                recipient_email=email,
            )
        except Exception:
            return Response(
                {"detail": "Password reset OTP could not be sent."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        data = {
            "detail": "Password reset OTP sent to your email.",
            "email": user.email,
            "purpose": OtpChallenge.Purpose.PASSWORD_RESET,
            "expires_at": challenge.expires_at,
        }
        if settings.DEBUG and settings.EMAIL_BACKEND.endswith("console.EmailBackend"):
            data["dev_otp"] = code
        return Response(data)

    @action(detail=False, methods=["post"], url_path="reset")
    def reset_password(self, request):
        email = str(request.data.get("email", "")).strip()
        password = request.data.get("password", "")
        confirm_password = request.data.get("confirm_password", "")
        if password != confirm_password:
            return Response(
                {"confirm_password": ["Passwords do not match."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            return Response(
                {"detail": "Account not found."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        reset_challenge = OtpChallenge.objects.filter(
            user=user,
            purpose=OtpChallenge.Purpose.PASSWORD_RESET,
            verified_at__isnull=False,
        ).order_by("-verified_at").first()
        if reset_challenge is None or reset_challenge.verified_at < timezone.now() - timedelta(minutes=15):
            return Response(
                {"detail": "Password reset OTP has expired. Request a new one."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            validate_password(password, user)
        except Exception as exc:
            return Response(
                {"password": list(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.set_password(password)
        user.save(update_fields=["password"])
        OtpChallenge.objects.filter(
            user=user,
            purpose=OtpChallenge.Purpose.PASSWORD_RESET,
            verified_at__isnull=False,
        ).delete()
        return Response({"detail": "Password updated successfully. Please sign in."})

    @action(detail=False, methods=["post"], url_path="resend")
    def resend(self, request):
        email = request.data.get("email")
        purpose = request.data.get("purpose")
        if purpose not in (
            OtpChallenge.Purpose.REGISTRATION,
            OtpChallenge.Purpose.LOGIN,
            OtpChallenge.Purpose.PASSWORD_RESET,
        ):
            return Response(
                {"detail": "Invalid OTP purpose."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = User.objects.filter(email__iexact=email).first()
        if purpose == OtpChallenge.Purpose.REGISTRATION:
            pending = PendingRegistration.objects.filter(email__iexact=email).first()
            if pending is None:
                return Response(
                    {"detail": "Registration request no longer exists."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if purpose != OtpChallenge.Purpose.REGISTRATION and user is None:
            return Response(
                {"detail": "If the account exists, an OTP will be sent."},
                status=status.HTTP_200_OK,
            )
        try:
            challenge, code = create_otp_challenge(
                user,
                purpose,
                recipient_email=email,
            )
        except Exception:
            return Response(
                {"detail": "OTP email could not be sent. Please try again."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        data = {
            "detail": "OTP sent to your email.",
            "email": user.email if user is not None else email,
            "purpose": purpose,
            "expires_at": challenge.expires_at,
        }
        if settings.DEBUG and settings.EMAIL_BACKEND.endswith("console.EmailBackend"):
            data["dev_otp"] = code
        return Response(data)

class UserViewSet(viewsets.GenericViewSet):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=False, methods=["get", "patch"])
    def me(self, request):
        if request.method == "PATCH":
            serializer = self.get_serializer(request.user, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        return Response(self.get_serializer(request.user).data)