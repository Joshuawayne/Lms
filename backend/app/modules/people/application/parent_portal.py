"""Parent portal use cases: invitations (admin and public) and the family read model."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime
from typing import Protocol, runtime_checkable

from app.modules.people.application.ports import PortalTxScope
from app.modules.people.domain.family_view import (
    ChildOverview,
    ChildRecords,
    ChildSummary,
    FamilyApplication,
    build_overview,
)
from app.modules.people.domain.invitations import (
    InvitationPreview,
    InvitationRuleError,
    InvitationState,
    InvitationStatus,
    IssuedInvitation,
    clamp_valid_days,
    hash_invitation_token,
    validate_display_name,
    validate_new_password,
)


class ParentPortalError(Exception):
    def __init__(self, message: str = "The request could not be completed.") -> None:
        super().__init__(message)
        self.message = message


class ParentPortalNotFoundError(ParentPortalError):
    pass


class ParentPortalForbiddenError(ParentPortalError):
    pass


class ParentPortalConflictError(ParentPortalError):
    pass


class ParentPortalValidationError(ParentPortalError):
    pass


class ParentPortalUnavailableError(ParentPortalError):
    def __init__(self, message: str = "The service is temporarily unavailable.") -> None:
        super().__init__(message)


class ParentPortalRepositoryPort(Protocol):
    async def create_invitation(
        self,
        scope: PortalTxScope,
        guardian_id: uuid.UUID,
        token_hash: bytes,
        valid_days: int,
        identity_note: str | None,
        encrypted_link: bytes | None = None,
    ) -> tuple[str, str, datetime]:
        """Create the invitation; with ``encrypted_link`` also queue its email atomically."""
        ...

    async def invitation_status(
        self, scope: PortalTxScope, guardian_id: uuid.UUID
    ) -> InvitationStatus: ...

    async def preview_invitation(self, token_hash: bytes) -> InvitationPreview: ...

    async def accept_invitation(
        self, token_hash: bytes, supabase_user_id: uuid.UUID, email: str, display_name: str
    ) -> uuid.UUID: ...

    async def children(self, scope: PortalTxScope) -> list[ChildSummary]: ...

    async def child_records(self, scope: PortalTxScope, learner_id: uuid.UUID) -> ChildRecords: ...

    async def applications(self, scope: PortalTxScope) -> list[FamilyApplication]: ...


@runtime_checkable
class InvitedIdentityPort(Protocol):
    """The part of the identity provider used to create a parent's sign-in identity."""

    async def create_password_user(
        self, *, email: str, password: str, display_name: str
    ) -> uuid.UUID: ...

    async def delete_user(self, supabase_user_id: uuid.UUID) -> None: ...


class IdentityAlreadyExistsError(ParentPortalConflictError):
    pass


class IdentityRejectedError(ParentPortalValidationError):
    pass


class LinkCipherPort(Protocol):
    def encrypt(self, plaintext: str) -> bytes: ...


class CreateInvitationUseCase:
    """Create a single-use link; email it too when a cipher is configured to protect it."""

    def __init__(
        self,
        repository: ParentPortalRepositoryPort,
        cipher: LinkCipherPort | None = None,
        app_url: str | None = None,
    ) -> None:
        self._repo = repository
        self._cipher = cipher
        self._app_url = app_url

    async def execute(
        self,
        scope: PortalTxScope,
        guardian_id: uuid.UUID,
        valid_days: int | None,
        identity_note: str | None = None,
        *,
        send_email: bool = True,
    ) -> IssuedInvitation:
        token = secrets.token_urlsafe(32)
        note = identity_note.strip() if identity_note and identity_note.strip() else None
        encrypted: bytes | None = None
        if send_email and self._cipher is not None and self._app_url:
            encrypted = self._cipher.encrypt(f"{self._app_url.rstrip('/')}/invite#{token}")
        inv_id, email, expires = await self._repo.create_invitation(
            scope,
            guardian_id,
            hash_invitation_token(token),
            clamp_valid_days(valid_days),
            note,
            encrypted,
        )
        return IssuedInvitation(
            invitation_id=inv_id,
            email=email,
            expires_at=expires,
            token=token,
            email_queued=encrypted is not None,
        )


class PreviewInvitationUseCase:
    def __init__(self, repository: ParentPortalRepositoryPort) -> None:
        self._repo = repository

    async def execute(self, token: str) -> InvitationPreview:
        try:
            token_hash = hash_invitation_token(token)
        except InvitationRuleError:
            return InvitationPreview(InvitationState.INVALID, None, None, (), None)
        return await self._repo.preview_invitation(token_hash)


class AcceptInvitationUseCase:
    """Create the sign-in identity, then the account in one database transaction.

    If the database step fails the new identity is deleted again, so a failed acceptance never
    leaves a half-made login behind.
    """

    def __init__(
        self, repository: ParentPortalRepositoryPort, identity: InvitedIdentityPort
    ) -> None:
        self._repo = repository
        self._identity = identity

    async def execute(self, token: str, email: str, password: str, display_name: str) -> str:
        try:
            token_hash = hash_invitation_token(token)
            name = validate_display_name(display_name)
            validate_new_password(password, email)
        except InvitationRuleError as err:
            raise ParentPortalValidationError(str(err)) from err
        normalized = email.strip().lower()

        preview = await self._repo.preview_invitation(token_hash)
        if preview.state is not InvitationState.VALID:
            raise ParentPortalConflictError("This invitation link is no longer valid.")

        user_id = await self._identity.create_password_user(
            email=normalized, password=password, display_name=name
        )
        try:
            await self._repo.accept_invitation(token_hash, user_id, normalized, name)
        except BaseException:
            await self._identity.delete_user(user_id)
            raise
        return normalized


class ListChildrenUseCase:
    def __init__(self, repository: ParentPortalRepositoryPort) -> None:
        self._repo = repository

    async def execute(self, scope: PortalTxScope) -> list[ChildSummary]:
        return await self._repo.children(scope)


class ChildOverviewUseCase:
    def __init__(self, repository: ParentPortalRepositoryPort) -> None:
        self._repo = repository

    async def execute(self, scope: PortalTxScope, learner_id: uuid.UUID) -> ChildOverview:
        return build_overview(await self._repo.child_records(scope, learner_id))


class ListFamilyApplicationsUseCase:
    def __init__(self, repository: ParentPortalRepositoryPort) -> None:
        self._repo = repository

    async def execute(self, scope: PortalTxScope) -> list[FamilyApplication]:
        return await self._repo.applications(scope)
