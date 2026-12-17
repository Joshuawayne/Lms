"""Parent invitation rules (pure).

After an application is approved and the guardian's relationship to the child is verified, an
administrator invites the parent. The invitation is a single-use link; only its SHA-256 hash is
stored. The parent opens it, sets a password and gets a parent account already linked to the
verified child — no separate approval step.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

INVITE_VALID_DAYS_DEFAULT = 7
INVITE_VALID_DAYS_MAX = 30
PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128
TOKEN_MIN_LENGTH = 32
TOKEN_MAX_LENGTH = 128


class InvitationRuleError(ValueError):
    """An invitation or new password breaks the agreed rules."""


class InvitationState(StrEnum):
    VALID = "valid"
    USED = "used"
    EXPIRED = "expired"
    REVOKED = "revoked"
    INVALID = "invalid"


@dataclass(frozen=True, slots=True)
class InvitationPreview:
    """What the invite page may show before an account exists (no full email, no surnames)."""

    state: InvitationState
    guardian_first_name: str | None
    masked_email: str | None
    children_first_names: tuple[str, ...]
    expires_at: datetime | None


@dataclass(frozen=True, slots=True)
class IssuedInvitation:
    invitation_id: str
    email: str
    expires_at: datetime
    token: str
    email_queued: bool = False


@dataclass(frozen=True, slots=True)
class InvitationStatus:
    invitation_id: str | None
    email: str
    created_at: datetime | None
    expires_at: datetime | None
    accepted_at: datetime | None
    revoked_at: datetime | None
    has_account: bool
    can_invite: bool
    identity_verified: bool

    def state(self, now: datetime) -> str:
        if self.has_account:
            return "accepted"
        if self.invitation_id is None:
            return "none"
        if self.revoked_at is not None:
            return "revoked"
        if self.expires_at is not None and self.expires_at <= now:
            return "expired"
        return "pending"


def hash_invitation_token(token: str) -> bytes:
    """SHA-256 of the token as sent in the link (stored and looked up as 32 bytes)."""
    cleaned = token.strip()
    if not TOKEN_MIN_LENGTH <= len(cleaned) <= TOKEN_MAX_LENGTH:
        raise InvitationRuleError("This invitation link is not valid.")
    return hashlib.sha256(cleaned.encode("utf-8")).digest()


def clamp_valid_days(days: int | None) -> int:
    if days is None:
        return INVITE_VALID_DAYS_DEFAULT
    return max(1, min(days, INVITE_VALID_DAYS_MAX))


def validate_new_password(password: str, email: str) -> None:
    """A long passphrase is the rule; no composition puzzles, but not the email itself."""
    if len(password) < PASSWORD_MIN_LENGTH:
        raise InvitationRuleError(
            f"Choose a password of at least {PASSWORD_MIN_LENGTH} characters. "
            "A short sentence you will remember works well."
        )
    if len(password) > PASSWORD_MAX_LENGTH:
        raise InvitationRuleError(f"Passwords can be at most {PASSWORD_MAX_LENGTH} characters.")
    if password.strip() != password or not password.strip():
        raise InvitationRuleError("The password cannot start or end with spaces.")
    local = email.strip().lower().split("@", 1)[0]
    if len(local) >= 4 and local in password.lower():
        raise InvitationRuleError("The password should not contain your email address.")
    if len(set(password)) < 5:
        raise InvitationRuleError("That password is too easy to guess. Try a short sentence.")


def validate_display_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if not 2 <= len(cleaned) <= 120:
        raise InvitationRuleError("Enter the name you would like the school to use (2–120).")
    return cleaned
