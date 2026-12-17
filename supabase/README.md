# Database workspace

Supabase provides PostgreSQL for this project. Keep ordered SQL migrations in
`migrations/` as the single schema-change history. SQL executed manually through
Supabase must also be preserved as a reviewed, reproducible migration.

## Schema isolation

All application tables and types live in the private `lms` schema. This schema
is **not** exposed through the Supabase PostgREST / Data API. The `anon` and
`authenticated` roles have no grants on `lms` objects.

Access from the FastAPI backend goes through the `lms_api` role, which has
least-privilege grants and is subject to row-level security policies.

## Runtime role setup

The migrations create two isolated `NOINHERIT NOLOGIN` roles:

1. `lms_api` — public catalogue and unverified application submission (`SET ROLE lms_api;`).
2. `lms_portal` — authenticated portal sessions, accounts, role lookups, and identity audit events (`SET ROLE lms_portal;`).

Create dedicated **login roles** per environment and grant the corresponding runtime role:

```sql
-- Public catalogue & application submission login (existing):
CREATE ROLE lms_fastapi LOGIN PASSWORD '...' IN ROLE lms_api;

-- Portal authentication & server-session login (Part B):
CREATE ROLE lms_portal_fastapi LOGIN PASSWORD '...' IN ROLE lms_portal;
GRANT CONNECT ON DATABASE postgres TO lms_portal_fastapi;
```

The FastAPI application issues `SET ROLE lms_api` on public connections (`LMS_DATABASE_URL`) and `SET ROLE lms_portal` on portal connections (`LMS_PORTAL_DATABASE_URL`). This ensures each connection operates under the restricted grants and RLS policies defined in the migrations, not under the login role's own privileges.

**Do not use the migration owner, `postgres`, or any superuser role as the
FastAPI runtime connection.**

## Migrations

| Migration | Purpose |
| --- | --- |
| `20261028000001_programs_and_applications.sql` | Private `lms` schema, `lms_api` role, programs catalogue, enrolment applications, audit events, grants and RLS policies. |
| `20261029000001_scope_application_receipts.sql` | Transaction-local `lms.current_request_key()` receipt scoping so `lms_api` can only read the current request's receipt. |
| `20261102000001_identity_sessions_and_portal_access.sql` | `lms_portal` runtime role, `lms.accounts`, `lms.account_role_assignments`, `lms.application_sessions`, `lms.identity_audit_events`, `lms.auth_rate_limits`, and fail-closed RLS policies. |
| `20261106000001_family_foundation_and_consent.sql` | Permanent guardian and learner records (`lms.guardian_profiles`, `lms.learner_profiles`), authority relationships (`lms.guardian_learner_links`, `lms.guardian_authority_checks`), admissions linking on `lms.enrolment_applications`, immutable versioned documents (`lms.legal_documents`, `lms.legal_document_versions`), processing purposes (`lms.consent_purposes`), and traceable consent evidence / withdrawals (`lms.document_acceptances`, `lms.guardian_consents`, `lms.consent_events`). |

### Hosted Supabase apply policy (current)

Do **not** run these two files against the hosted Supabase project right now:

- `20261102000001_identity_sessions_and_portal_access.sql` — **Skip.** Hosted already has the accounts and sessions that power the working admin login. Re-applying would conflict with live identity objects.
- `20261106000001_family_foundation_and_consent.sql` — **Pending.** Keep developing and verifying against the isolated local test database only. Before any future hosted apply, confirm: (1) first-time guardian verification fails closed when permission choices are omitted (no default grant of `can_access_records`); (2) `lms.portal_mutation_receipts` uniqueness is `(account_id, idempotency_key)`, not a global unique retry key, so two accounts cannot collide. (3) `lms.record_application_review_decision` records the human admissions decision (`under_review`, `approved`, `rejected`, `withdrawn`): approval requires matched guardian and learner profiles, stamps `admitted_at`, and never creates an enrolment; withdrawn applications are closed to further decisions.
- `20261215000001_classes_and_enrolments.sql` — **Pending, local only.** Depends on `20261106000001`; apply only together with it, in order, after the same explicit hosted-apply decision. Adds `lms.program_classes`, `lms.enrolments` and their audit tables. All writes go through administrator-checked `SECURITY DEFINER` functions; `lms_portal` can only read, through admin-only RLS; `lms_api` has no access. Enrolment requires an approved, profile-matched application. Going over class or program capacity is allowed only with a recorded reason.
- `20261216000001_class_sessions_and_attendance.sql` — **Pending, local only.** Depends on `20261215000001`; apply only with the migrations above, in order. Adds `lms.class_sessions`, `lms.attendance_records` and `lms.attendance_events`. Attendance statuses are present, late, absent and excused; "not recorded" is the absence of a row, never a stored status. Administrators schedule and cancel sessions; administrators and the class's lead teacher record attendance through `lms.record_session_attendance`. Attendance is context only and must never feed a score.
- `20261217000001_teacher_portal_reads.sql` — **Pending, local only.** Depends on `20261216000001`. Adds teacher read functions (`lms.teacher_classes`, `lms.teacher_class_sessions`, `lms.teacher_session_register`). Teachers get no direct access to learner, enrolment, application or guardian tables: these functions return only the classes they lead, sessions with counts, and learners' display names with attendance. Contact details, dates of birth, guardians and support notes stay administrator-only.
- `20261218000001_learner_observations.sql` — **Pending, local only.** Depends on `20261217000001`. Adds `lms.learner_observations` and `lms.observation_events`. An observation is descriptive evidence for one enrolment under one domain — a KICD core competency, one of the eight values, or a general process note — with optional feedback, evidence and a next step that stays open until closed as done or dropped. There is no rating column: "not yet observed" is never a low result, and domains are never combined into a score. Administrators and the class's lead teacher write through `lms.record_learner_observation` and `lms.close_observation_next_step` and read through `lms.teacher_class_growth`, `lms.teacher_learner_growth` and `lms.teacher_open_next_steps` (names only). `lms_api` has no access. Observations are staff-only until a reviewed release workflow exists.
- `20261219000001_project_assessments.sql` — **Pending, local only.** Depends on `20261218000001`. Adds versioned rubrics (`lms.rubrics`, `lms.rubric_criteria`, with a built-in "Practical project" rubric), `lms.project_assessments`, `lms.project_assessment_ratings` and `lms.assessment_events`. A published rubric version never changes; `lms.publish_rubric` with a base rubric publishes the next version. Each criterion is rated on its own (Beginning, Developing, Achieving, Exceeding — example labels, not KICD descriptors); a criterion with no rating was not assessed. There is no total, average or grade. Group projects require the learner's own contribution. Rubrics are readable by active teachers and administrators; assessments only by administrators and the class's lead teacher; `lms_api` has no access.
- `20261220000001_teacher_reflections.sql` — **Pending, local only.** Depends on `20261219000001`. Adds `lms.teacher_reflections`: a teacher's private notes after a session, on support tried for a learner, or on their own teaching. **Only the author** can read or change a reflection (administrators cannot), and reflections never feed reports. Links are allowed only to classes, sessions and learners the author leads when writing. Notes are archived, never deleted. Writes go through `lms.save_teacher_reflection` (optimistic lock on edit) and `lms.archive_teacher_reflection`; `lms_api` has no access.
- `20261221000001_learner_reports.sql` — **Pending, local only.** Depends on `20261220000001`. Adds `lms.learner_reports` and `lms.report_events`. The backend assembles a draft for one enrolment and period from existing records (attendance as context, projects per criterion, competencies and values kept separate, goals) and stores the sections with a snapshot of the source evidence. Audiences: `teacher` (detailed) and `parent` (plain language, with a conversation prompt). The lead teacher edits, adds their own comment and submits; only a verified administrator releases or returns it with a note. Released reports never change; the next report is a new version linked to the previous one. One report in progress per enrolment and audience. Teacher reflections are never used. Parent-facing display is not built yet. `lms_api` has no access.
- `20261222000001_activities_assignments_submissions.sql` — **Pending, local only.** Depends on `20261221000001`. Adds the activity library (`lms.activities` with a private, autosaved draft; immutable `lms.activity_versions`; three Jjenga Code templates), `lms.assignments` (an exact activity version assigned to a class) and `lms.submissions` (numbered attempts; review with feedback and next step, or a revision request that keeps earlier attempts), plus `lms.activity_events`. Block JSON follows contract v1 and is validated by the backend (`app/modules/activities/domain/blocks.py`). Published activities and templates are shared with every active teacher; drafts only with their owner. Until the learner portal exists, the lead teacher records submissions on the learner's behalf. No learner code is executed. All access goes through `SECURITY DEFINER` functions; `lms_api` has no access.
- `20261223000001_live_classes.sql` — **Pending, local only.** Depends on `20261222000001`. Adds `lms.live_rooms` (one online room per class session: an https meeting link, status ready → open → ended, optional recording link) and `lms.live_room_events`. Only the class's lead teacher or an administrator can set, start (on the session's day) or end a room. Attendance is still taken in the register; joining records nothing. The `bigbluebutton` provider is reserved and refused by the backend until a server is configured. `lms_api` has no access.
- `20261224000001_parent_portal.sql` — **Pending, local only.** Depends on `20261223000001`. Adds `lms.guardian_invitations` (single-use family portal links; only a SHA-256 hash of the token is stored; a new link revokes older ones). An administrator can invite a guardian only after a verified relationship with record access, and confirms the guardian's identity (with a note) if it was not confirmed before. `lms_api` may preview an invitation (first names and a masked email) and accept it, which creates an active parent account attached to the guardian profile in one transaction. Parent reads (`parent_children`, `parent_child_view`, `parent_applications`) require a verified relationship with record access and return only held-session attendance, upcoming sessions and live links, reviewed work with feedback and released parent reports — never observations, rubric judgments or drafts.
- `20261225000001_notifications.sql` — **Pending, local only.** Depends on `20261224000001`. Adds `lms.notifications` (one message to one person: in-app inbox when they have an account, email when they have an address), `lms.email_suppressions`, `lms.notification_preferences` and `lms.email_delivery_events`. Triggers write messages in the same transaction as the event: application received / offered / not offered, records open, live class started; the backend queues invitation emails with the link encrypted, and a trigger wipes it when the invitation is replaced or used. The backend dispatcher (`claim_notification_emails`, `mark_notification_sent`, `mark_notification_failed`) and the signed provider webhook (`record_email_delivery_event`, idempotent; bounces and complaints suppress the address) run over `lms_portal` without a user session. Signed-in users read only their own inbox and set their own email preferences. `lms_api` has no access. See `docs/operations/notifications.md`.
- `20261226000001_learner_sign_in.sql` — **Pending, local only.** Depends on `20261225000001`. Adds `lms.learner_logins` (one sign-in per child: username, picture PIN for ages 6–8 or password for 9–17, active or paused). Only a verified guardian with record access can switch a child's sign-in on (`create_learner_login`, after the backend creates the identity at `<username>@<LMS_LEARNER_LOGIN_DOMAIN>`), pause or resume it (pausing suspends the account and ends its sessions at once), or start a reset (`begin_learner_secret_reset`, which also ends sessions). The child's account has only the learner role and is attached to their learner profile; `learner_home` returns their classes, upcoming sessions and recent feedback. `lms_api` has no access.
- `20261227000001_learner_portal_core.sql` — **Pending, local only.** Depends on `20261226000001`. The student portal core. A signed-in learner sees only assignments for their own active enrolments (`learner_assignments`, `learner_assignment` — the backend strips answer keys before sending blocks), autosaves a draft (`lms.learner_drafts`), hands work in (`learner_submit`, same revision rule as teachers: one attempt until the teacher asks for a better version), keeps up to 10 open goals (`lms.learner_goals`) next to teacher next steps, and tells the story of reviewed work (`lms.portfolio_items`). `lms.learning_events` records how the learner works (opened, answer changed or checked, submitted, feedback viewed, time spent, shared device) for the later learning engine; `purge_learning_events()` deletes rows older than 12 months and the backend runs it daily. All functions are for `lms_portal`; `lms_api` has no access.
- `20261228000001_skill_framework.sql` — **Pending, local only.** Depends on `20261227000001`. Each program's skill framework, built from scratch by its teachers: `lms.program_skills` in five areas (technical, creative, communication, business, teamwork), optionally building on an earlier skill (no loops). Any teacher of the program proposes an add, edit, merge or retire (`propose_skill_change`); the program's lead teacher (lead of a class in it) or an administrator approves or rejects with a reason (`decide_skill_change`), and their own changes apply at once. Every change stays in `lms.skill_changes`. Renaming keeps the skill id; merging marks the old skill merged, moves its tags, and `resolve_skill` follows merges so learners' history stays attached. `lms.activity_skill_tags` links an activity, or one block in it, to skills from one program's framework (`set_activity_skill_tags`); templates can be tagged without editing them. `admin_skill_meeting_view` gives the administrator coverage per class, skills with no activity, pending changes with proposer, stuck learners per skill (counts only) and content added since the last meeting recorded with `record_skill_meeting` (`lms.skill_meetings`). All for `lms_portal`; `lms_api` has no access.

Apply migrations through the Supabase dashboard SQL editor, the Supabase CLI,
or `psql` connected as the migration owner. Do not create parallel Alembic or
ORM auto-create histories.

## Development seed data

`seed-development.sql` inserts example programs as **draft** with applications
disabled. It is not a migration and must not be applied in production.

`seed-admin-portal-local.sql` is a **local-only** follow-on seed for administrator
portal and public featured-program walkthroughs. It publishes the homepage camp
slug and opens one pathway program for catalogue testing. Do **not** apply it to
hosted Supabase.

Always apply the seed script using a **maintenance or migration owner connection**,
not the restricted FastAPI runtime connection (`lms_api` / `lms_fastapi`):

```powershell
# Run as migration owner (has INSERT privileges on lms.programs):
psql "$LMS_MIGRATION_DATABASE_URL" -f supabase/seed-development.sql
# Local portal/featured-program follow-on (never hosted Supabase):
psql "$LMS_MIGRATION_DATABASE_URL" -f supabase/seed-admin-portal-local.sql
```

> **Note on Application Windows:**
> Publishing seed programs (`SET status = 'published', applications_enabled = true`)
> does **not** override their future application windows (`applications_open_at` is in
> November 2026). Attempting public submissions prior to `applications_open_at` will
> be rejected by database RLS and the application repository.

To test the public application submission flow in development while keeping the
seed file safe and reproducible, explicitly shift the window on a single program:

```sql
UPDATE lms.programs
SET status = 'published',
    applications_enabled = true,
    applications_open_at = now() - interval '1 hour',
    applications_close_at = now() + interval '30 days'
WHERE slug = 'saturday-coding-club-jan-2027';
```

To restore the program to default seed state after testing:

```sql
UPDATE lms.programs
SET status = 'draft',
    applications_enabled = false,
    applications_open_at = '2026-11-15 06:00:00+03',
    applications_close_at = '2027-01-05 23:59:59+03'
WHERE slug = 'saturday-coding-club-jan-2027';
```

## Verification

After applying the migration, verify:

1. **Schema isolation**: `SELECT * FROM lms.programs;` works as the migration
   owner but fails as `anon` or `authenticated`.
2. **RLS enforcement**: Connect as `lms_api` and confirm that only published
   programs are visible, and draft/archived programs return no rows.
3. **Column-level grants and receipt scoping**: `lms_api` can select only non-personal receipt fields
   (`id`, `idempotency_key`, `request_fingerprint`, `program_id`, `status`, `submitted_at`, `reference`)
   on `enrolment_applications`, scoped strictly by the current request's `idempotency_key`. Direct queries for personal contact details are rejected by PostgreSQL column-level security.
4. **Submission availability & audit RLS**: `lms_api` can insert an application only if the program
   is published, applications are enabled, and the submission timestamp is within the open/close window.
   Audit event insertion requires `event_type = 'submitted'` and `actor_id IS NULL`.
5. **No mutation**: `lms_api` cannot execute `UPDATE` or `DELETE` on applications or audit events.
6. **Trigger**: Update a program row and confirm `updated_at` changes automatically.

These checks require a live Supabase connection. The backend readiness endpoint
returns HTTP 503 until credentials and TLS verification are configured.

## Open decisions

Add constraints, indexes, transactions, role grants and RLS tests alongside the
schema. `seed.sql` is reserved for reference data shared across environments.
Backups, restoration and retention policies need definition and verification.

The project selects **Supabase PostgreSQL and Supabase Auth** (see ADR `0003-supabase-auth-and-server-sessions.md`). Supabase Storage and Edge Functions are not selected. FastAPI remains the sole backend and session authority; the browser never queries PostgREST or holds Supabase tokens directly.
