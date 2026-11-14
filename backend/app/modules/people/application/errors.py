"""Application-layer domain exceptions for the people, authority, and consent module.

Mapped to RFC 9457 Problem Details responses at the API boundary.
"""

from __future__ import annotations


class PeopleError(Exception):
    """Base exception for family, authority, legal document, and consent errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class PeopleServiceUnavailableError(PeopleError):
    """Raised when the persistence layer is temporarily unreachable."""

    def __init__(
        self,
        message: str = (
            "Family and consent records are temporarily unavailable. Please try again shortly."
        ),
    ) -> None:
        super().__init__(message)


class GuardianNotFoundError(PeopleError):
    """Raised when a requested guardian profile does not exist or is not visible."""

    def __init__(self, identifier: str = "requested guardian") -> None:
        super().__init__(f"Guardian profile '{identifier}' was not found.")


class LearnerNotFoundError(PeopleError):
    """Raised when a requested learner profile does not exist or is outside authorized scope."""

    def __init__(self, identifier: str = "requested learner") -> None:
        super().__init__(f"Learner profile '{identifier}' was not found.")


class GuardianLearnerLinkNotFoundError(PeopleError):
    """Raised when a guardian-learner relationship link does not exist."""

    def __init__(self, identifier: str) -> None:
        super().__init__(f"Guardian-learner relationship '{identifier}' was not found.")


class LegalDocumentNotFoundError(PeopleError):
    """Raised when a legal document slug does not exist."""

    def __init__(self, slug: str) -> None:
        super().__init__(f"Legal document '{slug}' was not found.")
        self.slug = slug


class DocumentVersionNotFoundError(PeopleError):
    """Raised when a legal document version does not exist or is not visible to the caller."""

    def __init__(self, version_id: str) -> None:
        super().__init__(f"Legal document version '{version_id}' was not found.")


class ConsentNotFoundError(PeopleError):
    """Raised when a consent record does not exist or is not visible to the caller."""

    def __init__(self, consent_id: str) -> None:
        super().__init__(f"Consent record '{consent_id}' was not found.")


class ApplicationNotFoundError(PeopleError):
    """Raised when an enrolment application does not exist during profile matching."""

    def __init__(self, application_id: str) -> None:
        super().__init__(f"Enrolment application '{application_id}' was not found.")


class AccountAttachmentTargetNotFoundError(PeopleError):
    """Raised when the target profile or account for attachment does not exist."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


class DocumentVersionUnavailableError(PeopleError):
    """Raised when a required or requested legal document has no eligible published version."""

    def __init__(self, slug: str, *, is_required: bool = True) -> None:
        kind = "Required legal document" if is_required else "Legal document"
        super().__init__(
            f"{kind} '{slug}' does not currently have an active published version "
            "available for acceptance."
        )
        self.slug = slug
        self.is_required = is_required


class FamilyConflictError(PeopleError):
    """Raised on conflicting relationships, account attachments, profile matches, or grants."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


class FamilyValidationError(PeopleError):
    """Raised when authority verification, consent binding, or profile input fails invariants."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


class ForbiddenFamilyOperationError(PeopleError):
    """Raised when an actor attempts an operation outside their verified authority."""

    def __init__(
        self,
        message: str = "You do not have verified guardian authority for this operation.",
    ) -> None:
        super().__init__(message)
