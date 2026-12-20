from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from unittest.mock import patch

from .models import OtpChallenge


class OTPAuthenticationTests(APITestCase):
    @patch("accounts.otp.secrets.randbelow", return_value=123456)
    def test_registration_requires_otp_verification(self, _randbelow):
        response = self.client.post(
            "/api/auth/register/",
            {
                "email": "otp@example.com",
                "password": "StrongPass123!",
                "confirm_password": "StrongPass123!",
                "phone": "1234567890",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertFalse(
            get_user_model().objects.filter(email="otp@example.com").exists()
        )
        verify = self.client.post(
            "/api/auth/login/verify/",
            {
                "email": "otp@example.com",
                "purpose": OtpChallenge.Purpose.REGISTRATION,
                "otp": "123456",
            },
            format="json",
        )
        self.assertEqual(verify.status_code, 200)
        self.assertTrue(verify.data["registered"])
        self.assertEqual(verify.data["email"], "otp@example.com")
        self.assertNotIn("access", verify.data)
        user = get_user_model().objects.get(email="otp@example.com")
        user.refresh_from_db()
        self.assertTrue(user.email_verified)

    def test_login_returns_jwt_without_otp(self):
        user = get_user_model().objects.create_user(
            email="login@example.com",
            password="StrongPass123!",
        )
        user.email_verified = True
        user.save(update_fields=["email_verified"])

        response = self.client.post(
            "/api/auth/login/",
            {"email": user.email, "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    @patch("accounts.otp.send_mail", return_value=1)
    @patch("accounts.otp.secrets.randbelow", return_value=222222)
    def test_registration_resend_otp(self, _randbelow, _send_mail):
        response = self.client.post(
            "/api/auth/register/",
            {
                "email": "resend@example.com",
                "password": "StrongPass123!",
                "confirm_password": "StrongPass123!",
                "phone": "1234567890",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        resend = self.client.post(
            "/api/auth/login/resend/",
            {"email": "resend@example.com", "purpose": OtpChallenge.Purpose.REGISTRATION},
            format="json",
        )
        self.assertEqual(resend.status_code, 200)
        self.assertEqual(resend.data["email"], "resend@example.com")

    @patch("accounts.otp.send_mail", return_value=1)
    @patch("accounts.otp.secrets.randbelow", return_value=654321)
    def test_password_reset_flow(self, _randbelow, _send_mail):
        user = get_user_model().objects.create_user(
            email="reset@example.com",
            password="OldStrongPass123!",
        )
        user.email_verified = True
        user.save(update_fields=["email_verified"])

        forgot = self.client.post(
            "/api/auth/login/forgot/",
            {"email": user.email},
            format="json",
        )
        self.assertEqual(forgot.status_code, 200)

        verify = self.client.post(
            "/api/auth/login/verify/",
            {
                "email": user.email,
                "purpose": OtpChallenge.Purpose.PASSWORD_RESET,
                "otp": "654321",
            },
            format="json",
        )
        self.assertEqual(verify.status_code, 200)
        self.assertTrue(verify.data["password_reset_verified"])

        reset = self.client.post(
            "/api/auth/login/reset/",
            {
                "email": user.email,
                "password": "NewStrongPass123!",
                "confirm_password": "NewStrongPass123!",
            },
            format="json",
        )
        self.assertEqual(reset.status_code, 200)

        login = self.client.post(
            "/api/auth/login/",
            {"email": user.email, "password": "NewStrongPass123!"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.assertIn("access", login.data)
