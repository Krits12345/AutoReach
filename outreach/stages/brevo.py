"""Stage 4 - Brevo: send the personalized outreach email.

Docs: https://developers.brevo.com/docs/send-a-transactional-email
    POST https://api.brevo.com/v3/smtp/email
    Header: api-key: <api_key>
    Body:   {sender, to, subject, htmlContent, textContent}

Set ``sandbox=True`` to exercise the full request without delivering anything
(Brevo's ``X-Sib-Sandbox: drop`` header) — handy for a safe live demo.
"""

from __future__ import annotations

from ..config import Settings
from ..http_client import ApiError, HttpClient
from ..models import Prospect
from ..normalize import pick


class BrevoStage:
    name = "Brevo"

    def __init__(self, settings: Settings, http: HttpClient):
        self.settings = settings
        self.http = http

    def send(
        self,
        prospect: Prospect,
        subject: str,
        html_content: str,
        text_content: str,
        sandbox: bool = False,
    ) -> Prospect:
        """Send one email and record the outcome on the prospect."""
        if not prospect.email:
            prospect.error = "no email to send to"
            return prospect

        url = f"{self.settings.brevo_base}/smtp/email"
        headers = {
            "api-key": self.settings.brevo_api_key,
            "Content-Type": "application/json",
            "accept": "application/json",
        }
        if sandbox:
            headers["X-Sib-Sandbox"] = "drop"

        payload = {
            "sender": {
                "name": self.settings.sender_name,
                "email": self.settings.sender_email,
            },
            "to": [{"email": prospect.email, "name": prospect.full_name}],
            "subject": subject,
            "htmlContent": html_content,
            "textContent": text_content,
        }
        if self.settings.reply_to:
            payload["replyTo"] = {"email": self.settings.reply_to}

        try:
            body = self.http.post_json(self.name, url, headers, payload)
        except ApiError as exc:
            prospect.error = str(exc)
            return prospect

        prospect.sent = True
        prospect.message_id = pick(body, "messageId", "messageIds", default="sent")
        return prospect
