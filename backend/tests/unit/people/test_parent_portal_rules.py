"""Unit tests for parent invitations and the family view framing."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from app.modules.identity.infrastructure.in_memory import FakeIdentityProvider
from app.modules.people.application.parent_portal import (
    AcceptInvitationUseCase,
    ParentPortalConflictError,
    ParentPortalValidationError,
    PreviewInvitationUseCase,
)
from app.modules.people.domain.family_view import (
    ApplicationStage,
    ChildRecords,
    ChildSummary,
    FamilyApplication,
    HeldSession,
    ReleasedReport,
    ReportSectionView,
    ReviewedWork,
    attendance_context,
    build_overview,
    conversation_prompts,
    current_goals,
)
from app.modules.people.domain.invitations import (
    InvitationPreview,
    InvitationRuleError,
    InvitationState,
    InvitationStatus,
    clamp_valid_days,
    hash_invitation_token,
    validate_display_name,
    validate_new_password,
)

NOW = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
TOKEN = "t" * 43


def _session(day: int, status: str | None, topic: str | None = None) -> HeldSession:
    return HeldSession(str(uuid.uuid4()), "Group A", date(2026, 12, day), topic, status)


def _work(title: str, status: str, reviewed_days_ago: int, next_step: str | None) -> ReviewedWork:
    return ReviewedWork(
        submission_id=str(uuid.uuid4()),
        assignment_title=title,
        class_name="Group A",
        category="project",
        attempt=1,
        status=status,
        evidence_note=None,
        evidence_url=None,
        feedback="Good testing habit.",
        next_step=next_step,
        submitted_at=NOW - timedelta(days=reviewed_days_ago + 1),
        reviewed_at=NOW - timedelta(days=reviewed_days_ago),
    )


def _records(**kw: object) -> ChildRecords:
    base: dict[str, object] = {
        "learner_id": str(uuid.uuid4()),
        "first_name": "Amani",
        "display_name": "Amani W.",
        "held_sessions": (),
        "upcoming_sessions": (),
        "work": (),
        "reports": (),
    }
    base.update(kw)
    return ChildRecords(**base)  # type: ignore[arg-type]


# ─── invitations ────────────────────────────────────────────────────────────


def test_token_hash_is_32_bytes_and_rejects_short_tokens() -> None:
    assert len(hash_invitation_token(TOKEN)) == 32
    assert hash_invitation_token(f"  {TOKEN} ") == hash_invitation_token(TOKEN)
    with pytest.raises(InvitationRuleError):
        hash_invitation_token("short")


def test_valid_days_are_clamped() -> None:
    assert clamp_valid_days(None) == 7
    assert clamp_valid_days(0) == 1
    assert clamp_valid_days(90) == 30


@pytest.mark.parametrize(
    ("password", "fragment"),
    [
        ("short", "at least 12"),
        (" leading space pass", "spaces"),
        ("aaaaaaaaaaaaaaaa", "too easy"),
        ("mama.zawadi.2026!", "email"),
    ],
)
def test_password_rules(password: str, fragment: str) -> None:
    with pytest.raises(InvitationRuleError, match=fragment):
        validate_new_password(password, "mama.zawadi@example.test")


def test_passphrase_is_accepted_and_name_is_tidied() -> None:
    validate_new_password("our family learns together", "parent@example.test")
    assert validate_display_name("  Mama   Zawadi ") == "Mama Zawadi"
    with pytest.raises(InvitationRuleError):
        validate_display_name("x")


def test_invitation_status_state() -> None:
    base = InvitationStatus(
        invitation_id="i",
        email="p@example.test",
        created_at=NOW - timedelta(days=1),
        expires_at=NOW + timedelta(days=1),
        accepted_at=None,
        revoked_at=None,
        has_account=False,
        can_invite=True,
        identity_verified=True,
    )
    assert base.state(NOW) == "pending"
    assert base.state(NOW + timedelta(days=2)) == "expired"
    none = InvitationStatus(None, "p@example.test", None, None, None, None, False, True, False)
    assert none.state(NOW) == "none"
    accepted = InvitationStatus("i", "p@x.test", None, None, NOW, None, True, False, True)
    assert accepted.state(NOW) == "accepted"


class _Repo:
    def __init__(self, state: InvitationState, fail_accept: bool = False) -> None:
        self.state = state
        self.fail_accept = fail_accept
        self.accepted: list[uuid.UUID] = []

    async def preview_invitation(self, token_hash: bytes) -> InvitationPreview:
        return InvitationPreview(self.state, "Amina", "am•••@example.test", ("Amani",), NOW)

    async def accept_invitation(
        self, token_hash: bytes, supabase_user_id: uuid.UUID, email: str, display_name: str
    ) -> uuid.UUID:
        if self.fail_accept:
            raise ParentPortalValidationError("The account email must match the invitation.")
        self.accepted.append(supabase_user_id)
        return uuid.uuid4()


def test_preview_of_malformed_token_is_invalid_without_a_lookup() -> None:
    repo = _Repo(InvitationState.VALID)
    result = asyncio.run(PreviewInvitationUseCase(repo).execute("abc"))  # type: ignore[arg-type]
    assert result.state is InvitationState.INVALID


def test_accept_creates_identity_and_account() -> None:
    repo = _Repo(InvitationState.VALID)
    provider = FakeIdentityProvider()
    email = asyncio.run(
        AcceptInvitationUseCase(repo, provider).execute(  # type: ignore[arg-type]
            TOKEN, " Parent@Example.test ", "our family learns together", "Mama Amani"
        )
    )
    assert email == "parent@example.test"
    assert provider.users_by_email[email].supabase_user_id == repo.accepted[0]


def test_failed_account_step_removes_the_new_identity() -> None:
    repo = _Repo(InvitationState.VALID, fail_accept=True)
    provider = FakeIdentityProvider()
    with pytest.raises(ParentPortalValidationError):
        asyncio.run(
            AcceptInvitationUseCase(repo, provider).execute(  # type: ignore[arg-type]
                TOKEN, "parent@example.test", "our family learns together", "Mama Amani"
            )
        )
    assert "parent@example.test" not in provider.users_by_email


def test_used_invitation_creates_nothing() -> None:
    repo = _Repo(InvitationState.USED)
    provider = FakeIdentityProvider()
    with pytest.raises(ParentPortalConflictError):
        asyncio.run(
            AcceptInvitationUseCase(repo, provider).execute(  # type: ignore[arg-type]
                TOKEN, "parent@example.test", "our family learns together", "Mama Amani"
            )
        )
    assert provider.users_by_email == {}


# ─── family view ────────────────────────────────────────────────────────────


def test_attendance_is_context_not_a_percentage() -> None:
    ctx = attendance_context(
        "Amani", (_session(1, "present"), _session(8, "late"), _session(15, "absent"))
    )
    assert (ctx.held, ctx.attended, ctx.absent) == (3, 2, 1)
    assert ctx.sentence.startswith("Amani took part in 2 of 3 sessions held.")
    assert "%" not in ctx.sentence
    assert "teacher would like to know" in ctx.sentence
    assert attendance_context("Amani", ()).sentence == "No sessions have been held for Amani yet."


def test_goals_use_latest_review_per_work_and_report_goals() -> None:
    report = ReleasedReport(
        report_id="r",
        version=1,
        class_name="Group A",
        program_title="Robotics",
        period_start=date(2026, 9, 1),
        period_end=date(2026, 12, 1),
        released_at=NOW,
        sections=(ReportSectionView("goals", "Goals and next steps", "Explain a loop aloud"),),
    )
    records = _records(
        work=(
            _work("Traffic light", "reviewed", 1, "Add a button"),
            _work("Traffic light", "revision_requested", 5, "Old step"),
            _work("Maze", "reviewed", 2, None),
        ),
        reports=(report,),
    )
    goals = current_goals(records)
    assert [(g.text, g.source) for g in goals] == [
        ("Add a button", "work"),
        ("Explain a loop aloud", "report"),
    ]


def test_conversation_prompts_are_grounded_and_about_effort() -> None:
    records = _records(
        held_sessions=(_session(10, "present", "Loops and timing"),),
        work=(
            _work("Traffic light", "reviewed", 1, "Add a pedestrian button"),
            _work("Maze game", "revision_requested", 3, None),
        ),
    )
    prompts = conversation_prompts(records)
    assert len(prompts) == 4
    assert "improving “Maze game”" in prompts[0] and "effort" in prompts[0]
    assert "“Traffic light”" in prompts[1] and "how they made it" in prompts[1]
    assert "pedestrian button" in prompts[2]
    assert "“Loops and timing”" in prompts[3]
    for p in prompts:
        assert "score" not in p.lower() and "mark" not in p.lower()


def test_prompts_without_records_and_report_prompt_first() -> None:
    assert conversation_prompts(_records())[0].startswith("Ask Amani what they are curious")
    report = ReleasedReport(
        "r",
        1,
        "Group A",
        "Robotics",
        date(2026, 9, 1),
        date(2026, 12, 1),
        NOW,
        (ReportSectionView("conversation_prompt", "Talk", "Ask Amani about the robot arm."),),
    )
    assert conversation_prompts(_records(reports=(report,)))[0] == "Ask Amani about the robot arm."


def test_overview_and_stage_text() -> None:
    overview = build_overview(_records())
    assert overview.attendance.held == 0 and overview.goals == ()
    app = FamilyApplication(
        "a",
        "JC-1",
        "Robotics",
        "robotics",
        "Amani W",
        "approved",
        ApplicationStage.VERIFYING_RELATIONSHIP,
        NOW,
        None,
    )
    assert "confirming your relationship" in app.stage_text
    summary = ChildSummary("l", "Amani", "Amani W.", "parent", ())
    assert summary.enrolments == ()
