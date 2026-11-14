# Security development status

The public API exposes health endpoints (`/api/v1/health/live`, `/api/v1/health/ready`),
published program discovery (`/api/v1/programs`), and idempotent enrolment application
submissions (`/api/v1/programs/{slug}/applications`).

The first authenticated portal slice is implemented using **Supabase Auth** and
**FastAPI-managed opaque cookie sessions**:
- Browser sessions use an opaque random identifier in an `HttpOnly` cookie, stored only as a SHA-256 digest in `lms.application_sessions`.
- Supabase provider tokens are encrypted at rest using Fernet (`LMS_AUTH_TOKEN_ENCRYPTION_KEY`) and refreshed server-side under PostgreSQL row locks.
- Authenticated identities default to `pending_approval` and cannot access protected resources until approved and assigned a role.
- Administrator access (`GET /api/v1/admin/entry`) enforces an active account, an active `administrator` role assignment, and server-verified TOTP MFA assurance (`aal2`).
- State-changing endpoints enforce strict `Origin` checks, `X-CSRF-Token` validation, and shared PostgreSQL rate limiting (`lms.auth_rate_limits`).
- Public database access uses `lms_api`; portal/session database access uses `lms_portal` with transaction-local RLS scoping.

Keep PostgreSQL credentials, Supabase keys, and `LMS_AUTH_TOKEN_ENCRYPTION_KEY` in
`backend/.env` only. Never place database URLs, secret API keys, or encryption keys in
frontend configuration. Use CA and hostname verification (`sslmode=verify-full`) for
hosted Supabase connections.

Report suspected vulnerabilities privately to the project owner. Include the
request ID and reproduction steps, avoiding credentials or children's information.
