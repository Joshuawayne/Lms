# Jjenga Code Learning Management System

Initial development foundation: Nuxt/Vue with Nuxt UI and Pinia, FastAPI for internal
APIs, server-owned sessions, and application rules, and Supabase PostgreSQL + Supabase Auth.

## 1. Extract the project

Extract the archive so this README is at `C:\LearningManagementSystem\README.md`.
The archive contains one `LearningManagementSystem` folder. Keep existing project
work separately if that directory already contains files.

Install Node.js 24 LTS (24.15 or newer) and uv. The backend selects Python 3.12;
uv can obtain it if it is missing. Open the project root in VS Code.

- Node: https://nodejs.org/
- uv: https://docs.astral.sh/uv/getting-started/installation/

## 2. Set up the backend first

In PowerShell:

```powershell
Set-Location C:\LearningManagementSystem
.\scripts\setup-backend.ps1
```

Or use the underlying commands directly:

```powershell
uv sync --project backend --frozen
```

The optional environment file is created by the script. To create it manually,
copy `backend/.env.example` to `backend/.env` once, retaining any existing settings.

## 3. Set up the frontend

```powershell
.\scripts\setup-frontend.ps1
```

Equivalent dependency and preparation commands:

```powershell
npm ci
npm ci --prefix frontend
npm run postinstall --prefix frontend
npm run contracts:check
```

The root npm package owns shared tooling and its `package-lock.json`. The frontend
owns application dependencies and `frontend/package-lock.json`. Setup installs both
from their lockfiles. Python packages are isolated in `backend/.venv` and locked in
`backend/uv.lock`. Dependency directories are excluded from the download.

## 4. Start both applications

Terminal one, from the project root:

```powershell
npm run backend:dev
```

Terminal two, also from the project root:

```powershell
npm run frontend:dev
```

- Frontend: http://127.0.0.1:3000
- FastAPI documentation: http://127.0.0.1:8000/api/docs
- API liveness: http://127.0.0.1:8000/api/v1/health/live
- Database readiness: http://127.0.0.1:8000/api/v1/health/ready

Click **Check backend** on the frontend. A successful check confirms browser-to-API
connectivity. Database readiness returns 503 until credentials and TLS verification
are configured; see `backend/README.md`. No database changes run during setup.

## 5. Verification

Run `.\scripts\check.ps1` to check backend linting, formatting, types, dependency
boundaries and tests, then API contracts, frontend linting, types, tests and build.
The individual commands are documented in `docs/testing/strategy.md`.

The browser connection check is available separately:

```powershell
npx playwright install chromium
npm run test:e2e
```

## Current implementation boundary

Implemented:
- Framework startup, health/readiness checks (`/api/v1/health/live`, `/api/v1/health/ready`), safe RFC 9457 problem responses, request IDs, and explicit CORS origins.
- Public programs catalogue (`/api/v1/programs`, `/api/v1/programs/{slug}`), published legal documents and consent purposes (`/api/v1/documents`, `/api/v1/documents/{slug}`), and transactional consent-aware enrolment application submission (`/api/v1/programs/{slug}/applications`) with PostgreSQL RLS (`lms_api`) and idempotency keys.
- Supabase Auth password sign-in (`POST /api/v1/auth/sign-in`), revocable FastAPI-managed opaque `HttpOnly` cookie sessions (`lms.application_sessions` via `lms_portal`), Fernet-encrypted server-side provider tokens, account approval and role checks (`GET /api/v1/me`), administrator TOTP MFA enrolment and `aal2` verification (`POST /api/v1/auth/mfa/totp/enrol`, `POST /api/v1/auth/mfa/totp/verify`), protected administrator entry (`GET /api/v1/admin/entry`, `/admin`), and scoped local/global logout (`POST /api/v1/auth/sign-out`).
- Family foundation, guardian authority, legal document versioning, and consent backend workflows (`/api/v1/me/family`, `/api/v1/me/learners/{learner_id}`, `/api/v1/me/consents`, `/api/v1/me/document-versions/{version_id}`, `/api/v1/me/document-acceptances`, `/api/v1/me/consents/{consent_id}/withdraw`, and `/api/v1/admin/guardians*`, `/api/v1/admin/learners*`, `/api/v1/admin/guardian-learner-links*`, `/api/v1/admin/applications/{application_id}/profile-match`, `/api/v1/admin/consents`, `/api/v1/admin/document-acceptances`).
- OpenAPI contract export (`contracts/api/v1/openapi.json`) and generated TypeScript contracts (`frontend/app/api/generated/types.ts`).

Public visual redesign and the full application-review / account-invitation workflow remain scheduled for later milestones.

See `FILE_STRUCTURE.txt` for the actual scaffold, and `docs/product` for the
requirements and system algorithm preserved from our discussion.
