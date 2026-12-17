"""Email delivery rules (pure): retries, and verifying provider webhooks.

Retries back off 1 min → 5 min → 15 min → 1 h → 4 h, then give up. A permanent refusal from the
provider (a bad address, a rejected request) is not retried.

Webhooks follow the Standard Webhooks / Svix scheme used by Resend: the signature is
HMAC-SHA256 over ``"{id}.{timestamp}.{body}"`` with the base64 secret after ``whsec_``. Requests
older or newer than five minutes are refused, so a captured request cannot be replayed later.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

RETRY_DELAYS = (
    timedelta(minutes=1),
    timedelta(minutes=5),
    timedelta(minutes=15),
    timedelta(hours=1),
    timedelta(hours=4),
)
WEBHOOK_TOLERANCE = timedelta(minutes=5)
MAX_WEBHOOK_BYTES = 64 * 1024


def next_attempt(attempts_made: int, now: datetime, *, permanent: bool) -> datetime | None:
    """When to try again after ``attempts_made`` failed attempts; None means give up."""
    if permanent or attempts_made < 1 or attempts_made > len(RETRY_DELAYS):
        return None
    return now + RETRY_DELAYS[attempts_made - 1]


class WebhookVerificationError(ValueError):
    """The webhook is not signed by our provider secret, or is too old to trust."""


@dataclass(frozen=True, slots=True)
class DeliveryEvent:
    provider_event_id: str
    provider_message_id: str | None
    kind: str  # delivered / bounced / complained / other
    occurred_at: datetime | None


_KINDS = {
    "email.delivered": "delivered",
    "email.bounced": "bounced",
    "email.complained": "complained",
}


def _secret_bytes(secret: str) -> bytes:
    raw = secret.strip()
    if raw.startswith("whsec_"):
        raw = raw[len("whsec_") :]
    try:
        return base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as err:
        raise WebhookVerificationError("Webhook secret is not valid base64.") from err


def sign_webhook(secret: str, msg_id: str, timestamp: int, body: bytes) -> str:
    """The ``webhook-signature`` header value for a body (used by tests and local tools)."""
    payload = f"{msg_id}.{timestamp}.".encode() + body
    digest = hmac.new(_secret_bytes(secret), payload, hashlib.sha256).digest()
    return "v1," + base64.b64encode(digest).decode("ascii")


def verify_webhook(
    secret: str,
    headers: dict[str, str],
    body: bytes,
    now: datetime,
) -> None:
    """Raise unless the request is signed with ``secret`` and recent. Header names: lowercase."""
    msg_id = headers.get("svix-id") or headers.get("webhook-id") or ""
    ts_raw = headers.get("svix-timestamp") or headers.get("webhook-timestamp") or ""
    sig_header = headers.get("svix-signature") or headers.get("webhook-signature") or ""
    if not msg_id or not ts_raw or not sig_header:
        raise WebhookVerificationError("Missing webhook signature headers.")
    if len(body) > MAX_WEBHOOK_BYTES:
        raise WebhookVerificationError("Webhook body is too large.")
    try:
        timestamp = int(ts_raw)
    except ValueError as err:
        raise WebhookVerificationError("Invalid webhook timestamp.") from err
    sent = datetime.fromtimestamp(timestamp, tz=UTC)
    if abs(now - sent) > WEBHOOK_TOLERANCE:
        raise WebhookVerificationError("Webhook timestamp is outside the allowed window.")

    expected = sign_webhook(secret, msg_id, timestamp, body).split(",", 1)[1]
    for candidate in sig_header.split():
        version, _, value = candidate.partition(",")
        if version == "v1" and hmac.compare_digest(value, expected):
            return
    raise WebhookVerificationError("Webhook signature does not match.")


def parse_resend_event(msg_id: str, body: bytes) -> DeliveryEvent:
    """Read the parts of a Resend email event we act on. Unknown types become ``other``."""
    try:
        data: Any = json.loads(body)
    except ValueError as err:
        raise WebhookVerificationError("Webhook body is not JSON.") from err
    if not isinstance(data, dict):
        raise WebhookVerificationError("Webhook body is not an object.")
    event_type = str(data.get("type", ""))
    payload = data.get("data") if isinstance(data.get("data"), dict) else {}
    message_id = payload.get("email_id") if isinstance(payload, dict) else None
    occurred: datetime | None = None
    created = data.get("created_at")
    if isinstance(created, str):
        try:
            occurred = datetime.fromisoformat(created.replace("Z", "+00:00"))
        except ValueError:
            occurred = None
    return DeliveryEvent(
        provider_event_id=msg_id[:200],
        provider_message_id=str(message_id)[:200] if message_id else None,
        kind=_KINDS.get(event_type, "other"),
        occurred_at=occurred,
    )
