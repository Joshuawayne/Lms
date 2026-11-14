# Jjenga Code backend

FastAPI owns the LMS application rules, server-managed sessions, and APIs. Supabase provides PostgreSQL and Supabase Auth (Storage and Edge Functions are not selected).

## Windows setup

Install Python 3.12, uv, and Node.js 24 LTS. From the repository root:

```powershell
Copy-Item backend\.env.example backend\.env
uv sync --project backend --frozen
uv run --project backend uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

The copy is needed once; retain your existing `.env` on later setups. The setup script
in `scripts/setup-backend.ps1` does this without overwriting local configuration.

The Windows development command deliberately includes `--reload`. Uvicorn uses a
Selector event loop in reload mode, which is compatible with Psycopg's async driver.
The VS Code debugger uses the same mode and enables subprocess debugging. Validate
the event-loop choice again when defining production deployment commands.
References: https://uvicorn.dev/concepts/event-loop/ and
https://www.psycopg.org/psycopg3/docs/advanced/async.html

- API documentation: http://127.0.0.1:8000/api/docs
- Process health: http://127.0.0.1:8000/api/v1/health/live
- Database readiness: http://127.0.0.1:8000/api/v1/health/ready

Readiness returns HTTP 503 until database connectivity is configured. Liveness does
not claim that the database or LMS workflows are ready.

## Supabase database and portal authentication setup

Put your public PostgreSQL connection URL (`lms_fastapi` login) in `LMS_DATABASE_URL` in `backend/.env`, and your portal PostgreSQL connection URL (`lms_portal_fastapi` login) in `LMS_PORTAL_DATABASE_URL`. Use the session pooler for an IPv4 development environment, or a direct connection where IPv6 is available. Download the database CA certificate from your Supabase project and set `LMS_DATABASE_SSLROOTCERT` to its local path. Connections verify the CA and hostname. Encode special password characters in the URL. Never put database URLs, encryption keys, or secret keys in Nuxt public configuration.

For the portal authentication slice (ADR 0003), configure in `backend/.env`:

- `LMS_PORTAL_DATABASE_URL` — PostgreSQL URL for `lms_portal_fastapi` (`IN ROLE lms_portal`)
- `LMS_PUBLIC_APP_URL` — e.g. `http://127.0.0.1:3000`
- `LMS_SUPABASE_URL` — `https://<project-ref>.supabase.co`
- `LMS_SUPABASE_PUBLISHABLE_KEY` — Supabase publishable key (`sb_publishable_...`)
- `LMS_SUPABASE_SECRET_KEY` — Supabase secret key (`sb_secret_...`), used only by the operator bootstrap CLI
- `LMS_AUTH_TOKEN_ENCRYPTION_KEY` — 32-byte URL-safe base64 Fernet key used to encrypt retained provider tokens at rest

Operator helper commands (never print secret values):

```powershell
# 1. Generate and save LMS_AUTH_TOKEN_ENCRYPTION_KEY if missing:
uv run --project backend python scripts/auth_tools.py generate-encryption-key

# 2. Verify configuration presence and database probes (values redacted):
uv run --project backend python scripts/auth_tools.py check-config

# 3. Bootstrap the first administrator account (requires LMS_MIGRATION_DATABASE_URL and LMS_SUPABASE_SECRET_KEY):
uv run --project backend python scripts/auth_tools.py bootstrap-first-admin --supabase-user-id <UUID> --email admin@example.org --display-name "Primary Admin"
```

## Verification

```powershell
uv run --project backend ruff check backend
uv run --project backend ruff format --check backend
uv run --project backend pytest backend/tests
Push-Location backend
uv run mypy app
uv run lint-imports
Pop-Location
```

Feature folders reserve `domain`, `application`, `api`, and `infrastructure`
boundaries. They contain no implemented LMS use cases yet. Import-linter enforces
the initial dependency rules. Files are added when their responsibility is implemented.
