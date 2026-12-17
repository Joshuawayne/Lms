"""What each notification says (pure).

One function renders an event into the email (subject, text and HTML) and the in-app inbox entry
(title, body and a link). The wording is warm and plain: parents are partners, and every message
says what happened, what it means for them, and the one thing to do next — nothing more.

Secret values (the invitation link) are passed in separately and appear only in the email; the
inbox and the stored parameters never contain them.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any

BRAND = "Jjenga Code"


class EventType(StrEnum):
    GUARDIAN_INVITATION = "guardian_invitation"
    APPLICATION_RECEIVED = "application_received"
    APPLICATION_OFFERED = "application_offered"
    APPLICATION_NOT_OFFERED = "application_not_offered"
    RECORDS_OPEN = "records_open"
    LIVE_CLASS_STARTED = "live_class_started"


class Category(StrEnum):
    ACCOUNT = "account"
    APPLICATIONS = "applications"
    LIVE_CLASSES = "live_classes"


class MessageRenderError(ValueError):
    """The stored parameters cannot produce a safe message (e.g. a missing invitation link)."""


@dataclass(frozen=True, slots=True)
class Rendered:
    subject: str
    title: str
    body: str
    text: str
    html: str
    link_url: str | None
    link_label: str | None
    link_is_external: bool


_HTTPS = re.compile(r"^https://[^\s<>\"']{3,490}$", re.IGNORECASE)
_PATH = re.compile(r"^/[A-Za-z0-9/_\-]{0,200}$")


def _s(params: dict[str, Any], key: str, default: str = "") -> str:
    value = params.get(key)
    if value is None:
        return default
    return " ".join(str(value).split())[:200]


def _names(values: Any) -> str:
    names = [" ".join(str(v).split())[:60] for v in (values or []) if str(v).strip()]
    if not names:
        return "your child"
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def _date(value: Any) -> str:
    if not value:
        return ""
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return ""
    return f"{parsed.day} {parsed.strftime('%B %Y')}"


def _greeting(name: str) -> str:
    return f"Hello {name}," if name else "Hello,"


def _absolute(app_url: str, path: str) -> str:
    if not _PATH.match(path):
        raise MessageRenderError("Unsafe link path.")
    return app_url.rstrip("/") + path


def _html(greeting: str, paragraphs: list[str], link: str | None, label: str | None) -> str:
    esc = html.escape
    parts = [
        '<div style="font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.55;'
        'color:#1e293b;max-width:560px;margin:0 auto;padding:24px">',
        f'<p style="font-weight:bold;color:#7c3aed;margin:0 0 16px">{esc(BRAND)}</p>',
        f"<p>{esc(greeting)}</p>",
    ]
    parts += [f"<p>{esc(p)}</p>" for p in paragraphs]
    if link and label:
        parts.append(
            f'<p style="margin:24px 0"><a href="{esc(link, quote=True)}" '
            'style="background:#059669;color:#ffffff;text-decoration:none;padding:12px 20px;'
            f'border-radius:999px;font-weight:bold;display:inline-block">{esc(label)}</a></p>'
            f'<p style="font-size:12px;color:#64748b">If the button does not work, copy this '
            f"link into your browser:<br>{esc(link)}</p>"
        )
    parts.append(
        '<p style="font-size:12px;color:#64748b;margin-top:32px">'
        f"You are receiving this because of your family's place at {esc(BRAND)}. "
        "You can choose which emails you get in the family portal.</p></div>"
    )
    return "".join(parts)


def _text(greeting: str, paragraphs: list[str], link: str | None, label: str | None) -> str:
    lines = [greeting, "", *[p + "\n" for p in paragraphs]]
    if link and label:
        lines += [f"{label}: {link}", ""]
    lines.append(f"— {BRAND}")
    return "\n".join(lines)


def render(
    event_type: str,
    params: dict[str, Any],
    *,
    app_url: str,
    secret_link: str | None = None,
) -> Rendered:
    """Render one notification. ``secret_link`` is required only for invitations."""
    try:
        event = EventType(event_type)
    except ValueError as err:
        raise MessageRenderError(f"Unknown notification type: {event_type}") from err

    guardian = _s(params, "guardian_first_name")
    child = _s(params, "learner_first_name", "your child")
    program = _s(params, "program_title", "the program")
    reference = _s(params, "reference")
    greeting = _greeting(guardian)
    link: str | None = None
    label: str | None = None
    external = False

    if event is EventType.GUARDIAN_INVITATION:
        if not secret_link or not (secret_link.startswith(app_url.rstrip("/") + "/invite#")):
            raise MessageRenderError("The invitation link is missing or not for this site.")
        children = _names(params.get("children"))
        expires = _date(params.get("expires_at"))
        subject = f"Your {BRAND} family portal invitation"
        title = "Family portal invitation"
        paragraphs = [
            f"The school has confirmed you as {children}'s family. You can now see what "
            f"{children} is building, the teacher's feedback, and what is coming up.",
            "Use the button below to choose a password. The link works once"
            + (f" and expires on {expires}." if expires else "."),
            "If you were not expecting this, you can ignore this email.",
        ]
        link, label = secret_link, "Set up my family account"
        body = paragraphs[0]
    elif event is EventType.APPLICATION_RECEIVED:
        subject = f"We received your application for {child}"
        title = f"Application received for {child}"
        paragraphs = [
            f"Thank you for applying for {child} to join {program}."
            + (f" Your reference is {reference}." if reference else ""),
            "The school will review it and let you know the outcome by email.",
        ]
        body = paragraphs[1]
        link, label = _absolute(app_url, "/parent"), "See your application"
    elif event is EventType.APPLICATION_OFFERED:
        subject = f"A place for {child} at {BRAND}"
        title = f"{child} has been offered a place"
        paragraphs = [
            f"Good news — {child} has been offered a place in {program}.",
            f"Next, the school will confirm your relationship to {child}. Once that is done, "
            "you will get access to the family portal to follow their projects.",
        ]
        body = paragraphs[1]
        link, label = _absolute(app_url, "/parent"), "Open the family portal"
    elif event is EventType.APPLICATION_NOT_OFFERED:
        subject = f"Your application for {child}"
        title = f"Update on {child}'s application"
        paragraphs = [
            f"Thank you for applying for {child} to join {program}. We are not able to offer a "
            "place this time.",
            "This is often about space or timing. You are welcome to apply again for a later "
            "program, and the school is happy to talk it through.",
        ]
        body = paragraphs[0]
        link, label = None, None
    elif event is EventType.RECORDS_OPEN:
        has_account = bool(params.get("has_account"))
        learner_id = _s(params, "learner_id")
        subject = f"{child}'s records are open to you"
        title = f"{child}'s records are open"
        if has_account:
            paragraphs = [
                f"The school has confirmed your relationship to {child}.",
                f"You can now see {child}'s projects, the teacher's feedback and upcoming "
                "sessions in the family portal.",
            ]
            path = f"/parent/children/{learner_id}" if learner_id else "/parent"
            link, label = _absolute(app_url, path), f"See {child}'s page"
        else:
            paragraphs = [
                f"The school has confirmed your relationship to {child}.",
                "You will receive a separate invitation to set up your family portal account.",
            ]
        body = paragraphs[1]
    else:  # LIVE_CLASS_STARTED
        class_name = _s(params, "class_name", "class")
        topic = _s(params, "topic")
        join_url = _s(params, "join_url")
        for_learner = bool(params.get("for_learner"))
        if not _HTTPS.match(join_url):
            raise MessageRenderError("The live class link is not a safe https link.")
        about = f" — today: {topic}" if topic else ""
        if for_learner:
            subject = f"Your live class has started: {class_name}"
            title = "Your live class has started"
            paragraphs = [f"{class_name} is live now{about}. Join when you are ready."]
        else:
            subject = f"{child}'s live class has started"
            title = f"{child}'s live class has started"
            paragraphs = [
                f"{class_name} is live now{about}.",
                f"If {child} is joining from home, the link is below. A quiet spot and a "
                "charged device help a lot.",
            ]
        body = paragraphs[0]
        link, label, external = join_url, "Join the live class", True

    return Rendered(
        subject=subject,
        title=title,
        body=body,
        text=_text(greeting, paragraphs, link, label),
        html=_html(greeting, paragraphs, link, label),
        # The inbox never gets the invitation link.
        link_url=None if event is EventType.GUARDIAN_INVITATION else link,
        link_label=None if event is EventType.GUARDIAN_INVITATION else label,
        link_is_external=external,
    )
