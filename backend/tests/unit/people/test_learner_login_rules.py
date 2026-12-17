"""Unit tests for child sign-in rules."""

from __future__ import annotations

import pytest

from app.modules.people.domain.learner_home import LearnerFeedback, LearnerHome
from app.modules.people.domain.learner_logins import (
    PICTURES,
    CredentialKind,
    LoginRuleError,
    encode_picture_pin,
    is_username,
    kind_for_age,
    login_email,
    normalize_username,
    secret_for,
    validate_child_password,
)


@pytest.mark.parametrize(
    ("age", "kind"), [(6, "picture_pin"), (8, "picture_pin"), (9, "password"), (17, "password")]
)
def test_kind_follows_age(age: int, kind: str) -> None:
    assert kind_for_age(age) is CredentialKind(kind)


@pytest.mark.parametrize("age", [5, 18, 30])
def test_ages_outside_6_to_17_refused(age: int) -> None:
    with pytest.raises(LoginRuleError):
        kind_for_age(age)


def test_usernames() -> None:
    assert normalize_username("  Wema.K ") == "wema.k"
    for bad in ("ab", "1abc", "has space", "x" * 31, "admin", "ok@mail"):
        with pytest.raises(LoginRuleError):
            normalize_username(bad)
    assert is_username("wema.k") and not is_username("wema@example.test")
    assert login_email("Wema.K", "Learners.Example.Test") == "wema.k@learners.example.test"


def test_picture_pin() -> None:
    assert len(PICTURES) == 12
    assert encode_picture_pin(["sun", "cat", "tree", "boat"]) == "pp:sun-cat-tree-boat"
    for bad in (["sun"] * 4, ["sun", "cat", "tree"], ["sun", "cat", "tree", "unicorn"]):
        with pytest.raises(LoginRuleError):
            encode_picture_pin(bad)


def test_child_passwords() -> None:
    assert validate_child_password("rainbow42!", "wema") == "rainbow42!"
    for bad in ("short1", "wema12345", "aaaaaaaa", "pp:sun-cat"):
        with pytest.raises(LoginRuleError):
            validate_child_password(bad, "wema")
    with pytest.raises(LoginRuleError):
        secret_for(CredentialKind.PASSWORD, username="wema", password=None, pictures=None)
    assert secret_for(
        CredentialKind.PICTURE_PIN,
        username="wema",
        password=None,
        pictures=["sun", "cat", "car", "boat"],
    ).startswith("pp:")


def test_greeting_uses_real_work() -> None:
    fb = LearnerFeedback("s", "Traffic light", "revision_requested", "Nearly!", None, None)
    home = LearnerHome("l", "Wema", 7, (), (), (fb,))
    assert "even better" in home.greeting and "Traffic light" in home.greeting
    assert LearnerHome("l", "Wema", 7, (), (), ()).greeting.startswith("Hi Wema")
