"""Pydantic request and response schemas for the identity, session, and admin entry APIs.

Enforces `extra="forbid"` on all request payloads so unexpected fields (such as
client-supplied role or mfa_complete flags) are rejected with HTTP 422 rather
than silently ignored.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.identity.domain.values import (
    AccountAccessState,
    AccountStatus,
    MfaAssuranceLevel,
    PortalRole,
    SignOutScope,
)


class CsrfTokenResponse(BaseModel):
    """Pre-session CSRF token issued before sign-in."""

    csrf_token: str = Field(
        description=(
            "Opaque CSRF token to send in the X-CSRF-Token header on state-changing requests."
        )
    )


class SignInRequest(BaseModel):
    """Credentials payload for password sign-in."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(
        min_length=3,
        max_length=254,
        pattern=r"^([^@\s]+@[^@\s]+\.[^@\s]+|[A-Za-z][A-Za-z0-9._-]{2,29})$",
        description="Account email address, or a learner's username.",
    )
    password: str = Field(
        min_length=8,
        max_length=256,
        description="Account password (never logged or echoed in error responses).",
    )
    shared_device: bool = Field(
        default=False,
        description="Signing in on a shared device: shorter session and nothing remembered.",
    )

    @field_validator("email", mode="before")
    @classmethod
    def strip_email(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class RoleAssignmentResponse(BaseModel):
    """An active LMS role assignment granted to the account."""

    role: PortalRole
    program_id: uuid.UUID | None = None


class MfaContextResponse(BaseModel):
    """Multi-factor authentication posture for the current session."""

    required: bool = Field(
        description="True when the account's assigned role requires MFA (aal2) verification."
    )
    assurance_level: MfaAssuranceLevel = Field(
        description="Verified Authenticator Assurance Level for the current session."
    )
    enrolled: bool = Field(
        description="True when a verified TOTP authenticator factor is enrolled for this identity."
    )
    verified_at: datetime | None = Field(
        default=None,
        description="Timestamp when MFA was verified for this session.",
    )
    factor_id: str | None = Field(
        default=None,
        description="Identifier of the enrolled TOTP factor when available.",
    )


class SessionSummaryResponse(BaseModel):
    """Non-sensitive metadata describing the active server session."""

    id: uuid.UUID
    created_at: datetime
    last_activity_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime


class CurrentUserContextResponse(BaseModel):
    """Authoritative account, role, MFA, and session context returned by GET /api/v1/me."""

    account_id: uuid.UUID
    email: str
    display_name: str | None
    email_verified: bool
    guardian_verified: bool
    account_status: AccountStatus
    access_state: AccountAccessState
    roles: list[RoleAssignmentResponse]
    mfa: MfaContextResponse
    allowed_capabilities: list[str]
    session: SessionSummaryResponse
    csrf_token: str = Field(
        description="Session-bound CSRF token required in X-CSRF-Token for state-changing requests."
    )
    next_action: str = Field(
        description="Explainable next step for the current account and session state."
    )

    @classmethod
    def from_result(cls, result: AuthenticatedSessionResult) -> CurrentUserContextResponse:
        ctx = result.context
        return cls(
            account_id=ctx.account.id,
            email=ctx.account.email,
            display_name=ctx.account.display_name,
            email_verified=ctx.account.email_verified,
            guardian_verified=ctx.account.guardian_verified,
            account_status=ctx.account.status,
            access_state=ctx.access_state,
            roles=[
                RoleAssignmentResponse(role=r.role, program_id=r.program_id)
                for r in ctx.active_roles
            ],
            mfa=MfaContextResponse(
                required=ctx.mfa_required,
                assurance_level=ctx.session.aal,
                enrolled=ctx.mfa_enrolled,
                verified_at=ctx.session.mfa_verified_at,
                factor_id=ctx.totp_factor_id,
            ),
            allowed_capabilities=list(ctx.allowed_capabilities),
            session=SessionSummaryResponse(
                id=ctx.session.id,
                created_at=ctx.session.created_at,
                last_activity_at=ctx.session.last_activity_at,
                idle_expires_at=ctx.session.idle_expires_at,
                absolute_expires_at=ctx.session.absolute_expires_at,
            ),
            csrf_token=result.raw_csrf_token,
            next_action=ctx.next_action,
        )


class MfaTotpEnrolRequest(BaseModel):
    """Request payload for enrolling a new TOTP authenticator factor."""

    model_config = ConfigDict(extra="forbid")

    friendly_name: str = Field(
        default="Jjenga Code Authenticator",
        min_length=1,
        max_length=100,
        description="Human-friendly label for the authenticator factor.",
    )


class MfaTotpEnrolResponse(BaseModel):
    """TOTP enrolment secret and QR code returned by the identity provider."""

    factor_id: str
    friendly_name: str
    qr_code: str = Field(description="SVG or data URI representation of the TOTP QR code.")
    secret: str = Field(description="Base32 manual entry key for authenticator apps.")
    uri: str = Field(description="Standard otpauth:// provisioning URI.")


class MfaTotpVerifyRequest(BaseModel):
    """Request payload for challenging and verifying a 6-digit TOTP code."""

    model_config = ConfigDict(extra="forbid")

    factor_id: str = Field(
        min_length=1,
        max_length=100,
        description="Identifier of the TOTP factor being verified.",
    )
    code: str = Field(
        min_length=6,
        max_length=6,
        pattern=r"^[0-9]{6}$",
        description="6-digit numeric code generated by the authenticator app.",
    )


class SignOutRequest(BaseModel):
    """Request payload for signing out and revoking server session(s)."""

    model_config = ConfigDict(extra="forbid")

    scope: SignOutScope = Field(
        default=SignOutScope.LOCAL,
        description=(
            "Choose 'local' for the current device or 'global' to revoke all active sessions."
        ),
    )


class SignOutResponse(BaseModel):
    """Confirmation of session revocation and sign-out."""

    status: Literal["signed_out"] = "signed_out"
    scope: SignOutScope
    revoked_session_count: int


class AdminPortalEntryResponse(BaseModel):
    """Protected administrator portal entry context requiring active admin role and aal2 MFA."""

    account_id: uuid.UUID
    email: str
    display_name: str | None
    roles: list[RoleAssignmentResponse]
    mfa_assurance: MfaAssuranceLevel
    mfa_verified_at: datetime
    session_id: uuid.UUID
    idle_expires_at: datetime
    absolute_expires_at: datetime
    granted_permissions: list[str]
    portal_status: Literal["ready"] = "ready"
    notice: str
