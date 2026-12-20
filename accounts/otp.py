import hashlib
import secrets
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import OtpChallenge


OTP_LIFETIME_MINUTES = 10
MAX_ATTEMPTS = 5
logger = logging.getLogger(__name__)


def hash_otp(code):
    payload = f"{settings.SECRET_KEY}:{code}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def create_otp_challenge(user, purpose, recipient_email=None):
    code = f"{secrets.randbelow(1_000_000):06d}"
    OtpChallenge.objects.filter(
        user=user,
        recipient_email=recipient_email or "",
        purpose=purpose,
        is_used=False,
    ).update(is_used=True)
    challenge = OtpChallenge.objects.create(
        user=user,
        purpose=purpose,
        recipient_email=recipient_email or getattr(user, "email", ""),
        code_hash=hash_otp(code),
        expires_at=timezone.now() + timedelta(minutes=OTP_LIFETIME_MINUTES),
    )
    recipient = (recipient_email or getattr(user, "email", "")).strip()
    if not recipient:
        raise ValueError("A valid recipient email is required.")
    try:
        send_mail(
            "Your Furniture Store verification code",
            f"Your OTP is {code}. It expires in {OTP_LIFETIME_MINUTES} minutes.",
            getattr(settings, "DEFAULT_FROM_EMAIL", "no-reply@furniture.local"),
            [recipient],
            fail_silently=False,
            html_message=(
                "<div style='font-family:Arial,sans-serif;max-width:520px;"
                "padding:24px;border:1px solid #e5e5e5'>"
                "<h2 style='margin-top:0'>Furno verification</h2>"
                f"<p>Your OTP is:</p>"
                f"<div style='font-size:32px;letter-spacing:8px;"
                f"font-weight:bold'>{code}</div>"
                f"<p>It expires in {OTP_LIFETIME_MINUTES} minutes.</p>"
                "</div>"
            ),
        )
    except Exception as exc:
        logger.exception("OTP email delivery failed for %s", recipient)
        raise
    return challenge, code


def verify_otp(user, purpose, code, recipient_email=None):
    challenge_filter = {
        "purpose": purpose,
        "is_used": False,
    }
    if user is not None:
        challenge_filter["user"] = user
    elif recipient_email:
        challenge_filter["recipient_email__iexact"] = recipient_email
    challenge = (
        OtpChallenge.objects.filter(**challenge_filter)
        .order_by("-created_at")
        .first()
    )
    if challenge is None:
        raise ValueError("No active OTP challenge found.")
    if challenge.expires_at <= timezone.now():
        challenge.is_used = True
        challenge.save(update_fields=["is_used"])
        raise ValueError("OTP has expired.")
    if challenge.attempts >= MAX_ATTEMPTS:
        challenge.is_used = True
        challenge.save(update_fields=["is_used"])
        raise ValueError("Too many invalid attempts.")
    if not secrets.compare_digest(challenge.code_hash, hash_otp(code)):
        challenge.attempts += 1
        challenge.save(update_fields=["attempts"])
        remaining = MAX_ATTEMPTS - challenge.attempts
        raise ValueError(f"Invalid OTP. {remaining} attempt(s) remaining.")

    challenge.is_used = True
    challenge.verified_at = timezone.now()
    challenge.save(update_fields=["is_used", "verified_at"])
    return challenge
