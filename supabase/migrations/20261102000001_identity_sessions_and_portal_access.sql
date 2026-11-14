-- Migration: identity mappings, account state, role assignments, server sessions and portal RLS
-- Created:  2026-11-02
--
-- Establishes the first authenticated portal slice in the private 'lms' schema:
--   * Dedicated 'lms_portal' runtime role (NOINHERIT NOLOGIN), isolated from 'lms_api'.
--   * Transaction-local scope functions for session, account, provider user and rate-limit keys.
--   * lms.accounts mapping Supabase Auth user UUIDs to LMS approval state, separating
--     email_verified from guardian_verified and avoiding cascade deletes from auth.users.
--   * lms.account_role_assignments storing explicit, scoped LMS role grants.
--   * lms.application_sessions storing hashed opaque browser session tokens, hashed CSRF tokens,
--     encrypted provider tokens, MFA assurance level (aal1/aal2), idle/absolute expiry and
--     optimistic/row-locked refresh generation counters.
--   * lms.identity_audit_events recording authentication, session, MFA and bootstrap actions.
--   * lms.auth_rate_limits providing shared atomic rate-limiting across API workers.

BEGIN;

-- ─── portal runtime role ────────────────────────────────────────────────────
-- Separate from lms_api so public catalogue/application connections have zero
-- privileges on accounts or sessions, and portal connections operate under
-- explicit transaction-local RLS and column-level privileges.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lms_portal') THEN
        CREATE ROLE lms_portal NOINHERIT NOLOGIN;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA lms TO lms_portal;
GRANT SELECT ON lms.programs TO lms_portal;

-- Keep anon and authenticated revoked on lms schema.
REVOKE ALL ON SCHEMA lms FROM PUBLIC;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        EXECUTE 'REVOKE ALL ON SCHEMA lms FROM anon';
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
        EXECUTE 'REVOKE ALL ON SCHEMA lms FROM authenticated';
    END IF;
END
$$;

-- ─── transaction-local scope functions ──────────────────────────────────────
-- Every portal transaction sets only the scope variables it has verified.
-- Because settings use is_local = true, PostgreSQL clears them automatically
-- on COMMIT or ROLLBACK, preventing pooled-connection state leakage.

CREATE OR REPLACE FUNCTION lms.current_session_token_hash()
RETURNS text
LANGUAGE sql
STABLE
AS $$
    SELECT CASE
        WHEN current_setting('lms.session_token_hash', true) ~ '^[0-9a-f]{64}$'
        THEN current_setting('lms.session_token_hash', true)
        ELSE NULL
    END
$$;

COMMENT ON FUNCTION lms.current_session_token_hash() IS
    'Transaction-local SHA-256 session token hash. NULL (fail closed) when unset or malformed.';

CREATE OR REPLACE FUNCTION lms.current_account_id()
RETURNS uuid
LANGUAGE sql
STABLE
AS $$
    SELECT CASE
        WHEN current_setting('lms.account_id', true)
             ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
        THEN current_setting('lms.account_id', true)::uuid
        ELSE NULL
    END
$$;

COMMENT ON FUNCTION lms.current_account_id() IS
    'Transaction-local LMS account UUID scope. NULL (fail closed) when unset or malformed.';

CREATE OR REPLACE FUNCTION lms.current_supabase_user_id()
RETURNS uuid
RETURNS NULL ON NULL INPUT
LANGUAGE sql
STABLE
AS $$
    SELECT CASE
        WHEN current_setting('lms.supabase_user_id', true)
             ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
        THEN current_setting('lms.supabase_user_id', true)::uuid
        ELSE NULL
    END
$$;

COMMENT ON FUNCTION lms.current_supabase_user_id() IS
    'Transaction-local Supabase Auth user UUID scope. NULL (fail closed) when unset or malformed.';

CREATE OR REPLACE FUNCTION lms.current_rate_limit_key()
RETURNS text
LANGUAGE sql
STABLE
AS $$
    SELECT CASE
        WHEN char_length(btrim(coalesce(current_setting('lms.rate_limit_key', true), ''))) BETWEEN 1 AND 255
        THEN btrim(current_setting('lms.rate_limit_key', true))
        ELSE NULL
    END
$$;

COMMENT ON FUNCTION lms.current_rate_limit_key() IS
    'Transaction-local rate-limit bucket key. NULL (fail closed) when unset or empty.';

REVOKE ALL ON FUNCTION lms.current_session_token_hash() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.current_account_id() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.current_supabase_user_id() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.current_rate_limit_key() FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.current_session_token_hash() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.current_account_id() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.current_supabase_user_id() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.current_rate_limit_key() TO lms_portal;

-- ─── enum types ─────────────────────────────────────────────────────────────

CREATE TYPE lms.account_status AS ENUM (
    'pending_approval',
    'active',
    'suspended',
    'revoked'
);

CREATE TYPE lms.portal_role AS ENUM (
    'administrator',
    'teacher',
    'parent',
    'learner'
);

CREATE TYPE lms.role_assignment_status AS ENUM (
    'active',
    'revoked'
);

CREATE TYPE lms.mfa_assurance_level AS ENUM (
    'aal1',
    'aal2'
);

CREATE TYPE lms.session_status AS ENUM (
    'active',
    'revoked',
    'expired'
);

CREATE TYPE lms.identity_audit_event_type AS ENUM (
    'account_created_pending',
    'account_bootstrapped_admin',
    'account_status_changed',
    'role_assigned',
    'role_revoked',
    'sign_in_succeeded',
    'sign_in_failed',
    'session_created',
    'session_rotated',
    'session_refreshed',
    'session_revoked',
    'mfa_enrolled',
    'mfa_verified',
    'mfa_failed'
);

-- ─── accounts ───────────────────────────────────────────────────────────────
-- Maps trusted Supabase Auth user UUIDs to LMS account records.
-- Intentionally omits a foreign key with ON DELETE CASCADE to auth.users so
-- provider identity changes cannot cascade-delete LMS educational history.

CREATE TABLE lms.accounts (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    supabase_user_id        UUID NOT NULL,
    email                   TEXT NOT NULL
                                CHECK (char_length(btrim(email)) BETWEEN 5 AND 254),
    email_verified          BOOLEAN NOT NULL DEFAULT false,
    guardian_verified       BOOLEAN NOT NULL DEFAULT false,
    display_name            TEXT
                                CHECK (display_name IS NULL
                                       OR char_length(btrim(display_name)) BETWEEN 1 AND 200),
    status                  lms.account_status NOT NULL DEFAULT 'pending_approval',
    approved_at             TIMESTAMPTZ,
    approved_by_account_id  UUID REFERENCES lms.accounts (id),
    suspended_reason        TEXT
                                CHECK (suspended_reason IS NULL
                                       OR char_length(suspended_reason) <= 500),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT accounts_supabase_user_id_unique UNIQUE (supabase_user_id),
    CONSTRAINT accounts_approval_consistency CHECK (
        status != 'active' OR approved_at IS NOT NULL
    )
);

CREATE INDEX accounts_email_idx ON lms.accounts (lower(email));
CREATE INDEX accounts_status_idx ON lms.accounts (status);

CREATE TRIGGER accounts_set_updated_at
    BEFORE UPDATE ON lms.accounts
    FOR EACH ROW
    EXECUTE FUNCTION lms.set_updated_at();

-- ─── account role assignments ───────────────────────────────────────────────

CREATE TABLE lms.account_role_assignments (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id              UUID NOT NULL REFERENCES lms.accounts (id),
    role                    lms.portal_role NOT NULL,
    program_id              UUID REFERENCES lms.programs (id),
    status                  lms.role_assignment_status NOT NULL DEFAULT 'active',
    assigned_by_account_id  UUID REFERENCES lms.accounts (id),
    assigned_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    revoked_at              TIMESTAMPTZ,
    revoked_by_account_id   UUID REFERENCES lms.accounts (id),

    CONSTRAINT role_assignments_revocation_consistency CHECK (
        (status = 'active' AND revoked_at IS NULL)
        OR (status = 'revoked' AND revoked_at IS NOT NULL)
    )
);

CREATE UNIQUE INDEX account_role_assignments_active_unique_idx
    ON lms.account_role_assignments (
        account_id,
        role,
        COALESCE(program_id, '00000000-0000-0000-0000-000000000000'::uuid)
    )
    WHERE status = 'active';

CREATE INDEX account_role_assignments_account_idx
    ON lms.account_role_assignments (account_id, status);

-- ─── application sessions ───────────────────────────────────────────────────
-- Stores server-owned opaque sessions. Only SHA-256 hashes of the browser
-- session token and CSRF token are persisted. Provider tokens are encrypted
-- with Fernet before reaching PostgreSQL.

CREATE TABLE lms.application_sessions (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    token_hash                  TEXT NOT NULL
                                    CHECK (token_hash ~ '^[0-9a-f]{64}$'),
    csrf_token_hash             TEXT NOT NULL
                                    CHECK (csrf_token_hash ~ '^[0-9a-f]{64}$'),
    account_id                  UUID NOT NULL REFERENCES lms.accounts (id),
    supabase_user_id            UUID NOT NULL,
    aal                         lms.mfa_assurance_level NOT NULL DEFAULT 'aal1',
    mfa_verified_at             TIMESTAMPTZ,
    encrypted_access_token      BYTEA NOT NULL
                                    CHECK (octet_length(encrypted_access_token) > 0),
    encrypted_refresh_token     BYTEA NOT NULL
                                    CHECK (octet_length(encrypted_refresh_token) > 0),
    provider_token_expires_at   TIMESTAMPTZ NOT NULL,
    provider_refresh_generation INTEGER NOT NULL DEFAULT 0
                                    CHECK (provider_refresh_generation >= 0),
    status                      lms.session_status NOT NULL DEFAULT 'active',
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_activity_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    idle_expires_at             TIMESTAMPTZ NOT NULL,
    absolute_expires_at         TIMESTAMPTZ NOT NULL,
    revoked_at                  TIMESTAMPTZ,
    revoked_reason              TEXT
                                    CHECK (revoked_reason IS NULL
                                           OR char_length(revoked_reason) <= 200),
    rotated_from_session_id     UUID REFERENCES lms.application_sessions (id),
    ip_hash                     TEXT
                                    CHECK (ip_hash IS NULL OR ip_hash ~ '^[0-9a-f]{64}$'),
    user_agent_summary          TEXT
                                    CHECK (user_agent_summary IS NULL
                                           OR char_length(user_agent_summary) <= 255),

    CONSTRAINT application_sessions_token_hash_unique UNIQUE (token_hash),
    CONSTRAINT application_sessions_expiry_valid CHECK (
        absolute_expires_at > created_at AND idle_expires_at > created_at
    ),
    CONSTRAINT application_sessions_mfa_consistency CHECK (
        aal != 'aal2' OR mfa_verified_at IS NOT NULL
    )
);

CREATE INDEX application_sessions_account_status_idx
    ON lms.application_sessions (account_id, status);
CREATE INDEX application_sessions_expires_idx
    ON lms.application_sessions (status, idle_expires_at, absolute_expires_at);

-- ─── identity audit events ──────────────────────────────────────────────────

CREATE TABLE lms.identity_audit_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type          lms.identity_audit_event_type NOT NULL,
    actor_account_id    UUID REFERENCES lms.accounts (id),
    target_account_id   UUID REFERENCES lms.accounts (id),
    session_id          UUID REFERENCES lms.application_sessions (id),
    request_id          TEXT
                            CHECK (request_id IS NULL OR char_length(request_id) <= 100),
    detail              JSONB,
    occurred_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX identity_audit_events_account_idx
    ON lms.identity_audit_events (target_account_id, occurred_at DESC);
CREATE INDEX identity_audit_events_session_idx
    ON lms.identity_audit_events (session_id, occurred_at DESC);

-- ─── shared auth rate limits ────────────────────────────────────────────────

CREATE TABLE lms.auth_rate_limits (
    bucket_key          TEXT PRIMARY KEY
                            CHECK (char_length(btrim(bucket_key)) BETWEEN 1 AND 255),
    window_started_at   TIMESTAMPTZ NOT NULL,
    attempt_count       INTEGER NOT NULL DEFAULT 1
                            CHECK (attempt_count >= 1),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ─── least-privilege grants for lms_portal ──────────────────────────────────
-- lms_portal can register unmapped identities only as 'pending_approval' and
-- refresh email/display_name metadata; it cannot approve accounts, change
-- account status, set guardian_verified, or insert role assignments.

GRANT SELECT ON lms.accounts TO lms_portal;

GRANT INSERT (
    supabase_user_id,
    email,
    email_verified,
    display_name,
    status
) ON lms.accounts TO lms_portal;

GRANT UPDATE (
    email,
    email_verified,
    display_name,
    updated_at
) ON lms.accounts TO lms_portal;

GRANT SELECT ON lms.account_role_assignments TO lms_portal;

GRANT SELECT, INSERT, UPDATE ON lms.application_sessions TO lms_portal;

GRANT SELECT, INSERT (
    event_type,
    actor_account_id,
    target_account_id,
    session_id,
    request_id,
    detail
) ON lms.identity_audit_events TO lms_portal;

GRANT SELECT, INSERT, UPDATE ON lms.auth_rate_limits TO lms_portal;

-- ─── row-level security ─────────────────────────────────────────────────────

ALTER TABLE lms.accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.account_role_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.application_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.identity_audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.auth_rate_limits ENABLE ROW LEVEL SECURITY;

-- Accounts: visible only when scoped to the transaction's account_id or supabase_user_id.
CREATE POLICY accounts_portal_select ON lms.accounts
    FOR SELECT TO lms_portal
    USING (
        id = lms.current_account_id()
        OR supabase_user_id = lms.current_supabase_user_id()
    );

-- Accounts: runtime can insert only pending_approval records for the scoped Supabase user.
CREATE POLICY accounts_portal_insert ON lms.accounts
    FOR INSERT TO lms_portal
    WITH CHECK (
        supabase_user_id = lms.current_supabase_user_id()
        AND status = 'pending_approval'
        AND approved_at IS NULL
        AND approved_by_account_id IS NULL
        AND guardian_verified = false
    );

-- Accounts: runtime can update profile sync fields only for the scoped account.
CREATE POLICY accounts_portal_update ON lms.accounts
    FOR UPDATE TO lms_portal
    USING (
        id = lms.current_account_id()
        AND supabase_user_id = lms.current_supabase_user_id()
    )
    WITH CHECK (
        id = lms.current_account_id()
        AND supabase_user_id = lms.current_supabase_user_id()
    );

-- Role assignments: read-only for the scoped account.
CREATE POLICY role_assignments_portal_select ON lms.account_role_assignments
    FOR SELECT TO lms_portal
    USING (account_id = lms.current_account_id());

-- Sessions: visible only when scoped by token_hash, account_id, or supabase_user_id.
CREATE POLICY sessions_portal_select ON lms.application_sessions
    FOR SELECT TO lms_portal
    USING (
        token_hash = lms.current_session_token_hash()
        OR account_id = lms.current_account_id()
        OR supabase_user_id = lms.current_supabase_user_id()
    );

CREATE POLICY sessions_portal_insert ON lms.application_sessions
    FOR INSERT TO lms_portal
    WITH CHECK (
        account_id = lms.current_account_id()
        AND supabase_user_id = lms.current_supabase_user_id()
    );

CREATE POLICY sessions_portal_update ON lms.application_sessions
    FOR UPDATE TO lms_portal
    USING (
        token_hash = lms.current_session_token_hash()
        OR account_id = lms.current_account_id()
        OR supabase_user_id = lms.current_supabase_user_id()
    )
    WITH CHECK (
        token_hash = lms.current_session_token_hash()
        OR account_id = lms.current_account_id()
        OR supabase_user_id = lms.current_supabase_user_id()
    );

-- Identity audit events: append-only for the current transaction scope; bootstrap events
-- are reserved for the privileged maintenance/operator role.
CREATE POLICY identity_audit_portal_select ON lms.identity_audit_events
    FOR SELECT TO lms_portal
    USING (
        actor_account_id = lms.current_account_id()
        OR target_account_id = lms.current_account_id()
    );

CREATE POLICY identity_audit_portal_insert ON lms.identity_audit_events
    FOR INSERT TO lms_portal
    WITH CHECK (
        (actor_account_id IS NULL OR actor_account_id = lms.current_account_id())
        AND (target_account_id IS NULL OR target_account_id = lms.current_account_id())
        AND event_type != 'account_bootstrapped_admin'
    );

-- Rate limits: scoped strictly to the transaction's bucket_key.
CREATE POLICY rate_limits_portal_all ON lms.auth_rate_limits
    FOR ALL TO lms_portal
    USING (bucket_key = lms.current_rate_limit_key())
    WITH CHECK (bucket_key = lms.current_rate_limit_key());

COMMIT;

