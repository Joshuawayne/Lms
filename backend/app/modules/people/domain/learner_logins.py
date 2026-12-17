"""Child sign-in rules (pure).

A verified parent switches on a sign-in for each child aged 6–17. Children sign in with a
username: ages 6–8 with a picture PIN (four pictures in order), ages 9–17 with a password.
Behind the scenes the sign-in identity uses an internal address, ``<username>@<login domain>``,
which never receives email.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

USERNAME = re.compile(r"^[a-z][a-z0-9._-]{2,29}$")
RESERVED_USERNAMES = frozenset(
    {"admin", "administrator", "teacher", "parent", "support", "root", "jjenga"}
)

# The pictures a young child chooses from. Kept in step with the frontend's picture set.
PICTURES = (
    "sun",
    "moon",
    "star",
    "tree",
    "cat",
    "dog",
    "fish",
    "bird",
    "car",
    "boat",
    "apple",
    "house",
)
PIN_LENGTH = 4
PIN_PREFIX = "pp:"
CHILD_PASSWORD_MIN = 8
CHILD_PASSWORD_MAX = 128
MIN_AGE = 6
MAX_AGE = 17
PICTURE_PIN_MAX_AGE = 8


class LoginRuleError(ValueError):
    """A username, PIN or password breaks the agreed rules."""


class CredentialKind(StrEnum):
    PICTURE_PIN = "picture_pin"
    PASSWORD = "password"


class LoginStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"


@dataclass(frozen=True, slots=True)
class ChildLogin:
    learner_id: str
    first_name: str
    age_years: int | None
    eligible: bool
    reason: str | None
    username: str | None
    credential_kind: CredentialKind | None
    status: LoginStatus | None
    created_at: datetime | None
    secret_changed_at: datetime | None


def normalize_username(raw: str) -> str:
    username = raw.strip().lower()
    if not USERNAME.match(username):
        raise LoginRuleError(
            "Usernames are 3–30 characters: start with a letter, then letters, numbers, "
            "dots, dashes or underscores."
        )
    if username in RESERVED_USERNAMES:
        raise LoginRuleError("That username is reserved. Try another.")
    return username


def kind_for_age(age_years: int) -> CredentialKind:
    if not MIN_AGE <= age_years <= MAX_AGE:
        raise LoginRuleError("Child sign-in is for ages 6 to 17.")
    return (
        CredentialKind.PICTURE_PIN if age_years <= PICTURE_PIN_MAX_AGE else CredentialKind.PASSWORD
    )


def encode_picture_pin(pictures: list[str]) -> str:
    """Turn the chosen pictures into the secret stored by the identity provider."""
    if len(pictures) != PIN_LENGTH:
        raise LoginRuleError(f"Choose {PIN_LENGTH} pictures.")
    unknown = [p for p in pictures if p not in PICTURES]
    if unknown:
        raise LoginRuleError("Choose pictures from the set shown.")
    if len(set(pictures)) < 2:
        raise LoginRuleError("Use at least two different pictures.")
    return PIN_PREFIX + "-".join(pictures)


def validate_child_password(password: str, username: str) -> str:
    if len(password) < CHILD_PASSWORD_MIN:
        raise LoginRuleError(f"Use at least {CHILD_PASSWORD_MIN} characters.")
    if len(password) > CHILD_PASSWORD_MAX:
        raise LoginRuleError(f"Passwords can be at most {CHILD_PASSWORD_MAX} characters.")
    if password.startswith(PIN_PREFIX):
        raise LoginRuleError("Choose a different password.")
    if username and username in password.lower():
        raise LoginRuleError("The password should not contain the username.")
    if len(set(password)) < 4:
        raise LoginRuleError("That password is too easy to guess.")
    return password


def secret_for(
    kind: CredentialKind, *, username: str, password: str | None, pictures: list[str] | None
) -> str:
    if kind is CredentialKind.PICTURE_PIN:
        return encode_picture_pin(pictures or [])
    if password is None:
        raise LoginRuleError("Enter a password.")
    return validate_child_password(password, username)


def login_email(username: str, domain: str) -> str:
    """The internal sign-in address for a username. Never shown and never emailed."""
    return f"{normalize_username(username)}@{domain.strip().lower()}"


def is_username(identifier: str) -> bool:
    return "@" not in identifier and bool(USERNAME.match(identifier.strip().lower()))
