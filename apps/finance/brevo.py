"""Sends Django email through Brevo's web API.

Render's free plan blocks the normal mail (SMTP) ports, so mail goes over HTTPS instead.
"""

import requests
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

URL = "https://api.brevo.com/v3/smtp/email"


class BrevoBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages:
            payload = {
                "sender": {"name": settings.EMAIL_FROM_NAME, "email": message.from_email},
                "to": [{"email": address} for address in message.to],
                "subject": message.subject,
                "textContent": message.body,
            }
            try:
                response = requests.post(
                    URL, json=payload, headers={"api-key": settings.BREVO_API_KEY}, timeout=15
                )
                if not response.ok:
                    raise RuntimeError(f"Brevo refused the email ({response.status_code}): {response.text[:200]}")
            except Exception:
                if not self.fail_silently:
                    raise
                continue
            sent += 1
        return sent
