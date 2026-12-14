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
