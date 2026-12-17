from __future__ import annotations

import uuid

import pytest

from app.modules.skills.domain.framework import (
    ChangeKind,
    ChangeRequest,
    SkillArea,
    SkillRuleError,
    check_tag_request,
)
from app.modules.skills.domain.meeting import agenda, class_gaps, skills_without_activities

A, B = uuid.uuid4(), uuid.uuid4()


def test_add_needs_name_and_area_and_tidies_name() -> None:
    req = ChangeRequest(ChangeKind.ADD, name="  Loops   and  repeats ", area=SkillArea.TECHNICAL)
    assert req.payload() == {"name": "Loops and repeats", "area": "technical"}
    with pytest.raises(SkillRuleError):
        ChangeRequest(ChangeKind.ADD, name="Loops").payload()
    with pytest.raises(SkillRuleError):
        ChangeRequest(ChangeKind.ADD, name="L", area=SkillArea.TECHNICAL).payload()
    with pytest.raises(SkillRuleError):
        ChangeRequest(ChangeKind.ADD, skill_id=A, name="Loops", area=SkillArea.TECHNICAL).payload()


def test_edit_rules() -> None:
    assert ChangeRequest(ChangeKind.EDIT, skill_id=A, clear_builds_on=True).payload() == {
        "builds_on_skill_id": None
    }
    assert ChangeRequest(ChangeKind.EDIT, skill_id=A, description="  ").payload() == {
        "description": None
    }
    with pytest.raises(SkillRuleError):
        ChangeRequest(ChangeKind.EDIT, skill_id=A).payload()
    with pytest.raises(SkillRuleError):
        ChangeRequest(ChangeKind.EDIT, skill_id=A, builds_on_skill_id=A).payload()
    with pytest.raises(SkillRuleError):
        ChangeRequest(ChangeKind.EDIT).payload()


def test_merge_and_retire() -> None:
    assert ChangeRequest(ChangeKind.MERGE, skill_id=A, into_skill_id=B).payload() == {
        "into_skill_id": str(B)
    }
    with pytest.raises(SkillRuleError):
        ChangeRequest(ChangeKind.MERGE, skill_id=A, into_skill_id=A).payload()
    with pytest.raises(SkillRuleError):
        ChangeRequest(ChangeKind.MERGE, skill_id=A).payload()
    assert ChangeRequest(ChangeKind.RETIRE, skill_id=A, name="ignored").payload() == {}
    with pytest.raises(SkillRuleError):
        ChangeRequest(ChangeKind.RETIRE, skill_id=A, reason="x" * 501).payload()


def test_tag_request() -> None:
    assert check_tag_request("q1", [A, B, A]) == [A, B]
    assert check_tag_request("", []) == []
    with pytest.raises(SkillRuleError):
        check_tag_request("bad id", [A])
    with pytest.raises(SkillRuleError):
        check_tag_request("", [uuid.uuid4() for _ in range(9)])


SKILLS = [
    {"skill_id": "s1", "name": "Loops", "activity_count": 2},
    {"skill_id": "s2", "name": "Pitching", "activity_count": 0},
]


def test_meeting_summaries() -> None:
    assert skills_without_activities(SKILLS) == ["Pitching"]
    gaps = class_gaps(
        SKILLS,
        [
            {"class_id": "c1", "name": "A", "covered": [{"skill_id": "s1", "assignments": 3}]},
            {"class_id": "c2", "name": "B", "covered": [{"skill_id": "gone", "assignments": 1}]},
        ],
    )
    assert [(g.name, g.covered, g.missing) for g in gaps] == [
        ("A", 1, ["Pitching"]),
        ("B", 0, ["Loops", "Pitching"]),
    ]


def test_agenda_counts_never_names() -> None:
    view = {
        "skills": SKILLS,
        "pending": [{}],
        "stuck": [{"name": "Loops", "learners": 1}],
        "new_content": [{"teacher": "Otieno", "activities": [{"tagged": False}, {"tagged": True}]}],
    }
    assert agenda(view) == [
        "Decide 1 proposed skill change.",
        "1 learner is stuck on Loops: what could help them?",
        "No activities yet for Pitching.",
        "Tag 1 new activity with the skills they build.",
    ]
    assert agenda({"skills": []}) == ["Start the framework: agree the first skills in each area."]
