# Jjenga Code — Administrator Portal Milestone Verification Report

## Executive Summary

The first operational Jjenga Code Administrator Portal has been implemented, connected to FastAPI, and verified in `C:\LearningManagementSystem`.

The system strictly adheres to Clean Architecture, SOLID principles, and Nuxt 4 (`nuxt@4.6.3` with Nitro 2.13.5, Vite 8.3.5, Vue 3.5.44) / FastAPI design system conventions. All administrative views are served under a dedicated named Nuxt layout (`layouts/admin.vue`) with a navy sidebar (`#0F172A` / `#0B132B`), light content surfaces (`#F8FAFC`), purple primary actions (`#6366F1`), Sora + DM Sans typography, responsive mobile drawer, and fail-closed security gating requiring active administrator credentials with verified AAL2 multi-factor assurance.

---

## Architecture & SOLID Boundary Map

```mermaid
flowchart TD
    subgraph Frontend["Nuxt 4 Frontend - nuxt@4.6.3 (Port 3000)"]
        AL["Named Layout: layouts/admin.vue"]
        AM["Route Middleware: middleware/admin.ts"]
        AP1["/admin (Overview Dashboard)"]
        AP2["/admin/guardians & /admin/guardians/[id]"]
        AP3["/admin/learners & /admin/learners/[id]"]
        AP4["/admin/applications & /admin/applications/[id]"]
        AP5["/admin/programs (Catalogue)"]
        AP6["/admin/consents (Audit Ledger)"]
        AP7["/admin/account (Security & Session)"]
        PINIA["Pinia Stores: authSession & $api client"]
        
        AL --> AP1 & AP2 & AP3 & AP4 & AP5 & AP6 & AP7
        AM --> AL
        AP1 & AP2 & AP3 & AP4 & AP5 & AP6 & AP7 --> PINIA
    end

    subgraph Backend["FastAPI Backend (Port 8000)"]
        MW["Middleware: CORS + Request Context + Submission Protection + Exceptions"]
        ROUTER["Modules Router: People & Identity & Programs"]
        CMD["Commands & Use Cases (Application Layer)"]
        PORTS["Ports / Interfaces (Port Contracts)"]
        PG["PostgreSQL Adapters (Infrastructure Layer)"]
        RM["Row Mappers: row_mappers.py"]
        QB["Query Builders: query_builders.py"]

        PINIA -->|"HTTP + Cookies + CSRF"| MW
        MW --> ROUTER
        ROUTER --> CMD
        CMD --> PORTS
        PORTS --> PG
        PG --> RM
        PG --> QB
    end

    subgraph Database["Isolated Local PostgreSQL (Port 5433)"]
        DB[(lms_test DB: RLS & Restricted Roles)]
        PG -->|"psycopg3 (lms_portal session-scoped)"| DB
    end
```

---

## 1. Targeted Quality & Security Hardening

### SonarQube S2115 & Isolated Cluster Password Authentication
- **Vulnerability**: SonarQube S2115 identified hardcoded database connections with empty credentials in `scripts/verify_walkthrough_db.py`. Analysis revealed that `.local_pg/pg_hba.conf` had `trust` authentication enabled on `127.0.0.1/32` and `::1/128`, permitting unauthenticated TCP connections to the isolated test cluster.
- **Resolution**:
  1. Updated `pg_hba.conf` to enforce `scram-sha-256` password authentication for all local IPv4 and IPv6 TCP socket connections.
  2. Set password authentication on the isolated cluster (`ALTER ROLE postgres WITH PASSWORD 'postgres_test_password'`).
  3. Supplied credentials securely through local test configuration (`backend/.env`: `LMS_TEST_MAINTENANCE_DATABASE_URL=postgresql://postgres:postgres_test_password@127.0.0.1:5433/postgres`).
  4. Refactored `scripts/verify_walkthrough_db.py` and `scripts/seed_walkthrough.py` to remove hardcoded connection strings and reuse `support/database_target.py` (`resolve_target()`, `verify_target()`, `maintenance_url_for()`).
  5. Confirmed unauthenticated TCP attempts are rejected with `psycopg.OperationalError: connection failed: fe_sendauth: no password supplied`.
  6. Preserved hosted Supabase production authentication, MFA, and verified TLS (`aws-0-eu-west-1.pooler.supabase.com`).

### People Repository Refactoring & Complexity Reduction
- **Single Responsibility Separation**:
  - Extracted row mapping logic from `PostgresFamilyPortalRepository` into dedicated module `backend/app/modules/people/infrastructure/row_mappers.py` (`map_guardian_profile_summary`, `map_learner_profile_summary`, `map_guardian_learner_link`, `map_consent_record`, etc.).
  - Extracted query filtering and projection logic into `backend/app/modules/people/infrastructure/query_builders.py` (`build_application_filter`, `build_programs_filter`, `build_metrics_query_and_params`).
- **Control Flow & Pythonic Simplifications**:
  - Simplified nested conditionals (resolving `SIM102`) across repository and validation layers.
  - Documented psycopg array adapter semantics: converting tuples to Python lists is required when passing sequence arguments to PostgreSQL `= ANY(%s)` because psycopg adapts `list` to array literals (`{...}`) and `tuple` to composite record literals (`(...)`).
- **Domain Invariants**:
  - Enforced explicit choices for `can_access_records`, `can_pickup`, and `can_authorize_medical` when `decision == AuthorityCheckDecision.VERIFIED` in `RecordAuthorityDecisionCommand` and `RecordAuthorityDecisionRequest`.

---

## 2. Dedicated Admin Workspace & Navigation

- **Layout**: `frontend/app/layouts/admin.vue`
- **Sidebar**: Deep navy sidebar (`#0F172A`), brand retro logo, route active states, standing badge (`AAL2 Verified`), idle expiry warning (`< 5m`), and desktop/mobile responsiveness.
- **Drawer**: Focus-trapped, keyboard-accessible (ESC key listener) mobile navigation drawer with backdrop blur.
- **Fail-Closed Gate**: Unauthenticated visitors or sessions without AAL2 MFA see a dedicated `admin-access-denied` panel rather than a broken shell, satisfying automated Playwright contract probes while subroutes enforce strict route middleware.
- **Mobile Card View**: Overview recent applications incorporate a dedicated mobile layout (`data-testid="recent-applications-mobile"`, `block sm:hidden`) ensuring application reference, learner name, program, status badge, and `Review →` link are immediately visible without horizontal scrolling.

---

## 3. Working Family Workflows

### Guardian Management (`/admin/guardians`, `/admin/guardians/[id]`)
- **Listing**: URL-persisted search, identity verification filters, account attachment filters, and pagination (default 20, max 100).
- **Creation**: Idempotent creation via client-supplied UUIDv4 `idempotency_key` in the request body. Supports creation without requiring an attached auth account.
- **Detail & PATCH**: Microsecond-precision optimistic locking sending `expected_updated_at`. Clean field updates and audit notes.
- **Account Attachment**: Connects to `POST /api/v1/admin/guardians/{id}/account-attachment` using active account selection from `/api/v1/admin/accounts`.

### Learner Management (`/admin/learners`, `/admin/learners/[id]`)
- **Listing**: URL-persisted search, account attachment filter, pagination.
- **Creation**: Idempotent creation via UUIDv4 `idempotency_key`. Supports personal facts, emergency contact notes, and support accommodations notes.
- **Detail & PATCH**: Microsecond-precision optimistic locking via `expected_updated_at`.
- **Authority Decisions**: Dedicated `Record Authority Decision Modal` calling `POST /api/v1/admin/guardian-learner-links/{link_id}/decisions`:
  - Concurrency guard: sends `expected_status`.
  - Explicit permissions: checkboxes for `can_access_records`, `can_pickup`, and `can_authorize_medical`.
  - Adult transition safeguard: enforces `adult_authorization_evidence` when learner is 18+ or unknown DOB.
- **Consent History**: Complete child-specific consent audit table showing purpose, category, grant/withdrawal status, and timestamp.

---

## 4. Application Inbox & Program Catalogue

### Application Inbox (`/admin/applications`, `/admin/applications/[id]`)
- **Listing**: Search by reference, guardian name, or learner name. Filters by status (`submitted`, `under_review`, `approved`, `rejected`, `withdrawn`). Status and match status badges.
- **Detail & Review**:
  - Full submission snapshot (program, guardian facts, learner facts, notes).
  - Profile matching modal calling `POST /api/v1/admin/applications/{id}/profile-match`.
  - Legal document acceptance review displaying SHA-256 document digests.
  - Bound child consent decisions audit.

### Program Catalogue (`/admin/programs`)
- **Listing**: Displays all programs for global administrators or scoped programs for program-scoped administrators.
- **Metrics**: Authoritative capacity, application counts, and enrolment counts per program.

### Program & Dashboard Metric Source Queries & Distinctions
- **`Capacity`**: `p.max_enrolments AS capacity` directly on `lms.programs`. Defines cohort capacity ceiling.
- **`Applications`**: `(SELECT count(*) FROM lms.enrolment_applications ea WHERE ea.program_id = p.id) AS applications_count`. Counts all candidate submissions across all statuses (`submitted`, `under_review`, `approved`, `rejected`, `waitlisted`).
- **`Approved applications` / `Admissions`**: `(SELECT count(*) FROM lms.enrolment_applications ea WHERE ea.program_id = p.id AND ea.status = 'approved') AS enrolments_count`. Counts candidates who have received formal placement approval, strictly decoupling prospective applicants from admitted learners.
- **`Learner profiles`**: `(SELECT count(*) FROM lms.learner_profiles) AS learner_total`. Counts permanent institutional identity entities.
- **`Guardian profiles`**: `(SELECT count(*) FROM lms.guardian_profiles) AS guardian_total`. Counts permanent guardian identity records.
- **`Enrolments`**: Strictly reserved for active course enrolment table records, avoiding conflation with applicant counts.

### Hosted Migration Status
- Do **not** apply `20261102000001_identity_sessions_and_portal_access.sql` to hosted Supabase: accounts/sessions for admin login are already present.
- Migration `supabase/migrations/20261106000001_family_foundation_and_consent.sql` remains **UNAPPLIED** to hosted Supabase (pending; local-test only until an explicit apply decision).
- Hardening retained in the pending file before any future hosted apply: first-time guardian verification fails closed when permission choices are omitted; portal mutation receipts stay unique on `(account_id, idempotency_key)` only (not a global retry-key unique).
- Development and verification run cleanly against the isolated PostgreSQL test cluster at `127.0.0.1:5433` (`.local_pg`, `lms_test`).

### Administrator Security & Settings (`/admin/account`)
- **Posture**: Account email, role assignments, MFA assurance level (AAL2), session identifier, idle expiry, and absolute expiry.
- **Sign-Out**: Local session sign-out or global sign-out revoking all active sessions across devices.

---

## 5. Backend Quality & Verification Evidence

### Receipt Isolation Across Distinct Accounts
- In `supabase/migrations/20261106000001_family_foundation_and_consent.sql`, `lms.portal_mutation_receipts` is keyed by `PRIMARY KEY (account_id, idempotency_key)` only — never a globally unique retry key — so RLS account filtering and uniqueness stay aligned.
- Verified in `test_mutation_idempotency_conflicts_and_concurrent_precondition_failures`:
  - Administrator 1 and Administrator 2 submit distinct mutations using the identical UUIDv4 idempotency key.
  - Both requests succeed with `201 Created` returning distinct resource IDs.
  - Replays by Administrator 1 return Administrator 1's entity; replays by Administrator 2 return Administrator 2's entity, proving complete account-scoped receipt isolation.

### Explicit Authority Decision Permissions
- In SQL: `lms.record_guardian_authority_decision` asserts that the first transition into `verified` requires non-null `p_can_access_records`, `p_can_pickup`, and `p_can_authorize_medical`, raising `CheckViolation` (`23514`). Omitted choices fail closed (`can_access_records` defaults deny, never grant).
- In API: Pydantic model validation on `RecordAuthorityDecisionCommand` and `RecordAuthorityDecisionRequest` asserts that when `decision == AuthorityCheckDecision.VERIFIED`, all three boolean permission fields must be non-null, rejecting missing fields with `422 Unprocessable Content`.
- Verified in `test_guardian_link_audit_enforcement_and_decision_recording` (SQL `23514` check) and `test_admin_and_parent_portal_end_to_end_family_authority_and_consent_workflows` (API `422` check).

### Safe 503 Outage Protection
- Verified in `test_database_error_classification_connectivity_outage_returns_503_problem_details`:
  - Operational connectivity failures raise `PeopleServiceUnavailableError`.
  - HTTP layer responds with `503 Service Unavailable`, `Retry-After: 5`, and `Cache-Control: no-store, private`.
  - Raw driver errors (`psycopg`, connection strings, server IPs) are sanitized and never leaked to callers.

---

## 6. Verification & Quality Gates

| Verification Suite | Command | Result | Details |
| :--- | :--- | :---: | :--- |
| **Backend Ruff Linter** | `uv run --project backend ruff check backend/app` | **PASS** (exit 0) | Clean formatting & imports across all source files |
| **Import Architecture Linter** | `uv run --project backend lint-imports --config backend/pyproject.toml` | **PASS** (exit 0) | 2 contracts kept, 0 broken, 187 files analyzed |
| **Strict Mypy Type Checker** | `uv run --project backend mypy --config-file .mypy.ini backend/app` | **PASS** (exit 0) | Success: 0 issues in 157 source files |
| **Complete DB Suite (55 tests)** | `uv run --project backend pytest backend/tests/integration/database -v` | **PASS** (exit 0) | 55 passed in 64.12s (includes safe 503, mutation receipts, explicit guardian decisions) |
| **Family Workflows DB Tests** | `uv run --project backend pytest -v backend/tests/integration/database/test_family_and_consent_workflows_database.py` | **PASS** (exit 0) | 10 passed in 38.08s |
| **Family Foundation DB Tests** | `uv run --project backend pytest -v backend/tests/integration/database/test_family_and_consent_database.py` | **PASS** (exit 0) | 16 passed in 18.58s |
| **OpenAPI & Frontend Types** | `npm run contracts:check` | **PASS** (exit 0) | FastAPI schema snapshot & frontend types synchronized |
| **Nuxt Typecheck** | `npm run typecheck --prefix frontend` | **PASS** (exit 0) | 0 TypeScript errors |
| **Frontend Production Build** | `npm run build --prefix frontend` | **PASS** (exit 0) | Nuxt 4 (nuxt@4.6.3), Nitro 2.13.5, Vite 8.3.5, Vue 3.5.44 |
| **Playwright Auth & Entry E2E** | `npx playwright test tests/e2e/authentication/portal-auth-and-admin-entry.spec.ts` | **PASS** (exit 0) | 3 passed (fail-closed gate, pending approval, MFA aal2) |
| **Live DB Browser Walkthrough** | `npx playwright test tests/e2e/admin/portal-database-walkthrough.spec.ts` | **PASS** (exit 0) | 1 passed (full lifecycle, profile match, 409 conflict, PostgreSQL assertions) |
| **Playwright Complete Suite** | `npx playwright test` | **PASS** (exit 0) | 25 passed in 2.0m (all 20 visual screens + auth + walkthrough) |

---

## 7. Visual Evidence & Responsive Screen Gallery

### Overview Dashboard (`/admin`)
| Desktop View | Mobile View |
| :--- | :--- |
| ![Admin Dashboard Desktop](docs/evidence/screenshots/admin-dashboard-desktop.png) | ![Admin Dashboard Mobile](docs/evidence/screenshots/admin-dashboard-mobile.png) |

### Guardian Directory & Detail (`/admin/guardians`, `/admin/guardians/[id]`)
| Directory View | Detail & Profile View |
| :--- | :--- |
| ![Admin Guardians Directory](docs/evidence/screenshots/admin-guardians-desktop.png) | ![Admin Guardian Detail](docs/evidence/screenshots/admin-guardian-detail-desktop.png) |

### Learner Directory & Detail (`/admin/learners`, `/admin/learners/[id]`)
| Directory View | Detail & Authority View |
| :--- | :--- |
| ![Admin Learners Directory](docs/evidence/screenshots/admin-learners-desktop.png) | ![Admin Learner Detail & Authority](docs/evidence/screenshots/admin-learner-detail-desktop.png) |

### Application Inbox & Detail Review (`/admin/applications`, `/admin/applications/[id]`)
| Application Inbox | Review & Profile Matching |
| :--- | :--- |
| ![Admin Application Inbox](docs/evidence/screenshots/admin-applications-desktop.png) | ![Admin Application Review & Profile Match](docs/evidence/screenshots/admin-application-detail-desktop.png) |

### Program Catalogue (`/admin/programs`)
| Desktop Catalogue | Mobile Catalogue |
| :--- | :--- |
| ![Admin Program Catalogue Desktop](docs/evidence/screenshots/admin-programs-desktop.png) | ![Admin Program Catalogue Mobile](docs/evidence/screenshots/admin-programs-mobile.png) |

### Consents Ledger (`/admin/consents`)
| Desktop Consents | Mobile Consents |
| :--- | :--- |
| ![Admin Consents Desktop](docs/evidence/screenshots/admin-consents-desktop.png) | ![Admin Consents Mobile](docs/evidence/screenshots/admin-consents-mobile.png) |

### Administrator Security & Settings (`/admin/account`)
| Desktop Settings | Mobile Settings |
| :--- | :--- |
| ![Admin Account Desktop](docs/evidence/screenshots/admin-account-desktop.png) | ![Admin Account Mobile](docs/evidence/screenshots/admin-account-mobile.png) |
