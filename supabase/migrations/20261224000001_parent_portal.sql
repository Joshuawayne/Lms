-- Migration: parent portal — invitations and family read model
-- Created:  2026-12-24
--
-- LOCAL ONLY / PENDING. Depends on 20261223000001_live_classes.sql. Apply only with the pending
-- migrations before it, in order, after an explicit hosted-apply decision.
--
-- Decisions (2026-12-15):
--   * Parents get an account by invitation after their application: an administrator creates a
--     single-use invite link for a guardian profile that already has at least one VERIFIED link
--     with record access. The parent opens it, sets a password, and the account is created active,
--     with the parent role, already attached to their guardian profile.
--   * Parents see released and finished work only: attendance (context), upcoming sessions and
--     live links, reviewed work with teacher feedback, next steps, and RELEASED parent reports.
--     Raw observations, rubric judgments, teacher reflections and drafts are never exposed.
--   * Every read is gated by lms.has_verified_guardian_authority(learner) — a verified link with
--     record access, an active account and a live session — exactly as for /me/learners.
--
-- Invitation tokens: only a SHA-256 hash is stored; the plain token is shown once to the
-- administrator to send (email, SMS or WhatsApp). Tokens expire and are single-use; issuing a new
-- invitation revokes earlier open ones for the same guardian.

BEGIN;

CREATE TABLE lms.guardian_invitations (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guardian_profile_id     UUID NOT NULL REFERENCES lms.guardian_profiles (id),
    token_hash              BYTEA NOT NULL UNIQUE CHECK (octet_length(token_hash) = 32),
    email                   TEXT NOT NULL,
    created_by_account_id   UUID REFERENCES lms.accounts (id),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at              TIMESTAMPTZ NOT NULL,
    accepted_at             TIMESTAMPTZ,
    accepted_account_id     UUID REFERENCES lms.accounts (id),
    revoked_at              TIMESTAMPTZ,
    CONSTRAINT guardian_invitations_expiry CHECK (expires_at > created_at),
    CONSTRAINT guardian_invitations_accept_consistency CHECK (
        (accepted_at IS NULL) = (accepted_account_id IS NULL)
    ),
    CONSTRAINT guardian_invitations_single_outcome CHECK (accepted_at IS NULL OR revoked_at IS NULL)
);

CREATE INDEX guardian_invitations_profile_idx ON lms.guardian_invitations (guardian_profile_id, created_at DESC);

-- ─── administrator: issue an invitation ─────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.create_guardian_invitation(
    p_guardian_profile_id uuid,
    p_token_hash bytea,
    p_valid_days integer,
    p_identity_note text DEFAULT NULL
)
RETURNS TABLE (invitation_id uuid, email text, expires_at timestamptz)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_profile lms.guardian_profiles%ROWTYPE;
    v_id uuid;
    v_expires timestamptz := now() + make_interval(days => GREATEST(1, LEAST(COALESCE(p_valid_days, 7), 30)));
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;
    SELECT * INTO v_profile FROM lms.guardian_profiles g WHERE g.id = p_guardian_profile_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Guardian profile not found.' USING ERRCODE = 'P0002';
    END IF;
    IF v_profile.account_id IS NOT NULL THEN
        RAISE EXCEPTION 'Invitation conflict: this guardian already has a portal account.'
            USING ERRCODE = 'P0001';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM lms.guardian_learner_links l
        WHERE l.guardian_profile_id = p_guardian_profile_id
          AND l.status = 'verified' AND l.can_access_records
          AND l.authority_scope <> 'emergency_only'
    ) THEN
        RAISE EXCEPTION 'Verify this guardian''s relationship to a child (with record access) before inviting them.'
            USING ERRCODE = '23514';
    END IF;
    -- The portal requires a verified guardian identity. If it was not confirmed when the profile
    -- was created, the administrator confirms it here, with a note of how it was checked.
    IF NOT v_profile.identity_verified THEN
        IF p_identity_note IS NULL OR char_length(btrim(p_identity_note)) < 5 THEN
            RAISE EXCEPTION 'Confirm this guardian''s identity (how it was checked) before inviting them.'
                USING ERRCODE = '23514';
        END IF;
        UPDATE lms.guardian_profiles g
        SET identity_verified = true,
            identity_verified_at = now(),
            verified_by_account_id = lms.current_account_id()
        WHERE g.id = p_guardian_profile_id;
        INSERT INTO lms.identity_audit_events (event_type, actor_account_id, detail)
        VALUES ('account_status_changed', lms.current_account_id(),
                jsonb_build_object('action', 'guardian_identity_confirmed',
                                   'guardian_profile_id', p_guardian_profile_id,
                                   'notes', btrim(p_identity_note)));
    END IF;

    UPDATE lms.guardian_invitations gi
    SET revoked_at = now()
    WHERE gi.guardian_profile_id = p_guardian_profile_id
      AND gi.accepted_at IS NULL AND gi.revoked_at IS NULL;

    INSERT INTO lms.guardian_invitations (guardian_profile_id, token_hash, email, created_by_account_id, expires_at)
    VALUES (p_guardian_profile_id, p_token_hash, lower(btrim(v_profile.email)), lms.current_account_id(), v_expires)
    RETURNING id INTO v_id;

    INSERT INTO lms.identity_audit_events (event_type, actor_account_id, detail)
    VALUES ('account_status_changed', lms.current_account_id(),
            jsonb_build_object('action', 'guardian_invitation_created',
                               'guardian_profile_id', p_guardian_profile_id,
                               'invitation_id', v_id));

    RETURN QUERY SELECT v_id, lower(btrim(v_profile.email)), v_expires;
END;
$$;

-- Latest invitation state for a guardian (administrator screen).
CREATE OR REPLACE FUNCTION lms.guardian_invitation_status(p_guardian_profile_id uuid)
RETURNS TABLE (
    invitation_id uuid,
    email text,
    created_at timestamptz,
    expires_at timestamptz,
    accepted_at timestamptz,
    revoked_at timestamptz,
    has_account boolean,
    can_invite boolean,
    identity_verified boolean
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;
    RETURN QUERY
    SELECT gi.id, COALESCE(gi.email, g.email), gi.created_at, gi.expires_at, gi.accepted_at, gi.revoked_at,
           g.account_id IS NOT NULL,
           g.account_id IS NULL AND EXISTS (
               SELECT 1 FROM lms.guardian_learner_links l
               WHERE l.guardian_profile_id = g.id AND l.status = 'verified'
                 AND l.can_access_records AND l.authority_scope <> 'emergency_only'),
           g.identity_verified
    FROM lms.guardian_profiles g
    LEFT JOIN LATERAL (
        SELECT * FROM lms.guardian_invitations x
        WHERE x.guardian_profile_id = g.id ORDER BY x.created_at DESC LIMIT 1
    ) gi ON true
    WHERE g.id = p_guardian_profile_id;
END;
$$;

-- ─── public (lms_api): preview and accept ───────────────────────────────────

-- What the invite page may show before sign-up: first names and a masked email only.
CREATE OR REPLACE FUNCTION lms.preview_guardian_invitation(p_token_hash bytea)
RETURNS TABLE (
    state text,
    guardian_first_name text,
    masked_email text,
    children_first_names text[],
    expires_at timestamptz
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_inv lms.guardian_invitations%ROWTYPE;
    v_g lms.guardian_profiles%ROWTYPE;
    v_state text;
BEGIN
    SELECT * INTO v_inv FROM lms.guardian_invitations gi WHERE gi.token_hash = p_token_hash;
    IF NOT FOUND THEN
        RETURN QUERY SELECT 'invalid'::text, NULL::text, NULL::text, NULL::text[], NULL::timestamptz;
        RETURN;
    END IF;
    SELECT * INTO v_g FROM lms.guardian_profiles g WHERE g.id = v_inv.guardian_profile_id;
    v_state := CASE
        WHEN v_inv.accepted_at IS NOT NULL THEN 'used'
        WHEN v_inv.revoked_at IS NOT NULL THEN 'revoked'
        WHEN v_inv.expires_at <= now() THEN 'expired'
        WHEN v_g.account_id IS NOT NULL THEN 'used'
        ELSE 'valid' END;
    IF v_state <> 'valid' THEN
        RETURN QUERY SELECT v_state, NULL::text, NULL::text, NULL::text[], NULL::timestamptz;
        RETURN;
    END IF;
    RETURN QUERY
    SELECT 'valid'::text, v_g.first_name,
           left(split_part(v_inv.email, '@', 1), 2) || '•••@' || split_part(v_inv.email, '@', 2),
           ARRAY(
               SELECT COALESCE(lp.preferred_name, lp.first_name)
               FROM lms.guardian_learner_links l
               JOIN lms.learner_profiles lp ON lp.id = l.learner_profile_id
               WHERE l.guardian_profile_id = v_g.id AND l.status = 'verified' AND l.can_access_records
               ORDER BY lp.first_name),
           v_inv.expires_at;
END;
$$;

-- Accept: create the active parent account for the identity the backend just created, attach it
-- to the guardian profile and use up the invitation — all in one transaction.
CREATE OR REPLACE FUNCTION lms.accept_guardian_invitation(
    p_token_hash bytea,
    p_supabase_user_id uuid,
    p_email text,
    p_display_name text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_inv lms.guardian_invitations%ROWTYPE;
    v_g lms.guardian_profiles%ROWTYPE;
    v_account uuid;
BEGIN
    SELECT * INTO v_inv FROM lms.guardian_invitations gi WHERE gi.token_hash = p_token_hash FOR UPDATE;
    IF NOT FOUND OR v_inv.accepted_at IS NOT NULL OR v_inv.revoked_at IS NOT NULL
       OR v_inv.expires_at <= now() THEN
        RAISE EXCEPTION 'Invitation conflict: this invitation link is no longer valid.' USING ERRCODE = 'P0001';
    END IF;
    IF lower(btrim(p_email)) <> v_inv.email THEN
        RAISE EXCEPTION 'The account email must match the invitation.' USING ERRCODE = '23514';
    END IF;
    SELECT * INTO v_g FROM lms.guardian_profiles g WHERE g.id = v_inv.guardian_profile_id FOR UPDATE;
    IF v_g.account_id IS NOT NULL THEN
        RAISE EXCEPTION 'Invitation conflict: this guardian already has a portal account.' USING ERRCODE = 'P0001';
    END IF;
    IF EXISTS (SELECT 1 FROM lms.accounts a WHERE a.supabase_user_id = p_supabase_user_id) THEN
        RAISE EXCEPTION 'Invitation conflict: this sign-in identity already has an account.' USING ERRCODE = 'P0001';
    END IF;

    INSERT INTO lms.accounts (supabase_user_id, email, email_verified, guardian_verified, display_name,
                              status, approved_at, approved_by_account_id)
    VALUES (p_supabase_user_id, v_inv.email, true, v_g.identity_verified,
            NULLIF(btrim(p_display_name), ''), 'active', now(), v_inv.created_by_account_id)
    RETURNING id INTO v_account;

    INSERT INTO lms.account_role_assignments (account_id, role, assigned_by_account_id)
    VALUES (v_account, 'parent', v_inv.created_by_account_id);

    UPDATE lms.guardian_profiles g SET account_id = v_account WHERE g.id = v_g.id;
    UPDATE lms.document_acceptances da SET account_id = v_account
    WHERE da.guardian_profile_id = v_g.id AND da.account_id IS NULL;
    UPDATE lms.guardian_invitations gi
    SET accepted_at = now(), accepted_account_id = v_account
    WHERE gi.id = v_inv.id;

    INSERT INTO lms.identity_audit_events (event_type, actor_account_id, target_account_id, detail)
    VALUES ('role_assigned', v_inv.created_by_account_id, v_account,
            jsonb_build_object('action', 'guardian_invitation_accepted', 'role', 'parent',
                               'guardian_profile_id', v_g.id, 'invitation_id', v_inv.id));
    RETURN v_account;
END;
$$;

-- ─── parent read model ──────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.assert_guardian_authority(p_learner_id uuid)
RETURNS void
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF NOT lms.has_verified_guardian_authority(p_learner_id) THEN
        RAISE EXCEPTION 'Unauthorized: verified guardian authority with record access is required.'
            USING ERRCODE = '42501';
    END IF;
END;
$$;

-- The caller's children with verified record access, and their active enrolments.
CREATE OR REPLACE FUNCTION lms.parent_children()
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT COALESCE(jsonb_agg(jsonb_build_object(
        'learner_id', lp.id,
        'first_name', COALESCE(lp.preferred_name, lp.first_name),
        'display_name', lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name),
        'date_of_birth', lp.date_of_birth,
        'relationship', l.relationship,
        'enrolments', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'enrolment_id', e.id, 'class_id', pc.id, 'class_name', pc.name,
                'program_title', p.title, 'enrolled_on', e.enrolled_at::date,
                'teacher_name', COALESCE(t.display_name, t.email))
                ORDER BY e.enrolled_at DESC)
            FROM lms.enrolments e
            JOIN lms.program_classes pc ON pc.id = e.class_id
            JOIN lms.programs p ON p.id = pc.program_id
            LEFT JOIN lms.accounts t ON t.id = pc.lead_teacher_account_id
            WHERE e.learner_profile_id = lp.id AND e.status = 'active'
        ), '[]'::jsonb)
    ) ORDER BY lp.first_name), '[]'::jsonb)
    FROM lms.guardian_learner_links l
    JOIN lms.guardian_profiles g ON g.id = l.guardian_profile_id
    JOIN lms.learner_profiles lp ON lp.id = l.learner_profile_id
    WHERE g.account_id = lms.current_account_id()
      AND lms.has_verified_guardian_authority(lp.id);
$$;

-- One child's family view: held sessions (attendance as context), upcoming sessions with any live
-- link, reviewed work with teacher feedback, and released parent reports. Nothing else.
CREATE OR REPLACE FUNCTION lms.parent_child_view(p_learner_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    PERFORM lms.assert_guardian_authority(p_learner_id);
    RETURN (
        SELECT jsonb_build_object(
            'learner_id', lp.id,
            'first_name', COALESCE(lp.preferred_name, lp.first_name),
            'display_name', lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name),
            'held_sessions', COALESCE((
                SELECT jsonb_agg(jsonb_build_object(
                    'session_id', cs.id, 'class_name', pc.name, 'on', cs.scheduled_on,
                    'topic', cs.topic, 'status', ar.status)
                    ORDER BY cs.scheduled_on DESC, cs.starts_at DESC NULLS LAST)
                FROM lms.enrolments e
                JOIN lms.program_classes pc ON pc.id = e.class_id
                JOIN lms.class_sessions cs ON cs.class_id = e.class_id AND cs.status = 'held'
                                           AND cs.scheduled_on >= e.enrolled_at::date
                LEFT JOIN lms.attendance_records ar ON ar.session_id = cs.id AND ar.enrolment_id = e.id
                WHERE e.learner_profile_id = lp.id AND e.status = 'active'
                  AND cs.scheduled_on >= current_date - 120
            ), '[]'::jsonb),
            'upcoming_sessions', COALESCE((
                SELECT jsonb_agg(jsonb_build_object(
                    'session_id', cs.id, 'class_name', pc.name, 'program_title', p.title,
                    'on', cs.scheduled_on, 'starts_at', cs.starts_at, 'ends_at', cs.ends_at,
                    'topic', cs.topic,
                    'live_url', CASE WHEN r.status IN ('ready', 'open') THEN r.join_url END,
                    'live_status', r.status,
                    'recording_url', r.recording_url)
                    ORDER BY cs.scheduled_on, cs.starts_at NULLS LAST)
                FROM lms.enrolments e
                JOIN lms.program_classes pc ON pc.id = e.class_id
                JOIN lms.programs p ON p.id = pc.program_id
                JOIN lms.class_sessions cs ON cs.class_id = e.class_id AND cs.status = 'scheduled'
                LEFT JOIN lms.live_rooms r ON r.session_id = cs.id
                WHERE e.learner_profile_id = lp.id AND e.status = 'active'
                  AND cs.scheduled_on BETWEEN current_date AND current_date + 35
            ), '[]'::jsonb),
            'work', COALESCE((
                SELECT jsonb_agg(jsonb_build_object(
                    'submission_id', s.id, 'assignment_title', a.title, 'class_name', pc.name,
                    'category', v.category, 'attempt', s.attempt, 'status', s.status,
                    'evidence_note', s.evidence_note, 'evidence_url', s.evidence_url,
                    'feedback', s.feedback, 'next_step', s.next_step,
                    'submitted_at', s.submitted_at, 'reviewed_at', s.reviewed_at)
                    ORDER BY s.reviewed_at DESC)
                FROM lms.submissions s
                JOIN lms.enrolments e ON e.id = s.enrolment_id
                JOIN lms.assignments a ON a.id = s.assignment_id
                JOIN lms.activity_versions v ON v.id = a.activity_version_id
                JOIN lms.program_classes pc ON pc.id = a.class_id
                WHERE e.learner_profile_id = lp.id
                  AND s.status IN ('reviewed', 'revision_requested')
            ), '[]'::jsonb),
            'reports', COALESCE((
                SELECT jsonb_agg(jsonb_build_object(
                    'report_id', lr.id, 'version', lr.version, 'class_name', pc.name,
                    'program_title', p.title, 'period_start', lr.period_start,
                    'period_end', lr.period_end, 'released_at', lr.released_at,
                    'sections', lr.sections)
                    ORDER BY lr.released_at DESC)
                FROM lms.learner_reports lr
                JOIN lms.enrolments e ON e.id = lr.enrolment_id
                JOIN lms.program_classes pc ON pc.id = e.class_id
                JOIN lms.programs p ON p.id = pc.program_id
                WHERE e.learner_profile_id = lp.id
                  AND lr.audience = 'parent' AND lr.status = 'released'
            ), '[]'::jsonb)
        )
        FROM lms.learner_profiles lp
        WHERE lp.id = p_learner_id
    );
END;
$$;


-- Applications this parent has made (from the public form or the portal), with a plain stage, so
-- a parent always knows where a child's place stands. Matched by guardian profile or email.
CREATE OR REPLACE FUNCTION lms.parent_applications()
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    WITH me AS (
        SELECT g.id, lower(btrim(g.email)) AS email
        FROM lms.guardian_profiles g
        WHERE g.account_id = lms.current_account_id()
    )
    SELECT COALESCE(jsonb_agg(jsonb_build_object(
        'application_id', a.id,
        'reference', a.reference,
        'program_title', p.title,
        'program_slug', p.slug,
        'learner_name', a.learner_name,
        'status', a.status,
        'submitted_at', a.submitted_at,
        'stage', CASE
            WHEN a.status = 'rejected' THEN 'not_offered'
            WHEN a.status = 'withdrawn' THEN 'withdrawn'
            WHEN a.matched_learner_profile_id IS NOT NULL
                 AND lms.has_verified_guardian_authority(a.matched_learner_profile_id) THEN 'records_open'
            WHEN a.status = 'approved' THEN 'verifying_relationship'
            WHEN a.status = 'under_review' THEN 'under_review'
            ELSE 'received' END,
        'learner_id', CASE
            WHEN a.matched_learner_profile_id IS NOT NULL
                 AND lms.has_verified_guardian_authority(a.matched_learner_profile_id)
            THEN a.matched_learner_profile_id END
    ) ORDER BY a.submitted_at DESC), '[]'::jsonb)
    FROM lms.enrolment_applications a
    JOIN lms.programs p ON p.id = a.program_id
    JOIN me ON (a.matched_guardian_profile_id = me.id
                OR (a.matched_guardian_profile_id IS NULL AND lower(btrim(a.guardian_email)) = me.email));
$$;

-- ─── grants ─────────────────────────────────────────────────────────────────

REVOKE ALL ON lms.guardian_invitations FROM PUBLIC;
ALTER TABLE lms.guardian_invitations ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON FUNCTION lms.create_guardian_invitation(uuid, bytea, integer, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.guardian_invitation_status(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.preview_guardian_invitation(bytea) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.accept_guardian_invitation(bytea, uuid, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.assert_guardian_authority(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.parent_children() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.parent_child_view(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.parent_applications() FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.create_guardian_invitation(uuid, bytea, integer, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.guardian_invitation_status(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.preview_guardian_invitation(bytea) TO lms_api;
GRANT EXECUTE ON FUNCTION lms.accept_guardian_invitation(bytea, uuid, text, text) TO lms_api;
GRANT EXECUTE ON FUNCTION lms.parent_children() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.parent_child_view(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.parent_applications() TO lms_portal;

COMMIT;
