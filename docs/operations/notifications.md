# Notifications: email, in-app inbox and delivery webhooks

## What is sent

| Event | Who | Email category | Inbox |
| --- | --- | --- | --- |
| Family portal invitation (admin creates the link) | Guardian | account (always sent) | no — the link never enters the inbox |
| Application received | Applicant guardian | applications | yes, once they have an account |
| Place offered / not offered | Applicant guardian | applications | yes, once they have an account |
| Records open (relationship verified with record access) | Guardian | applications | yes |
| Live class started (teacher opened the room) | Verified guardians with an account; learners with an account | live_classes | yes |

Messages are written to `lms.notifications` in the same transaction as the event (database
triggers, or the invitation call), so nothing is lost and nothing is sent for work that rolled back.
When a guardian's account is attached, their earlier email-only messages join the inbox (marked read).

## Sending

The API process runs a dispatcher every `LMS_NOTIFICATIONS_WORKER_INTERVAL_SECONDS` (default 10).
Rows are claimed with `FOR UPDATE SKIP LOCKED`, so several API processes can run it safely; a row
left mid-send by a crashed process is retried when its two-minute lease ends. Failures back off
1 min → 5 min → 15 min → 1 h → 4 h, then the email is marked `failed` (an administrator can send it
again from **Admin → Email delivery**). A permanent refusal (bad address) is not retried.

Settings (`backend/.env`):

```
LMS_EMAIL_PROVIDER=resend            # log (default, development) | resend | none
LMS_EMAIL_FROM="Jjenga Code <hello@your-verified-domain>"
LMS_RESEND_API_KEY=re_...
LMS_EMAIL_WEBHOOK_SECRET=whsec_...
LMS_AUTH_TOKEN_ENCRYPTION_KEY=...    # needed to email invitation links
```

* `log` writes "email (not sent)" with the recipient's domain and subject only — never the body.
* Each request to Resend carries `Idempotency-Key: notification-<id>`, so a retry never sends twice.
* Invitation links are encrypted (Fernet) before they reach the database and wiped as soon as the
  email is sent, fails for good, or the invitation is replaced or used. Without an encryption key,
  invitations are not emailed and the admin shares the link by hand.

## Delivery webhooks

In Resend → Webhooks, add `https://<api-host>/api/v1/webhooks/email/resend` for `email.delivered`,
`email.bounced` and `email.complained`, and put its signing secret in `LMS_EMAIL_WEBHOOK_SECRET`.

* Requests are verified (Standard Webhooks / Svix HMAC-SHA256 over `id.timestamp.body`) and refused
  when older or newer than five minutes. Any listed `v1` signature may match (secret rotation).
* Each provider event id is recorded once; a repeated webhook answers `duplicate: true`.
* `bounced` or `complained` adds the address to `lms.email_suppressions`; nothing more is emailed
  to it (shown as `suppressed`). Remove the row to allow email again after the address is fixed.

## Preferences

Every account can switch email off for **applications** or **live classes** (Family portal →
Notifications). The inbox always keeps every message. Account messages are always emailed.
