# Jjenga Code: Supabase database and Auth setup

**Decision date:** 1 November 2026, Kenya time  
**Progress updated:** 2 November 2026, Kenya time  
**Project:** `C:\LearningManagementSystem`  
**Purpose:** Configure the existing database connection and implement the first authenticated portal slice without exposing credentials or weakening the public application's protections.

## Decision now confirmed

Use Supabase for **PostgreSQL and Auth**. FastAPI remains the LMS backend and authority for application approval, permissions and business rules. Nuxt/Vue remains the frontend. This supersedes statements that authentication is unselected or Supabase is database-only; it does not select Storage or Edge Functions.

The selected identity provider is Supabase Auth. The session implementation below carries forward the proposed FastAPI-owned opaque-cookie approach. It is an application integration to implement, not behaviour already present in the scaffold or automatically provided by `@supabase/ssr`.

The existing project snapshot was inspected, but the current Windows workspace may contain newer changes. Preserve those changes and use the actual workspace as implementation truth.

## Completed development checkpoint: 2 November 2026

The owner has completed the database setup and supplied local verification output:

- Both existing SQL migrations were reported as successfully applied in Supabase.
- The restricted `lms_fastapi` login was created with membership in `lms_api`, using a privately generated password.
- The owner completed the local certificate and backend `.env` configuration. The documented certificate location is `C:\LearningManagementSystem\.certs\supabase-ca.crt`.
- The local network check reached the selected Session pooler on port 5432.
- FastAPI started at `http://127.0.0.1:8000` and its log showed **HTTP 200** for `/api/v1/health/ready`.
- PowerShell displayed `status: ready`, corresponding to `{"status":"ready"}`.

This is evidence of the implemented database connection/readiness query. Full permission-policy, Auth, MFA and portal workflow verification remain separate work. Hosted verification here is based on the owner's output, not a connection from the document author's environment.

**Start Antigravity at Part B.** Preserve the working configuration, existing roles and applied migrations. Part A remains setup reference material; it is not an instruction to repeat completed setup or rotate working credentials.

## Part A: operator setup guide (reference)

### 1. Use the intended development project

Open the existing development project in the Supabase Dashboard. If no development project exists, create one before continuing. Keep production data out of experiments and tests.

Gather values privately from that project:

| Value | Purpose | Where it belongs |
| --- | --- | --- |
| Project URL | Supabase Auth API endpoint. | Backend configuration. |
| Publishable API key | Normal Auth operations. | Backend configuration for this server-owned login design. |
| Secret API key | Only authorized Auth administration when implemented. | Backend/operator secret configuration; never frontend. |
| Restricted PostgreSQL login/password | Runtime SQL connection. | `LMS_DATABASE_URL`. |
| Database CA certificate | PostgreSQL server verification. | Local certificate file referenced by the backend. |

API keys and PostgreSQL passwords are different credentials. Never substitute one for another, paste them into chat, print `.env`, or include them in source packages. The secret API key is not needed merely to test database connectivity or ordinary password login.

### 2. Check and apply the existing database migrations

In the Dashboard SQL editor, a safe existence check is:

```sql
SELECT
    to_regclass('lms.programs') AS programs_table,
    to_regclass('lms.enrolment_applications') AS applications_table,
    to_regprocedure('lms.current_request_key()') AS receipt_scope_function;

SELECT rolname, rolcanlogin
FROM pg_roles
WHERE rolname IN ('lms_api', 'lms_fastapi');
```

These checks help establish state; object existence alone does not prove a migration's full contents were applied. Check the recorded migration history and definitions too. Apply only pending reviewed files, in dependency order:

1. `supabase/migrations/20261028000001_programs_and_applications.sql`
2. `supabase/migrations/20261029000001_scope_application_receipts.sql`

Use the Dashboard SQL editor or an authorized maintenance connection. Keep `lms` private and unexposed to the Data API. Preserve both migrations; do not rerun them blindly, replace the schema, or edit already-applied history.

### 3. Create the restricted runtime login if it does not exist

After `lms_api` exists, create the environment's runtime login through an authorized maintenance session. For example, run this only for a new role and replace the password locally:

```sql
CREATE ROLE lms_fastapi
    LOGIN
    INHERIT
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS
    PASSWORD 'REPLACE_LOCALLY_WITH_A_UNIQUE_ROLE_PASSWORD'
    IN ROLE lms_api;
```

Do not execute the placeholder literally or put a real password in a committed migration. If the role exists, inspect its intended membership instead of recreating or granting it broad privileges. Use an appropriate local secret-management/password-setting procedure.

The existing runtime factory explicitly executes `SET ROLE lms_api`. This login is for the current public API; the authenticated portal will receive its own reviewed access path in new migrations.

### 4. Configure the connection and certificate

In Supabase **Connect**, copy the **Session pooler** connection details for IPv4-friendly local development. Copy the actual host; do not derive it from the region. The current code uses session-level `SET ROLE`, so do not substitute transaction pooling without changing and verifying that design.

For the shared pooler, a custom-role username is `lms_fastapi.<PROJECT_REF>`. Use the password assigned to that role. For a direct connection, the username is just `lms_fastapi` and network reachability must support the chosen endpoint.

Download the database CA certificate from the Dashboard database SSL settings. Save it, for example, at:

`C:\LearningManagementSystem\.certs\supabase-ca.crt`

Fill the existing supported entries in `backend/.env`:

```dotenv
LMS_ENVIRONMENT=development
LMS_CORS_ORIGINS=["http://127.0.0.1:3000","http://localhost:3000"]
LMS_DATABASE_URL="postgresql://lms_fastapi.PROJECT_REF:URL_ENCODED_ROLE_PASSWORD@COPIED_SESSION_POOLER_HOST:5432/postgres?sslmode=verify-full"
LMS_DATABASE_SSLROOTCERT="C:/LearningManagementSystem/.certs/supabase-ca.crt"
```

Replace all uppercase placeholders with the actual values. Percent-encode reserved password characters once. Keep the copied hostname for certificate verification. Diagnose certificate problems rather than disabling TLS verification.

If using the Dashboard for migrations, `LMS_MIGRATION_DATABASE_URL` can stay empty. When CLI maintenance is needed, configure its separate privileged connection privately; never copy it into `LMS_DATABASE_URL`.

Leave native-test connection values empty until a dedicated isolated test target is configured. Never point them at the hosted application database.

The existing `.gitignore` excludes `.env` files and `.certs/`. Verify these files remain ignored and have not previously been tracked.

### 5. Verify database connectivity now

Restart the backend from the repository root:

```powershell
npm run backend:dev
```

In another terminal:

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health/live'
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health/ready'
```

Liveness checks the process. Readiness should return HTTP 200 when the implemented database probe succeeds. The current probe queries `lms.programs`; it does not create tables and is not a full permissions or Auth verification.

An empty public catalogue is legitimate when all programs are draft or disabled. Development seeds remain draft by default. Publishing a test program does not override its application window; use the documented development-only window adjustment when required.

### 6. Prepare Supabase Auth without weakening approval

- Use email/password for the first login implementation, with email confirmation enabled.
- Use `http://127.0.0.1:3000` consistently as the local frontend origin and Auth Site URL during this development session.
- Add exact redirect/callback URLs only when the implemented handlers and email flow are documented. Do not assume the frontend Site URL itself implements confirmation or recovery.
- For the initial controlled bootstrap, self-service account creation can remain disabled until its pending-approval workflow is implemented. The existing anonymous program application stays available. The agreed final public account-request route must still enforce approval.
- Create/use a controlled development Auth identity through the Dashboard. Creating it does not grant LMS administrator access. Bootstrap that access using the reviewed operator command from Part B.
- Use a project-team email for initial built-in-mail testing. Real guardian email flows need custom SMTP or an approved mail integration. Keep global email confirmation enabled.

Supabase's default mail service restricts recipients and volume and is unsuitable for production delivery. Do not treat a mail configuration error as a reason to disable verification.

### 7. Add Auth values only alongside actual configuration support

These are the configuration names for the implementation task, not settings the last shared code already reads:

```dotenv
# New: implement and validate these in backend Settings before claiming Auth works.
LMS_SUPABASE_URL="https://PROJECT_REF.supabase.co"
LMS_SUPABASE_PUBLISHABLE_KEY="sb_publishable_REPLACE_LOCALLY"

# Optional until an implemented Auth-administration operation needs it.
LMS_SUPABASE_SECRET_KEY=

# New restricted portal runtime login; provision its role before filling this.
LMS_PORTAL_DATABASE_URL=

# Generate locally for server-side token encryption; never paste a real key here.
LMS_AUTH_TOKEN_ENCRYPTION_KEY=

LMS_PUBLIC_APP_URL="http://127.0.0.1:3000"
```

The current Settings model ignores unknown fields, so pasting these names alone will not enable Auth. Antigravity must add typed configuration, validation, adapters and workflows. It must provide a local key-generation procedure using the encryption library it selects, without logging the key or overwriting existing `.env` entries.

For this server-owned Auth approach, `frontend/.env` still needs only the existing public API URL:

```dotenv
NUXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1
```

No database URL, secret API key, session encryption key or Supabase refresh token belongs in Nuxt public configuration.

## Part B: implementation prompt for Antigravity

Continue the existing Jjenga Code LMS in `C:\LearningManagementSystem`.

The product owner has selected **Supabase PostgreSQL plus Supabase Auth**. Preserve Nuxt/Vue, Nuxt UI/Reka UI, Tailwind, Pinia and FastAPI. FastAPI continues to own LMS approval, authorization and business rules. Public visual redesign is deferred.

Build on the completed database checkpoint above. Implement the first complete identity/access slice: real Supabase-backed sign-in, revocable application sessions, account/role context, administrator MFA and an approved administrator's protected entry page. Full application-review/invitation workflows follow this foundation; do not report them as implemented by this task.

Preserve the two applied migrations, the working `lms_fastapi` login, its password and the current TLS/database settings. Add only the forward migrations and restricted portal access needed for this slice. Reuse and complete any compatible Auth work already in the current workspace.

Deliver in this sequence:

1. Record the account/session state model and API contracts; implement typed configuration and focused forward migrations.
2. Implement the Supabase Auth adapter, account/permission checks, server sessions, MFA and revocation.
3. Connect sign-in/status/MFA screens and the protected administrator entry page to the generated contract types.
4. Provide and exercise the operator-controlled first-admin setup against a controlled development identity when private configuration permits.
5. Run the relevant checks and demonstrate the real sign-in, protected access and logout workflow.

Complete the implementation across these steps. If private Auth settings or an external service block live verification, finish independent implementation/tests and provide the exact remaining operator steps. Keep actual passing, failing and blocked results distinct.

### A. Establish the actual baseline and preserve parallel work

Inspect current source, Git state, README, product algorithm, access matrix, generated contracts and the partner handover. Record the source revision and scoped ownership; do not overwrite newer work with the older archive.

Use a dedicated task branch/working tree where Git is available. Coordinate shared-file changes with the named human owner; avoid changing files another active task owns. Record the contract revision used by frontend work. If there is no Git repository yet, preserve the workspace and identify that integration dependency instead of inventing a branch or remote.

Do not print `.env`, credentials, request bodies containing passwords, cookie values, tokens or real learner information. Check configuration presence without exposing values. The owner will supply project-specific secrets privately. Finish implementation and reviewable SQL even if live credentials are still missing; distinguish blocked live checks from completed local work.

Work through the implementation. Keep baseline investigation focused and report concrete blockers. Coordinate changes to bootstrap, API client, contracts, migrations and dependency locks with the partner's current work.

### B. Record the identity and session contract

Update architecture/security documentation to record the selected provider. Use Supabase Auth for password authentication, identity verification, MFA and credential recovery capabilities. Do not implement password hashing, recovery tokens or MFA cryptography independently.

Carry forward FastAPI-owned application sessions: the browser receives an opaque random identifier in an HttpOnly cookie; session records live in shared PostgreSQL, with only a hash of the browser token stored. Encrypt provider tokens retained server-side using a maintained library and a locally generated key. Define expiry, renewal, key management and cleanup explicitly.

This is not a standard browser `@supabase/ssr` integration. Do not simultaneously introduce browser-owned Supabase refresh tokens, direct browser reads of LMS tables or another competing session authority. Use the provider's documented server APIs/SDK behind a narrow adapter; avoid shared mutable authenticated clients that can mix users across requests.

Before routes are implemented, document methods, schemas, errors, CSRF behaviour, account states, MFA state and cookie lifecycle. Use the existing `/api/v1` convention, problem responses and generated contract pipeline. Provide at least sign-in, current-user/context, logout and the minimal MFA operations necessary for administrator access; finalize exact paths consistently in the contract.

Include `GET /api/v1/me` as the intended context resource unless a compatible implemented contract already defines its equivalent. Clearly distinguish unauthenticated, pending approval, MFA-required, active and suspended/revoked states. Define how a verified but unapproved identity sees a limited status response without receiving protected capabilities. Generate OpenAPI and frontend types from the same implementation revision; verify actual error/status behaviour as well as generated-file equality.

### C. Implement configuration and restricted persistence

Add typed support for the names in Part A. Derive fixed provider verification URLs from the configured project URL instead of accepting arbitrary user-supplied issuers or key endpoints. Validate configuration and fail closed when the Auth feature is unavailable; retain meaningful liveness/database-readiness behaviour.

Preserve existing `.env` values. Extend `.env.example` with documented empty entries and supply a local configuration-presence check that reports only configured/missing/invalid status. Generate any new encryption key locally without printing it into agent logs. When the owner needs to supply private values or provision the new portal login, provide the precise minimal steps rather than requesting a pasted `.env` file.

Use publishable keys for normal Auth operations and a separately scoped server secret only for implemented authorized administration. New Supabase API keys are not JWTs: use supported SDK behaviour or the documented `apikey` header rather than treating the key as a user bearer token.

Add forward SQL migrations for LMS identity mappings, account state, scoped role assignments, sessions and required audit events. Preserve the public `lms_api` role and receipt policies. Add a separate restricted portal connection factory/role instead of running privileged portal queries through the existing hard-coded public-role factory.

Keep the private `lms` schema unexposed; do not grant it broadly to Supabase `anon`/`authenticated` roles. A direct Psycopg connection does not automatically inherit the signed-in Supabase identity. Derive trusted transaction-local actor context from validated sessions and test pooled-connection isolation.

Supabase owns its Auth schema. Do not manually create or auto-migrate provider-managed tables. Map the trusted Auth user UUID to the LMS account; preserve learner records independently of login identities. Avoid account-deletion cascades that would erase educational history. Keep schema changes in `supabase/migrations/` and use explicit operator migration procedures, never schema creation at application startup.

### D. Implement safe login, session renewal and revocation

- Validate the Supabase-authenticated identity, not unverified decoded claims. Use current documented verification; asymmetric-key JWT validation must check signature, trusted issuer, audience, expiry and permitted algorithms. Handle legacy signing configurations explicitly without weakening checks.
- A valid identity does not create approved access. Pending, suspended, revoked or unassigned users receive only the documented limited/status experience. Never trust editable user metadata, a client role field or the provider's generic `authenticated` role as an LMS administrator grant.
- Treat email verification and guardian verification as separate requirements.
- Require verified MFA assurance before administrator operations. Implement the necessary Supabase TOTP enrolment/challenge/verification path, including limited pre-MFA access. Verify assurance server-side; never accept a client `mfa_complete` flag.
- Use server-enforced idle and absolute session expiry with documented configurable policies. Rotate session identifiers on authentication and privilege elevation. Development HTTP cookie handling must be explicit and must not weaken HTTPS/Secure production defaults.
- Apply CSRF protection to login, MFA, logout and other state changes, alongside strict allowed-origin checks. SameSite alone is insufficient. Update credentialed CORS and the frontend API client together; include only required origins, methods and headers.
- Refresh provider tokens server-side and coordinate refresh across concurrent requests/API instances. Persist rotated tokens safely and handle interrupted responses according to Supabase's documented refresh behaviour. Do not use a per-worker lock as the only concurrency boundary.
- Revoke the local application session before completing logout, clear the cookie and explicitly choose the appropriate Supabase sign-out scope. Support and test current-device versus all-device behaviour where exposed.
- Existing Supabase access JWTs can remain valid until expiry after sign-out. Document and verify how provider-side revocation, deletion, banning and recovery affect an existing LMS session. Signature verification alone cannot prove a session is still active. LMS revocation must block the next protected request through authoritative account/session checks.
- Distinguish invalid credentials from provider/network outages. Return safe consistent problems and retry guidance; never include provider secrets/raw responses in errors or logs.

### E. Bootstrap the first administrator deliberately

Provide an operator-only, auditable command to map an explicitly identified controlled Supabase Auth user to the initial approved LMS administrator. Verify the intended identity using trusted provider data and keep the command out of public HTTP routes and automatic startup.

Do not promote the first person who registers, hard-code an administrator email/password, accept a public signup role, or silently approve every verified email. Document how subsequent account/role changes will require the authorized workflow. A learner account or guardian link must never be inferred from this bootstrap.

### F. Deliver usable frontend behaviour

Implement real sign-in and its loading/validation/error states, the limited pending/MFA-required experience, and a protected administrator entry page showing the authenticated account/context from the API. Preserve brand tokens and accessible keyboard/mobile behaviour. Do not populate unimplemented dashboard statistics or actions with fictional data.

Use `http://127.0.0.1:3000` consistently for the local browser workflow. Preserve `/development` and the public program/application routes. If current source has interface/type regressions that block these checks, make focused compatibility fixes; defer public visual redesign. Keep navigation and displayed actions connected to implemented behaviour.

Use generated API types. Keep browser state scoped to the current user and context; clear it on logout and prevent late responses from repopulating the previous user's data. Forward SSR cookies only to the trusted API and prevent cross-request state leakage.

Auth/portal responses must not enter shared HTTP/ISR caches. Apply private/no-store behaviour where appropriate, including responses that set cookies. Preserve anonymous program discovery and application submission, including idempotency and replay-after-closure behaviour.

Keep wording calm and useful: explain approval/MFA status and recovery steps without exposing account existence unnecessarily. Preserve permitted work during interruptions and warn before expiry where relevant.

### G. Include the operational controls that this slice needs

Rate-limit login/MFA and sensitive actions using shared atomic state, with suitable identity/network keys and a clear failure policy. PostgreSQL is an available initial shared store; Valkey is not automatically selected. Preserve provider rate limits and account for shared classroom networks. Trust forwarded client addresses only from configured proxies.

Use bounded database/network timeouts and safe request IDs/metrics. Keep sessions independent of a specific worker. Test shared session/revocation/refresh behaviour with two API instances before claiming multi-instance readiness. Do not claim full load balancing, high availability or production capacity merely because the app starts.

### H. Verify and hand over actual results

Run relevant lint, formatting, type and architecture checks; regenerate OpenAPI/frontend types and verify drift; run meaningful frontend tests and production build. Include API and native-database tests for allowed/denied access, session persistence, commit/rollback, account state, CSRF, MFA, expiry, revocation and refresh concurrency.

Use the repository's actual commands, including `npm run contracts:generate` for intended changes, `npm run contracts:check`, `npm run frontend:check` and `npm run frontend:build`. Keep backend checks and the required database suite explicit. Test login-to-logout, correct/incorrect credentials, pending access denial, admin MFA enforcement, session expiry/revocation, context isolation and public-flow regressions. A production build passing without exercising the protected workflow is insufficient evidence of completion.

Use synthetic data and isolated native database targets. Make database-dependent gates fail when required configuration is missing using the existing `LMS_REQUIRE_DATABASE_TESTS` mechanism. Provider-hosted Auth verification is separate from local database or mocked adapter tests.

Provide exact private setup instructions in repository docs and `.env.example`, including role creation, TLS certificate handling, new configuration names, local encryption-key generation, first-admin bootstrap, Auth settings and the actual implemented email/callback URLs. Preserve existing `.env` entries; do not overwrite the owner's manual edits.

If email confirmation, invitations or recovery are implemented, follow the actual flow's requirements. Supabase `invite_user_by_email` does not support PKCE; do not claim that every email flow uses PKCE. Keep secret values out of callback logs and document template/redirect configuration for the chosen flow. Custom SMTP and sender setup are required before real guardian delivery; do not disable global confirmation as a shortcut.

Demonstrate live database readiness, real Supabase sign-in, MFA-gated administrator entry, refresh/logout and denied pending/suspended access when credentials and environment permit. Report passed, failed and skipped checks, remaining external setup and exact routes. A green database probe alone is not proof that Auth or portal permissions work.

Maintain SOLID boundaries and useful purpose comments in every handwritten source file. Update the partner-facing decision record so Supabase Auth is no longer described as unselected. Keep public design changes and the full application-review workflow outside this slice.

## Completion checklist for the owner

- [x] Owner reports both existing migrations applied and the restricted runtime login created.
- [x] Owner completed the local certificate/configuration steps and supplied backend database readiness HTTP 200 / `status: ready` output.
- [ ] New Auth configuration is implemented, rather than merely pasted into `.env`.
- [ ] A controlled Auth identity is explicitly mapped to the first approved administrator.
- [ ] Real sign-in, MFA, protected entry and logout work through FastAPI.
- [ ] Pending or revoked identities cannot obtain protected access.
- [ ] Current API schema, generated types and frontend behaviour agree.
- [ ] Hosted Auth, hosted database, native tests and mocked tests are reported separately.

## Official references

- [PostgreSQL connections, pooler modes and custom usernames](https://supabase.com/docs/guides/database/connecting-to-postgres)
- [TLS verification and certificate download](https://supabase.com/docs/guides/platform/ssl-enforcement)
- [API key types and secure usage](https://supabase.com/docs/guides/getting-started/api-keys)
- [Supabase Auth sessions and refresh semantics](https://supabase.com/docs/guides/auth/sessions)
- [Sign-out scopes and access-token lifetime](https://supabase.com/docs/guides/auth/signout)
- [JWT verification](https://supabase.com/docs/guides/auth/jwts)
- [Email delivery restrictions and SMTP](https://supabase.com/docs/guides/auth/auth-smtp)
- [Redirect URL configuration](https://supabase.com/docs/guides/auth/redirect-urls)
- [Python password sign-in](https://supabase.com/docs/reference/python/auth-signinwithpassword)
- [Python invitation limitations](https://supabase.com/docs/reference/python/auth-admin-inviteuserbyemail)
