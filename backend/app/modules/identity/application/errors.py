"""Application-layer domain exceptions for the identity and session module.

Describes authentication, session, CSRF, MFA, rate-limiting and authorization
failures independently of HTTP framework types. Mapped to RFC 9457 Problem
Details responses at the API boundary.
"""

from __future__ import annotations


class IdentityError(Exception):
    """Base exception for all identity and session errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class AuthServiceUnavailableError(IdentityError):
    """Raised when the identity provider or portal database is unreachable."""

    def __init__(
        self,
        message: str = (
            "Authentication service is temporarily unavailable. Please try again shortly."
        ),
    ) -> None:
        super().__init__(message)


class InvalidCredentialsError(IdentityError):
    """Raised when sign-in credentials are rejected without revealing account existence."""

    def __init__(self) -> None:
        super().__init__("Invalid email address or password.")


class JwtVerificationError(IdentityError):
    """Base exception for provider JWT cryptographic or claim verification failures."""

    diagnostic_category: str = "JWT verification failed"

    def __init__(
        self,
        message: str = "Provider token verification failed.",
        *,
        diagnostic_category: str | None = None,
    ) -> None:
        super().__init__(message)
        if diagnostic_category is not None:
            self.diagnostic_category = diagnostic_category


class JwtKeyResolutionError(JwtVerificationError):
    """Raised when the JWKS cannot be retrieved or no matching signing key exists."""

    diagnostic_category = "JWKS retrieval or signing-key selection"

    def __init__(
        self,
        message: str = "Signing key could not be selected from trusted JWKS.",
    ) -> None:
        super().__init__(message)


class JwtKeyConversionError(JwtVerificationError):
    """Raised when converting a JWK into the library's cryptographic key representation fails."""

    diagnostic_category = "Public-key conversion or incompatible library API"

    def __init__(
        self,
        message: str = "Failed to convert JWK to cryptographic key representation.",
    ) -> None:
        super().__init__(message)


class JwtSignatureError(JwtVerificationError):
    """Raised when token signature verification fails or algorithm is not permitted."""

    diagnostic_category = "Signature or algorithm validation"

    def __init__(
        self,
        message: str = "Token signature verification failed or algorithm is not permitted.",
    ) -> None:
        super().__init__(message)


class JwtIssuerAudienceError(JwtVerificationError):
    """Raised when the token issuer or audience does not match server configuration."""

    diagnostic_category = "Issuer or audience mismatch"

    def __init__(
        self,
        message: str = "Token issuer or audience does not match server configuration.",
    ) -> None:
        super().__init__(message)


class JwtClockError(JwtVerificationError):
    """Raised when token expiration, issued-at, or system-clock validation fails."""

    diagnostic_category = "Expiry, issued-at or system-clock validation"

    def __init__(
        self,
        message: str = "Token is expired or has invalid timestamps.",
    ) -> None:
        super().__init__(message)


class JwtClaimsError(JwtVerificationError):
    """Raised when required claims are missing or fail type/semantic parsing."""

    diagnostic_category = "Required-claim or claim-parsing failures"

    def __init__(
        self,
        message: str = "Token claims are missing or malformed.",
    ) -> None:
        super().__init__(message)


class UnauthenticatedError(IdentityError):
    """Raised when a valid, active session is required but missing, expired or revoked."""

    def __init__(
        self,
        message: str = "Sign in to access your Jjenga Code account.",
    ) -> None:
        super().__init__(message)


class CsrfValidationError(IdentityError):
    """Raised when a state-changing request lacks a valid CSRF token or allowed origin."""

    def __init__(
        self,
        message: str = "Security token validation failed. Refresh the page and try again.",
    ) -> None:
        super().__init__(message)


class AuthRateLimitExceededError(IdentityError):
    """Raised when an identity or network key exceeds the configured attempt rate."""

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("Too many authentication attempts. Please wait before trying again.")
        self.retry_after_seconds = max(1, retry_after_seconds)


class AccountRevokedError(IdentityError):
    """Raised when an authenticated identity belongs to a revoked LMS account."""

    def __init__(self) -> None:
        super().__init__("Access for this account has been revoked.")


class AccountSuspendedError(IdentityError):
    """Raised when a suspended account attempts a protected portal operation."""

    def __init__(self) -> None:
        super().__init__(
            "This account is currently suspended. Contact an administrator for assistance."
        )


class AccountPendingApprovalError(IdentityError):
    """Raised when an unapproved or unassigned account attempts a protected operation."""

    def __init__(self) -> None:
        super().__init__("Your account is awaiting administrator approval and role assignment.")


class EmailVerificationRequiredError(IdentityError):
    """Raised when an account with an unverified email attempts a protected operation."""

    def __init__(self) -> None:
        super().__init__("Verify your email address before accessing portal features.")


class InsufficientRoleError(IdentityError):
    """Raised when an active account lacks the required LMS role for an operation."""

    def __init__(self, required_role: str) -> None:
        super().__init__(f"This resource requires an active '{required_role}' role assignment.")
        self.required_role = required_role


class MfaRequiredError(IdentityError):
    """Raised when an administrator attempts a protected operation at aal1 assurance."""

    def __init__(self) -> None:
        super().__init__(
            "Administrator multi-factor authentication (MFA) verification is required."
        )


class MfaVerificationFailedError(IdentityError):
    """Raised when a submitted TOTP verification code or factor is invalid."""

    def __init__(
        self,
        message: str = (
            "The verification code is invalid or has expired. "
            "Check your authenticator app and try again."
        ),
    ) -> None:
        super().__init__(message)


class ClientDisconnectedError(IdentityError):
    """Raised when the client disconnects before a state-changing operation finishes."""

    def __init__(self, message: str = "Client disconnected before request completion.") -> None:
        super().__init__(message)


class IdentityEmailTakenError(IdentityError):
    """Raised when a new sign-in identity is requested for an email that already has one."""

    def __init__(self) -> None:
        super().__init__(
            "An account with this email already exists. Sign in instead, or ask the school to help."
        )


class IdentityPasswordRejectedError(IdentityError):
    """Raised when the identity provider refuses the chosen password."""

    def __init__(self, message: str = "Choose a stronger password.") -> None:
        super().__init__(message)
