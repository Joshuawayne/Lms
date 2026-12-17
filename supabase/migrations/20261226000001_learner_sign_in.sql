-- Migration: learner sign-in — parent-switched child accounts
-- Created:  2026-12-26
--
-- LOCAL ONLY / PENDING. Depends on 20261225000001_notifications.sql. Apply only with the pending
-- migrations before it, in order, after an explicit hosted-apply decision.
--
-- Decisions (2026-12-17, student portal spec):
--   * Every learner aged 6–17 gets their own account, but only when a verified guardian with
--     record access switches it on. The school never creates a child login by itself.
--   * Children sign in with a username, not an email: ages 6–8 with a picture PIN, 9–17 with a
--     password. The backend creates the sign-in identity under an internal address
--     (<username>@<learner login domain>); nothing is ever emailed to it.
--   * The parent can pause the login (sessions end at once; work is kept), resume it, and reset
--     the PIN or password. Teenagers may later add their own email to reset by themselves.
--   * The child's account has only the learner role and is attached to their learner profile.

BEGIN;

CREATE TABLE lms.learner_logins (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_profile_id      UUID NOT NULL UNIQUE REFERENCES lms.learner_profiles (id),
    account_id              UUID NOT NULL UNIQUE REFERENCES lms.accounts (id) ON DELETE CASCADE,
    username                TEXT NOT NULL UNIQUE CHECK (username ~ '^[a-z][a-z0-9._-]{2,29}$'),
    credential_kind         TEXT NOT NULL CHECK (credential_kind IN ('picture_pin', 'password')),
    status                  TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused')),
    created_by_account_id   UUID REFERENCES lms.accounts (id) ON DELETE SET NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    secret_changed_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

REVOKE ALL ON lms.learner_logins FROM PUBLIC;
ALTER TABLE lms.learner_logins ENABLE ROW LEVEL SECURITY;

-- Completed years of age today, or NULL without a date of birth.
CREATE OR REPLACE FUNCTION lms.age_in_years(p_dob date)
RETURNS integer
LANGUAGE sql
IMMUTABLE
AS $$
    SELECT CASE WHEN p_dob IS NULL THEN NULL
                ELSE date_part('year', age(current_date, p_dob))::integer END;
$$;

-- ─── parent: the sign-in state of each child ────────────────────────────────

CREATE OR REPLACE FUNCTION lms.parent_learner_logins()
RETURNS TABLE (
    learner_id uuid,
    first_name text,
    age_years integer,
    eligible boolean,
    reason text,
    username text,
    credential_kind text,
    status text,
    created_at timestamptz,
    secret_changed_at timestamptz
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT lp.id,
           COALESCE(lp.preferred_name, lp.first_name),
           lms.age_in_years(lp.date_of_birth),
           ll.id IS NULL AND lp.account_id IS NULL
               AND lms.age_in_years(lp.date_of_birth) BETWEEN 6 AND 17,
           CASE
               WHEN ll.id IS NOT NULL THEN NULL
               WHEN lp.account_id IS NOT NULL THEN 'This child already has an account.'
               WHEN lp.date_of_birth IS NULL THEN 'The school needs the child''s date of birth first.'
               WHEN lms.age_in_years(lp.date_of_birth) < 6 THEN 'Sign-in starts at age 6.'
               WHEN lms.age_in_years(lp.date_of_birth) > 17 THEN 'Learners aged 18 and over manage their own account.'
           END,
           ll.username, ll.credential_kind, ll.status, ll.created_at, ll.secret_changed_at
    FROM lms.guardian_learner_links l
    JOIN lms.guardian_profiles g ON g.id = l.guardian_profile_id
    JOIN lms.learner_profiles lp ON lp.id = l.learner_profile_id
    LEFT JOIN lms.learner_logins ll ON ll.learner_profile_id = lp.id
    WHERE g.account_id = lms.current_active_account_id()
      AND lms.has_verified_guardian_authority(lp.id)
    ORDER BY lp.first_name;
$$;

CREATE OR REPLACE FUNCTION lms.username_available(p_username text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT lms.current_active_account_id() IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM lms.learner_logins WHERE username = lower(btrim(p_username)));
$$;

-- ─── parent: switch sign-in on (after the backend created the identity) ─────

CREATE OR REPLACE FUNCTION lms.create_learner_login(
    p_learner_id uuid,
    p_username text,
    p_credential_kind text,
    p_supabase_user_id uuid,
    p_login_email text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_parent uuid := lms.current_active_account_id();
    v_lp lms.learner_profiles%ROWTYPE;
    v_age integer;
    v_account uuid;
    v_username text := lower(btrim(p_username));
BEGIN
    IF v_parent IS NULL OR NOT lms.has_verified_guardian_authority(p_learner_id) THEN
        RAISE EXCEPTION 'Unauthorized: verified guardian authority with record access is required.'
            USING ERRCODE = '42501';
    END IF;
    SELECT * INTO v_lp FROM lms.learner_profiles lp WHERE lp.id = p_learner_id FOR UPDATE;
    v_age := lms.age_in_years(v_lp.date_of_birth);
    IF v_age IS NULL THEN
        RAISE EXCEPTION 'The school needs the child''s date of birth before sign-in can be set up.'
            USING ERRCODE = '23514';
    END IF;
    IF v_age < 6 OR v_age > 17 THEN
        RAISE EXCEPTION 'Child sign-in is for ages 6 to 17.' USING ERRCODE = '23514';
    END IF;
    IF v_lp.account_id IS NOT NULL OR EXISTS (
        SELECT 1 FROM lms.learner_logins WHERE learner_profile_id = p_learner_id) THEN
        RAISE EXCEPTION 'Login conflict: this child already has a sign-in.' USING ERRCODE = 'P0001';
    END IF;
    IF EXISTS (SELECT 1 FROM lms.learner_logins WHERE username = v_username) THEN
        RAISE EXCEPTION 'Login conflict: that username is taken. Try another.' USING ERRCODE = 'P0001';
    END IF;
    IF (v_age <= 8) <> (p_credential_kind = 'picture_pin') THEN
        RAISE EXCEPTION 'Ages 6 to 8 use a picture PIN; ages 9 and up use a password.'
            USING ERRCODE = '23514';
    END IF;

    INSERT INTO lms.accounts (supabase_user_id, email, email_verified, guardian_verified,
                              display_name, status, approved_at, approved_by_account_id)
    VALUES (p_supabase_user_id, lower(btrim(p_login_email)), true, false,
            COALESCE(v_lp.preferred_name, v_lp.first_name), 'active', now(), v_parent)
    RETURNING id INTO v_account;

    INSERT INTO lms.account_role_assignments (account_id, role, assigned_by_account_id)
    VALUES (v_account, 'learner', v_parent);

    UPDATE lms.learner_profiles SET account_id = v_account WHERE id = p_learner_id;

    INSERT INTO lms.learner_logins (learner_profile_id, account_id, username, credential_kind,
                                    created_by_account_id)
    VALUES (p_learner_id, v_account, v_username, p_credential_kind, v_parent);

    INSERT INTO lms.identity_audit_events (event_type, actor_account_id, target_account_id, detail)
    VALUES ('role_assigned', v_parent, v_account,
            jsonb_build_object('action', 'learner_login_created', 'role', 'learner',
                               'learner_profile_id', p_learner_id, 'credential_kind', p_credential_kind));
    RETURN v_account;
END;
$$;

-- ─── parent: pause / resume, and the identity to reset ──────────────────────

CREATE OR REPLACE FUNCTION lms.set_learner_login_status(p_learner_id uuid, p_status text)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_parent uuid := lms.current_active_account_id();
    v_login lms.learner_logins%ROWTYPE;
BEGIN
    IF v_parent IS NULL OR NOT lms.has_verified_guardian_authority(p_learner_id) THEN
        RAISE EXCEPTION 'Unauthorized: verified guardian authority with record access is required.'
            USING ERRCODE = '42501';
    END IF;
    IF p_status NOT IN ('active', 'paused') THEN
        RAISE EXCEPTION 'Unknown sign-in status.' USING ERRCODE = '23514';
    END IF;
    SELECT * INTO v_login FROM lms.learner_logins WHERE learner_profile_id = p_learner_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'This child has no sign-in yet.' USING ERRCODE = 'P0002';
    END IF;
    IF v_login.status = p_status THEN
        RETURN;
    END IF;
    UPDATE lms.learner_logins SET status = p_status, updated_at = now() WHERE id = v_login.id;
    UPDATE lms.accounts
    SET status = CASE WHEN p_status = 'paused' THEN 'suspended'::lms.account_status
                      ELSE 'active'::lms.account_status END,
        suspended_reason = CASE WHEN p_status = 'paused' THEN 'Paused by parent' END
    WHERE id = v_login.account_id;
    IF p_status = 'paused' THEN
        UPDATE lms.application_sessions
        SET status = 'revoked', revoked_at = now(), revoked_reason = 'Sign-in paused by parent'
        WHERE account_id = v_login.account_id AND status = 'active';
    END IF;
    INSERT INTO lms.identity_audit_events (event_type, actor_account_id, target_account_id, detail)
    VALUES ('account_status_changed', v_parent, v_login.account_id,
            jsonb_build_object('action', 'learner_login_' || p_status, 'learner_profile_id', p_learner_id));
END;
$$;

-- Returns the identity whose PIN or password the backend should change, and records the change.
-- A reset also ends the child's open sessions, so an old device stays signed out.
CREATE OR REPLACE FUNCTION lms.begin_learner_secret_reset(p_learner_id uuid, p_credential_kind text)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_parent uuid := lms.current_active_account_id();
    v_login lms.learner_logins%ROWTYPE;
    v_age integer;
    v_supabase uuid;
BEGIN
    IF v_parent IS NULL OR NOT lms.has_verified_guardian_authority(p_learner_id) THEN
        RAISE EXCEPTION 'Unauthorized: verified guardian authority with record access is required.'
            USING ERRCODE = '42501';
    END IF;
    SELECT * INTO v_login FROM lms.learner_logins WHERE learner_profile_id = p_learner_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'This child has no sign-in yet.' USING ERRCODE = 'P0002';
    END IF;
    SELECT lms.age_in_years(lp.date_of_birth) INTO v_age FROM lms.learner_profiles lp WHERE lp.id = p_learner_id;
    IF (COALESCE(v_age, 9) <= 8) <> (p_credential_kind = 'picture_pin') THEN
        RAISE EXCEPTION 'Ages 6 to 8 use a picture PIN; ages 9 and up use a password.'
            USING ERRCODE = '23514';
    END IF;
    UPDATE lms.learner_logins
    SET credential_kind = p_credential_kind, secret_changed_at = now(), updated_at = now()
    WHERE id = v_login.id;
    UPDATE lms.application_sessions
    SET status = 'revoked', revoked_at = now(), revoked_reason = 'Sign-in reset by parent'
    WHERE account_id = v_login.account_id AND status = 'active';
    SELECT a.supabase_user_id INTO v_supabase FROM lms.accounts a WHERE a.id = v_login.account_id;
    INSERT INTO lms.identity_audit_events (event_type, actor_account_id, target_account_id, detail)
    VALUES ('account_status_changed', v_parent, v_login.account_id,
            jsonb_build_object('action', 'learner_secret_reset', 'learner_profile_id', p_learner_id));
    RETURN v_supabase;
END;
$$;

-- ─── learner: their own home ────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.learner_home()
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_lp lms.learner_profiles%ROWTYPE;
BEGIN
    SELECT lp.* INTO v_lp FROM lms.learner_profiles lp
    WHERE lp.account_id = lms.current_active_account_id() AND lp.account_id IS NOT NULL;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Unauthorized: learner account required.' USING ERRCODE = '42501';
    END IF;
    RETURN jsonb_build_object(
        'learner_id', v_lp.id,
        'first_name', COALESCE(v_lp.preferred_name, v_lp.first_name),
        'age_years', lms.age_in_years(v_lp.date_of_birth),
        'classes', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'class_id', pc.id, 'class_name', pc.name, 'program_title', p.title,
                'teacher_name', COALESCE(t.display_name, t.email)) ORDER BY pc.name)
            FROM lms.enrolments e
            JOIN lms.program_classes pc ON pc.id = e.class_id
            JOIN lms.programs p ON p.id = pc.program_id
            LEFT JOIN lms.accounts t ON t.id = pc.lead_teacher_account_id
            WHERE e.learner_profile_id = v_lp.id AND e.status = 'active'), '[]'::jsonb),
        'upcoming_sessions', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'session_id', cs.id, 'class_name', pc.name, 'on', cs.scheduled_on,
                'starts_at', cs.starts_at, 'ends_at', cs.ends_at, 'topic', cs.topic,
                'live_url', CASE WHEN r.status = 'open' THEN r.join_url END,
                'live_status', r.status)
                ORDER BY cs.scheduled_on, cs.starts_at NULLS LAST)
            FROM lms.enrolments e
            JOIN lms.program_classes pc ON pc.id = e.class_id
            JOIN lms.class_sessions cs ON cs.class_id = e.class_id AND cs.status = 'scheduled'
            LEFT JOIN lms.live_rooms r ON r.session_id = cs.id
            WHERE e.learner_profile_id = v_lp.id AND e.status = 'active'
              AND cs.scheduled_on BETWEEN current_date AND current_date + 14), '[]'::jsonb),
        'recent_feedback', COALESCE((
            SELECT jsonb_agg(x ORDER BY x->>'reviewed_at' DESC) FROM (
                SELECT jsonb_build_object(
                    'submission_id', s.id, 'assignment_title', a.title, 'status', s.status,
                    'feedback', s.feedback, 'next_step', s.next_step, 'reviewed_at', s.reviewed_at) AS x
                FROM lms.submissions s
                JOIN lms.enrolments e ON e.id = s.enrolment_id
                JOIN lms.assignments a ON a.id = s.assignment_id
                WHERE e.learner_profile_id = v_lp.id AND s.status IN ('reviewed', 'revision_requested')
                ORDER BY s.reviewed_at DESC
                LIMIT 3) q), '[]'::jsonb));
END;
$$;

-- ─── grants ─────────────────────────────────────────────────────────────────

REVOKE ALL ON FUNCTION lms.parent_learner_logins() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.username_available(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.create_learner_login(uuid, text, text, uuid, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.set_learner_login_status(uuid, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.begin_learner_secret_reset(uuid, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.learner_home() FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.parent_learner_logins() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.username_available(text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.create_learner_login(uuid, text, text, uuid, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.set_learner_login_status(uuid, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.begin_learner_secret_reset(uuid, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.learner_home() TO lms_portal;

COMMIT;
