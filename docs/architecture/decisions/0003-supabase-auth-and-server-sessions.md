# 0003: Supabase Auth with FastAPI-Managed Opaque Cookie Sessions

**Date:** 2 November 2026  
**Status:** Accepted

## Context

Jjenga Code requires an identity provider for password authentication, email verification, credential recovery, and administrator multi-factor authentication (MFA), while preserving FastAPI as the single authority for LMS account approval, role permissions, learner/guardian separation, and business rules.

## Decision

1. **Selected Provider:** Use **Supabase PostgreSQL** and **Supabase Auth**. Supabase Storage and Edge Functions are not selected. FastAPI remains the sole backend and business-rule authority; Nuxt/Vue remains the frontend.
2. **FastAPI-Owned Application Sessions:**
   - The browser never holds Supabase access or refresh tokens and never queries PostgreSQL or PostgREST directly. This is intentionally not a browser `@supabase/ssr` integration.
   - Upon sign-in, FastAPI authenticates credentials against Supabase Auth, verifies the signed provider JWT (checking asymmetric ES256/RS256 signatures via the project JWKS endpoint, or explicit legacy HS256 configuration, alongside issuer, audience, and expiry), and issues an opaque 256-bit random session token in an `HttpOnly`, `SameSite=Lax` cookie (`jjenga_session` in development HTTP; `__Host-jjenga_session` with `Secure` in production HTTPS).
   - Only the SHA-256 hex digest (`token_hash`) of the session token is stored in `lms.application_sessions`.
   - Retained Supabase access and refresh tokens are encrypted at rest before database persistence using `cryptography.fernet.Fernet` (`LMS_AUTH_TOKEN_ENCRYPTION_KEY`).
3. **Account Approval & Role Separation:**
   - A valid Supabase Auth identity does not grant LMS portal access.
   - Unmapped authenticated identities are recorded in `lms.accounts` with `status = 'pending_approval'` and receive only a limited status view on `GET /api/v1/me` with zero protected capabilities.
   - `email_verified` and `guardian_verified` are tracked as separate requirements on `lms.accounts`.
   - Never trust client role fields, editable Supabase `user_metadata`, or the generic Supabase `authenticated` role as an LMS permission grant.
4. **Administrator MFA (`aal2`) & Session Rotation:**
   - Accounts with an active `administrator` role assignment must complete TOTP multi-factor authentication (`aal2`) before accessing any protected administrator route (`GET /api/v1/admin/entry`).
   - While at `aal1`, an approved administrator receives `access_state = "mfa_required"` on `GET /api/v1/me` and may only invoke MFA enrolment/verification or sign-out endpoints.
   - Session tokens and CSRF tokens are rotated on authentication and again on privilege elevation (`aal1` to `aal2`).
5. **CSRF & Origin Protection:**
   - All state-changing endpoints (`POST /api/v1/auth/sign-in`, MFA enrolment/verification, sign-out) enforce both strict `Origin` header validation against configured origins and a cryptographic CSRF token (`X-CSRF-Token` header verified against the `jjenga_csrf` cookie for pre-session login and against the session's persisted `csrf_token_hash` for authenticated actions).
6. **Server-Side Token Refresh & Revocation:**
   - When a session's provider access token nears or passes expiry, FastAPI coordinates refresh across concurrent requests and worker instances using a PostgreSQL row lock (`SELECT ... FOR UPDATE`) on `lms.application_sessions` and increments `provider_refresh_generation`.
   - If the provider reports the identity as revoked, banned, or deleted during refresh or verification, FastAPI immediately revokes the LMS session and blocks access.
   - Logout (`POST /api/v1/auth/sign-out`) revokes the local PostgreSQL session record (or all active sessions for the account when `scope = "global"`) before calling Supabase sign-out and clearing browser cookies.
7. **Database Isolation (`lms_portal`):**
   - Portal persistence runs through a dedicated `lms_portal` role (`NOINHERIT NOLOGIN`), separate from the public `lms_api` role.
   - Every portal database transaction sets transaction-local context (`lms.session_token_hash`, `lms.account_id`, `lms.supabase_user_id`, or `lms.rate_limit_key` with `is_local = true`). Row-level security policies fail closed when these settings are absent, preventing cross-request leakage on pooled connections.
   - Column-level grants prevent `lms_portal` from self-approving accounts or inserting role assignments; initial administrator bootstrap runs exclusively through an auditable operator CLI command (`scripts/auth_tools.py bootstrap-first-admin`).

