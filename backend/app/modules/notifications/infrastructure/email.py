"""Email senders.

* ``ResendEmailSender`` — production: the Resend HTTPS API, with an idempotency key per
  notification so a retried request never sends the same email twice.
* ``LogEmailSender`` — development: records that an email would be sent (recipient domain and
  subject only — never the body, which may hold an invitation link).
* ``RecordingEmailSender`` — tests: keeps the emails in memory.
"""

from __future__ import annotations

import logging
import uuid

import httpx2
from pydantic import SecretStr

from app.modules.notifications.application.ports import (
    EmailSenderPort,
    EmailSendError,
    OutgoingEmail,
)

logger = logging.getLogger("app.notifications.email")

RESEND_URL = "https://api.resend.com/emails"


class ResendEmailSender(EmailSenderPort):
    name = "resend"

    def __init__(
        self,
        api_key: SecretStr,
        from_address: str,
        *,
        reply_to: str | None = None,
        timeout_seconds: float = 15.0,
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._from = from_address
        self._reply_to = reply_to
        self._timeout = timeout_seconds
        self._transport = transport

    async def send(self, email: OutgoingEmail) -> str:
        body: dict[str, object] = {
            "from": self._from,
            "to": [email.to],
            "subject": email.subject,
            "text": email.text,
            "html": email.html,
        }
        if self._reply_to:
            body["reply_to"] = self._reply_to
        try:
            async with httpx2.AsyncClient(
                timeout=self._timeout, transport=self._transport
            ) as client:
                response = await client.post(
                    RESEND_URL,
                    json=body,
                    headers={
                        "Authorization": f"Bearer {self._api_key.get_secret_value()}",
                        "Idempotency-Key": email.idempotency_key,
                    },
                )
        except (httpx2.HTTPError, OSError) as err:
            raise EmailSendError("Email provider unreachable.", permanent=False) from err

        if response.status_code in (200, 201):
            data = response.json()
            message_id = data.get("id") if isinstance(data, dict) else None
            if not isinstance(message_id, str) or not message_id:
                raise EmailSendError("Email provider returned no id.", permanent=False)
            return message_id
        detail = ""
        try:
            parsed = response.json()
            if isinstance(parsed, dict):
                detail = str(parsed.get("message") or parsed.get("name") or "")[:200]
        except ValueError:
            detail = ""
        permanent = response.status_code in (400, 403, 404, 422)
        raise EmailSendError(
            f"Email provider refused ({response.status_code}){': ' + detail if detail else ''}",
            permanent=permanent,
        )


class LogEmailSender(EmailSenderPort):
    name = "log"

    async def send(self, email: OutgoingEmail) -> str:
        domain = email.to.rsplit("@", 1)[-1]
        logger.info("email (not sent — log provider) to *@%s: %s", domain, email.subject)
        return f"log-{uuid.uuid4()}"


class RecordingEmailSender(EmailSenderPort):
    name = "recording"

    def __init__(self, fail_with: EmailSendError | None = None) -> None:
        self.sent: list[OutgoingEmail] = []
        self.fail_with = fail_with

    async def send(self, email: OutgoingEmail) -> str:
        if self.fail_with is not None:
            raise self.fail_with
        self.sent.append(email)
        return f"rec-{len(self.sent)}-{uuid.uuid4().hex[:8]}"
