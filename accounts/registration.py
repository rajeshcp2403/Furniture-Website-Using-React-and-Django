import hashlib

from django.contrib.auth.password_validation import validate_password

from .models import User


def password_digest(password):
    from django.contrib.auth.hashers import make_password

    return make_password(password)


def validate_registration_password(password, confirm_password, email):
    if password != confirm_password:
        raise ValueError("Passwords do not match.")
    validate_password(password, User(email=email))
