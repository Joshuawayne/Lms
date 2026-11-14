# System overview

One repository contains one Nuxt frontend and one FastAPI backend. FastAPI connects
directly to Supabase PostgreSQL and uses Supabase Auth for identity verification.
Nuxt provides rendering, navigation, components and client state; FastAPI owns LMS
rules, account approval, permissions, server-managed sessions and internal API contracts.

The backend is a modular monolith. Each business module has domain, application,
API and infrastructure boundaries. The composition root supplies concrete adapters.
Background workers will reuse application use cases when durable job delivery is chosen.

Authentication uses Supabase Auth behind a narrow server-side adapter (`app.modules.identity`).
The browser receives an opaque `HttpOnly` session cookie managed by FastAPI and stored as a
SHA-256 hash in PostgreSQL (`lms.application_sessions`), while provider tokens are encrypted
server-side with Fernet. Portal database queries execute under a dedicated restricted role
(`lms_portal`) with transaction-local RLS scoping, separate from the public catalogue role
(`lms_api`). See ADR `0003-supabase-auth-and-server-sessions.md`.

Permanent family records are anchored in `lms.guardian_profiles` and `lms.learner_profiles`,
with authority verified per-relationship through `lms.guardian_learner_links` and audited
via `lms.guardian_authority_checks`. Learner profiles can exist without an authentication login,
and account links enforce strict 1:1 mapping. Admissions history in `lms.enrolment_applications`
is preserved as historical snapshots, explicitly linkable to permanent profiles upon admission.
Document versioning and consent management (`lms.legal_documents`, `lms.legal_document_versions`,
`lms.consent_purposes`, `lms.document_acceptances`, `lms.guardian_consents`, `lms.consent_events`)
provide immutable wording tracking, anonymous application consent capture, and child-specific
purpose consent and withdrawal history under fail-closed RLS.

The operational Administrator Portal (`/admin`, `/admin/guardians`, `/admin/learners`,
`/admin/applications`, `/admin/programs`, `/admin/consents`, `/admin/account`) runs under a
dedicated named Nuxt layout (`layouts/admin.vue`) with fail-closed security gating enforcing
active administrator role and AAL2 multi-factor assurance. Family operations support URL-persisted
pagination/filters, client-supplied UUIDv4 idempotency keys, microsecond-precision optimistic
locking via `expected_updated_at`, 1:1 account attachment (`/account-attachment`), and audited
guardian authority verification (`/guardian-learner-links/{id}/decisions`) with `expected_status`
concurrency protection. Application reviews connect to profile matching (`/profile-match`) with
authoritative counts across applications, learner profiles, and enrolments.

The custom activity builder/player shares versioned block contracts. A registry
maps supported block types to their editor/renderer implementation. Activity
definitions, published versions, assignments and attempts are distinct concepts.

Private object storage, durable jobs and production hosting remain pending decisions.
Their reserved directories do not represent selected providers. BigBlueButton and
Gotenberg will have server-side adapters. Blockly belongs in the activity UI; safe
code execution requires a separate resource-limited execution boundary.
