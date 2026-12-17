"""Child sign-in use cases: parents switch sign-in on, pause it and reset it; learners see home."""

from __future__ import annotations

import uuid
from typing import Protocol, runtime_checkable

from app.modules.people.application.parent_portal import (
    ParentPortalNotFoundError,
    ParentPortalValidationError,
)
from app.modules.people.application.ports import PortalTxScope
from app.modules.people.domain.learner_home import LearnerHome
from app.modules.people.domain.learner_logins import (
    ChildLogin,
    CredentialKind,
    LoginRuleError,
    LoginStatus,
    kind_for_age,
    login_email,
    normalize_username,
    secret_for,
)


class LearnerLoginRepositoryPort(Protocol):
    async def learner_logins(self, scope: PortalTxScope) -> list[ChildLogin]: ...

    async def username_available(self, scope: PortalTxScope, username: str) -> bool: ...

    async def create_learner_login(
        self,
        scope: PortalTxScope,
        learner_id: uuid.UUID,
        username: str,
        kind: CredentialKind,
        supabase_user_id: uuid.UUID,
        login_email: str,
    ) -> uuid.UUID: ...

    async def set_learner_login_status(
        self, scope: PortalTxScope, learner_id: uuid.UUID, status: LoginStatus
    ) -> None: ...

    async def begin_secret_reset(
        self, scope: PortalTxScope, learner_id: uuid.UUID, kind: CredentialKind
    ) -> uuid.UUID: ...

    async def learner_home(self, scope: PortalTxScope) -> LearnerHome: ...


@runtime_checkable
class ChildIdentityPort(Protocol):
    async def create_password_user(
        self, *, email: str, password: str, display_name: str
    ) -> uuid.UUID: ...

    async def delete_user(self, supabase_user_id: uuid.UUID) -> None: ...

    async def update_user_password(self, supabase_user_id: uuid.UUID, password: str) -> None: ...


def _child(logins: list[ChildLogin], learner_id: uuid.UUID) -> ChildLogin:
    for login in logins:
        if login.learner_id == str(learner_id):
            return login
    raise ParentPortalNotFoundError("This child is not linked to your account.")


def _rules(err: LoginRuleError) -> ParentPortalValidationError:
    return ParentPortalValidationError(str(err))


class CreateLearnerLoginUseCase:
    """Create the child's sign-in identity, then their account; undo the identity on failure."""

    def __init__(
        self,
        repository: LearnerLoginRepositoryPort,
        identity: ChildIdentityPort,
        login_domain: str,
    ) -> None:
        self._repo = repository
        self._identity = identity
        self._domain = login_domain

    async def execute(
        self,
        scope: PortalTxScope,
        learner_id: uuid.UUID,
        username: str,
        password: str | None,
        pictures: list[str] | None,
    ) -> ChildLogin:
        child = _child(await self._repo.learner_logins(scope), learner_id)
        if child.username is not None:
            raise ParentPortalValidationError("This child already has a sign-in.")
        if not child.eligible or child.age_years is None:
            raise ParentPortalValidationError(
                child.reason or "This child cannot have a sign-in yet."
            )
        try:
            name = normalize_username(username)
            kind = kind_for_age(child.age_years)
            secret = secret_for(kind, username=name, password=password, pictures=pictures)
            email = login_email(name, self._domain)
        except LoginRuleError as err:
            raise _rules(err) from err
        if not await self._repo.username_available(scope, name):
            raise ParentPortalValidationError("That username is taken. Try another.")

        user_id = await self._identity.create_password_user(
            email=email, password=secret, display_name=child.first_name
        )
        try:
            await self._repo.create_learner_login(scope, learner_id, name, kind, user_id, email)
        except BaseException:
            await self._identity.delete_user(user_id)
            raise
        return _child(await self._repo.learner_logins(scope), learner_id)


class ResetLearnerSecretUseCase:
    def __init__(self, repository: LearnerLoginRepositoryPort, identity: ChildIdentityPort) -> None:
        self._repo = repository
        self._identity = identity

    async def execute(
        self,
        scope: PortalTxScope,
        learner_id: uuid.UUID,
        password: str | None,
        pictures: list[str] | None,
    ) -> ChildLogin:
        child = _child(await self._repo.learner_logins(scope), learner_id)
        if child.username is None or child.age_years is None:
            raise ParentPortalNotFoundError("This child has no sign-in yet.")
        try:
            kind = kind_for_age(child.age_years)
            secret = secret_for(kind, username=child.username, password=password, pictures=pictures)
        except LoginRuleError as err:
            raise _rules(err) from err
        user_id = await self._repo.begin_secret_reset(scope, learner_id, kind)
        await self._identity.update_user_password(user_id, secret)
        return _child(await self._repo.learner_logins(scope), learner_id)
