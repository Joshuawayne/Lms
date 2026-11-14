# Jjenga Code — Supabase Auth Milestone Verification Report

**Date:** 2026-11-02  
**Baseline Git Revision:** `f0d0f6e1562aa469a1ad311ea0ab84485fbf5ecd`  
**Workspace:** `C:\LearningManagementSystem`  
**Status:** **IN PROGRESS — RESOLVED SESSION FINDINGS & GATES PASSED; HOSTED DATABASE & REAL FLOW AWAITING OPERATOR SETUP**

---

## 1. Executive Summary

The Jjenga Code Supabase Auth milestone implements a secure, hybrid session model in accordance with **ADR 0003**:
- Primary authentication, TOTP MFA enrolment/verification, and password handling are delegated to **Supabase Auth (GoTrue)**.
- Public credentials and provider refresh tokens never reach the browser; they are encrypted server-side with AES-128-CBC (`Fernet`) and stored in PostgreSQL (`lms.application_sessions`).
- Browsers receive an `httpOnly`, `SameSite=Lax`, secure application session cookie (`jjenga_session`) accompanied by an independent CSRF cookie (`jjenga_csrf`) validated on all mutating requests.
- All protected portal routes enforce fail-closed authorization checking account standing (`active`, `pending_approval`, `suspended`, `revoked`), assigned role, and Authenticator Assurance Level (`aal2` required for administrators).
- Single-instance and multi-instance concurrency coordination is enforced using PostgreSQL row-level locks (`SELECT ... FOR UPDATE` with monotonic `provider_refresh_generation`).
- All critical security findings (MFA session rotation races after revocation, stale provider fact reconciliation during authorization, and sign-out resiliency during provider outages) have been implemented and validated with regression test suites.

---

## 2. Actual Implemented Routes and Migration Files

### 2.1 Database Migrations
- `supabase/migrations/20261028000001_programs_and_applications.sql` — Programs and enrolment applications schema and initial policies.
- `supabase/migrations/20261029000001_scope_application_receipts.sql` — Application receipt RLS scoping.
- `supabase/migrations/20261102000001_identity_sessions_and_portal_access.sql` — **(Auth Migration)**
  - Tables: `lms.accounts`, `lms.account_role_assignments`, `lms.application_sessions`, `lms.identity_audit_events`, `lms.auth_rate_limits`.
  - Roles: `lms_portal` (nologin schema role created by the migration). Note: the login role `lms_portal_fastapi` is provisioned separately by the operator and granted `lms_portal`.
  - Row Level Security: Policies on `accounts`, `account_role_assignments`, `application_sessions`, `identity_audit_events`, and `auth_rate_limits` scoped strictly to transaction-local `lms.session_token_hash`, `lms.account_id`, `lms.supabase_user_id`, or `lms.rate_limit_key`.
  - Constraints: UUID primary keys, foreign keys, status checks, non-negative rate limit counters, and monotonic provider refresh generation.

### 2.2 Implemented HTTP API Routes
- `GET  /api/v1/auth/csrf` — Issues pre-session or session-bound CSRF token and sets `jjenga_csrf` cookie (`no-store, private`).
- `POST /api/v1/auth/sign-in` — Validates credentials against Supabase Auth, initializes local session, sets `jjenga_session` cookie, and reports standing.
- `POST /api/v1/auth/mfa/totp/enrol` — Enrolls a TOTP factor with Supabase Auth and returns authenticator URI and QR data.
- `POST /api/v1/auth/mfa/totp/verify` — Verifies 6-digit TOTP code, escalates session to `aal2`, rotates session token and CSRF token, and updates audit ledger.
- `POST /api/v1/auth/sign-out` — Performs local (`local`) or global (`global`) sign-out, revokes database sessions, and clears cookies.
- `GET  /api/v1/me` — Returns authenticated user profile, verified standing, assigned roles, MFA state, and granted capabilities.
- `GET  /api/v1/admin/entry` — Fail-closed administrator portal gateway enforcing `account_status == active`, `role == administrator`, and `aal == aal2`.

---

## 3. Verification Results Matrix

| Gate | Check / Suite | Target | Result | Exit Code | Evidence / Notes |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **Backend Unit & Integration** | Non-database Backend Suite | Unit & API Tests | **PASS** | `0` | 64 passed in 2.15s (`uv run --project backend pytest backend/tests --ignore=backend/tests/integration/database`). |
| **Isolated Database Suite** | Native PostgreSQL 17 Suite | `127.0.0.1:5433/lms_test` | **PASS** | `0` | 29 passed in 14.21s (`$env:LMS_REQUIRE_DATABASE_TESTS="1"; uv run --project backend pytest backend/tests/integration/database`). Covers RLS scopes, `lms_portal` privilege restrictions, row locking, session rotation, rate limiting, and first-admin bootstrap. |
| **Backend Code Quality** | Ruff Lint | `backend/`, `scripts/` | **PASS** | `0` | All checks passed (`uv run --project backend ruff check backend scripts`). |
| **Backend Code Quality** | Ruff Format Check | `backend/`, `scripts/` | **PASS** | `0` | 167 files verified (`uv run --project backend ruff format --check backend scripts`). |
| **Backend Typing** | Mypy Strict | `backend/app` | **PASS** | `0` | Success: no issues found in 145 source files (`uv run --project backend mypy backend/app`). |
| **Architecture Boundaries** | Import Linter | `backend/app` | **PASS** | `0` | 2 contracts kept, 0 broken across 174 files and 255 dependencies (`uv run --project backend lint-imports --config backend/pyproject.toml`). |
| **API Contracts** | OpenAPI Export & TS Generation | `frontend/app/api/generated/types.ts` | **PASS** | `0` | Generated schema and types match FastAPI router contracts (`node scripts/verify-contracts.mjs`). |
| **Frontend Code Quality** | ESLint | `frontend/` | **PASS** | `0` | Zero errors or warnings (`npm run lint --prefix frontend`). |
| **Frontend Unit Tests** | Vitest Run | `frontend/tests/unit` | **PASS** | `0` | 6 test files, 29 tests passed in 1.77s (`npm run test --prefix frontend`). |
| **Frontend Production Build** | Nuxt & Nitro Build | `frontend/.output` | **PASS** | `0` | Production build complete (4.06 MB / 958 kB gzip) (`npm run build --prefix frontend`). |
| **Playwright Auth E2E** | Chromium E2E Suite | Mocked API Fixtures | **PASS (FIXTURE)** | `0` | 4 passed in 20.0s (`portal-auth-and-admin-entry.spec.ts` [3 tests] + `development-connection.spec.ts`). Note: intercepts API calls and returns mock fixtures; validates frontend UI and client routing, not hosted Supabase. |
| **Two-App API Test** | Shared Refresh & Sign-out | In-Memory Repository | **PASS (IN-MEMORY)** | `0` | `test_two_api_instances_share_sessions_refresh_and_revocation` passes with shared in-memory repository; proves multi-client concurrency semantics prior to production deployment. |
| **Live Supabase Auth** | JWKS & Protocol Probe | Live Configured Supabase | **PASS** | `0` | Live JWKS retrieved (ES256 key `194f717d-1c2a-4afa-b617-392f8d4e1ff0`). Invalid sign-in and fake admin UUID safely rejected with `InvalidCredentialsError`. |
| **Hosted Database Schema** | Migration 3 Verification | `aws-0-eu-west-1.pooler.supabase.com` | **NOT RUN / PENDING** | — | Confirmed: Hosted database currently contains only migrations 1 & 2 (`programs`, `enrolment_applications`, `application_audit_events`). Roles `lms_portal` and `lms_portal_fastapi` do not exist yet. |
| **Configuration Check** | Typed Settings Inspection | `backend/.env` | **PARTIAL** | `0` | Typed validation is VALID; `LMS_PORTAL_DATABASE_URL` and `LMS_PUBLIC_APP_URL` are missing for live portal runtime. |
| **Real Browser → Supabase Acceptance Flow** | End-to-End Live Auth Flow | Live Frontend & Hosted Supabase | **BLOCKED** | — | Blocked pending hosted operator execution of Migration 3, role creation, and environment variable configuration. |

---

## 4. Resolution of Security & Architectural Findings

### 4.1 Fix MFA Session Rotation After Revocation
- **Finding:** In `rotate_session_for_mfa`, updating the old session status did not verify whether the update affected a row before inserting a new elevated session. An in-flight MFA verification finishing after an account session revocation or expiration could improperly create a new active AAL2 session.
- **Resolution:**
  - In `backend/app/modules/identity/infrastructure/postgres.py`, `rotate_session_for_mfa` executes an atomic conditional `UPDATE lms.application_sessions SET status = 'revoked', revoked_at = now(), revoked_reason = 'rotated_on_mfa' WHERE id = %(id)s AND token_hash = %(token_hash)s AND status = 'active' AND idle_expires_at > now() AND absolute_expires_at > now() RETURNING id`.
  - If no row is returned (because the session was revoked, expired, or already rotated), it raises `UnauthenticatedError` and prevents creation of any successor session.
  - Re-checks authoritative database standing on `lms.accounts` within the transaction, rejecting revoked (`AccountRevokedError`) or suspended (`AccountSuspendedError`) accounts.
  - Mirrored identically in `InMemoryIdentityRepository`.
  - Tested in native PostgreSQL with separate connections:
    - `test_postgres_rotation_after_revocation_fails_atomically`
    - `test_postgres_concurrent_mfa_rotations_allow_only_one_successor`

### 4.2 Reconcile Fresh Provider Facts Before Authorization
- **Finding:** In `ResolveCurrentUserUseCase`, `AuthorizeAdminPortalEntryUseCase`, and `coordinate_provider_refresh`, authorization previously trusted stored session email-verification and MFA assurance without reconciling updated upstream provider claims.
- **Resolution:**
  - Enforced identity continuity: verified `provider_state.supabase_user_id == account.supabase_user_id == session.supabase_user_id`. A mismatch revokes the local session and fails closed.
  - Reconciled provider email verification: when fresh provider state reports `email_verified=False` (or a change), `update_account_email_verified` synchronizes the authoritative database state.
  - Reconciled provider MFA assurance: if provider reports `aal1` or `not mfa_enrolled`, `demote_session_assurance` demotes the session assurance to AAL1 and clears `mfa_verified_at`, immediately terminating administrator privileges.
  - `AuthorizeAdminPortalEntryUseCase` strictly requires `context.mfa_enrolled`.
  - Tested in:
    - `test_fresh_provider_aal1_demotes_session_assurance_and_blocks_admin`
    - `test_fresh_provider_unverified_email_blocks_admin_entry`
    - `test_postgres_refresh_with_aal1_demotes_session_and_updates_email_verified`

### 4.3 Make Logout Reliable During Provider Failures
- **Finding:** The `/api/v1/auth/sign-out` route previously invoked the standard `_resolve_authenticated_session` dependency, which contacted Supabase Auth before sign-out could execute. Upstream provider outages prevented local session revocation. Furthermore, the frontend Pinia store cleared state on any sign-out response without verifying server confirmation.
- **Resolution:**
  - Added `_resolve_session_for_sign_out` dependency that resolves the local session and verifies CSRF strictly against the local database, without contacting upstream Supabase.
  - In `SignOutUseCase`, local sessions are revoked in the repository first (`local` or `global` scope), ensuring server logout succeeds even if the provider call raises `AuthServiceUnavailableError`.
  - In `frontend/app/stores/authSession.ts`, Pinia state is reset only upon server confirmation (`response.status === 'signed_out'`). Logout errors are preserved and surfaced to the user.
  - In `frontend/app/pages/admin/index.vue`, sign-out errors trigger an alert banner with a "Retry sign out" action instead of silently navigating away.
  - Tested in:
    - `test_sign_out_succeeds_and_revokes_locally_when_provider_fails`
    - `test_sign_out_fails_with_503_and_retains_cookie_when_database_fails`
    - `test_reused_revoked_session_cookie_is_rejected`
    - `test_logout_racing_with_mfa_completion_blocks_elevation`

---

## 5. Architecture & Connection Security

### 5.1 Portal Connection Factory
The portal connection factory (`create_portal_connection_factory` in `backend/app/infrastructure/database/connection.py`) enforces:
1. Least privilege: switches to `SET ROLE lms_portal;` on connection.
2. Full TLS verification: passes `sslmode=verify-full` and `sslrootcert` pointing to `supabase-ca.pem`.
3. Strict isolation: `lms_portal` has `USAGE` only on the `lms` schema, with table access governed by PostgreSQL RLS.

### 5.2 Bootstrap vs Runtime Prerequisites
- **Runtime Requirements:**
  - `LMS_DATABASE_URL` (connecting as `lms_fastapi.<project_ref>`)
  - `LMS_PORTAL_DATABASE_URL` (connecting as `lms_portal_fastapi.<project_ref>`)
  - `LMS_DATABASE_SSLROOTCERT` (path to CA certificate)
  - `LMS_PUBLIC_APP_URL` (`http://127.0.0.1:3000` or production origin)
  - `LMS_SUPABASE_URL` & `LMS_SUPABASE_PUBLISHABLE_KEY`
  - `LMS_AUTH_TOKEN_ENCRYPTION_KEY` (AES-128 Fernet key)
- **Bootstrap-Only Requirements (Operator CLI):**
  - `LMS_MIGRATION_DATABASE_URL` (administrative connection with privileges to apply migrations and bootstrap initial records)
  - `LMS_SUPABASE_SECRET_KEY` (service role key used strictly by `scripts/auth_tools.py bootstrap-first-admin` to fetch verified user attributes from GoTrue Admin API)
  - Explicitly pre-created and email-verified user in Supabase Auth matching the supplied `--email` and `--supabase-user-id`.

---

## 6. Remaining Private Operator Setup Steps

To complete hosted setup and unlock the live browser acceptance flow, the operator must perform the following actions:

### Step 1: Apply Migration 3 to Hosted Supabase
Run the migration using the established tool:
```bash
uv run --project backend python scripts/db_tools.py apply-migration supabase/migrations/20261102000001_identity_sessions_and_portal_access.sql
```
*(Ensure `LMS_MIGRATION_DATABASE_URL` in `backend/.env` points to the hosted maintenance endpoint, or execute the SQL file directly in the Supabase SQL Editor).*

### Step 2: Provision the Restricted Portal Login Role
In the Supabase SQL Editor (or via administrative `psql`), execute:
```sql
CREATE ROLE lms_portal_fastapi WITH LOGIN PASSWORD '<PRIVATE_PORTAL_PASSWORD>';
GRANT lms_portal TO lms_portal_fastapi;
```

### Step 3: Configure Environment Variables in `backend/.env`
Add the portal connection and application origin:
```env
LMS_PORTAL_DATABASE_URL="postgresql://lms_portal_fastapi.sxierwjvvktijfwlctut:<PRIVATE_PORTAL_PASSWORD>@aws-0-eu-west-1.pooler.supabase.com:5432/postgres?sslmode=verify-full"
LMS_PUBLIC_APP_URL="http://127.0.0.1:3000"
```
*(Preserve `LMS_DATABASE_URL`, `LMS_DATABASE_SSLROOTCERT`, and existing keys; percent-encode any special characters in the password).*

### Step 4: Bootstrap the Initial Administrator
1. In the Supabase dashboard (Authentication -> Users), create an administrator user (e.g., `admin@jengacode.tech`) and verify the email.
2. Note the created Supabase User UUID.
3. Run the bootstrap CLI command:
```bash
uv run --project backend python scripts/auth_tools.py bootstrap-first-admin --email admin@jengacode.tech --supabase-user-id <USER_UUID>
```

---

## 7. Real Acceptance Flow Verification (Pending Operator Execution)

Once Steps 1–4 are completed, execute the real end-to-end acceptance flow against the live stack:
- [ ] Correct and incorrect sign-in
- [ ] Pending-approval access denial
- [ ] Suspended and revoked access denial
- [ ] Administrator access denied before MFA
- [ ] Actual authenticator enrolment and TOTP verification
- [ ] Administrator access after successful MFA
- [ ] Session restoration after browser reload
- [ ] Logout and rejection of the old session cookie

**Status:** **AWAITING OPERATOR HOSTED SETUP** (All codebase changes, automated suites, static quality gates, and architecture rules are 100% verified).


