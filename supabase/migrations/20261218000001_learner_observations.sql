-- Migration: learner observations, next-step follow-up and the teacher growth read model
-- Created:  2026-12-18
--
-- LOCAL ONLY / PENDING. Depends on 20261217000001_teacher_portal_reads.sql. Apply only with the
-- pending migrations before it, in order, after an explicit hosted-apply decision.
--
-- Growth model (plan.md, docs/product/assessment-model.md, docs/product/growth-design.md):
--   * An observation is descriptive evidence about one learner in one enrolment: what was seen,
--     in context (usually a session), filed under exactly one domain:
--       competency  - one of the seven KICD core competencies
--       value       - one of the eight values in the assessment brief
--       process     - a general note on how the learner worked (iteration, persistence, ...)
--     Domains are never combined into a score. There is NO rating column: "not yet observed" can
--     never be confused with a low judgment, and rubric ratings arrive later with agreed scales.
--   * A next step agreed with the learner stays "open" until the teacher marks it done or dropped,
--     with an optional note on whether it helped (step 5 of the recommendation loop).
--   * Observations are staff-only until a review-and-release workflow exists.
--
-- Security: lms_api has no access. Reads: administrators, or the lead teacher of the class the
-- enrolment belongs to. Writes only through the SECURITY DEFINER functions below, which check
-- lms.can_record_class_attendance (administrator or that class's lead teacher).

BEGIN;

CREATE TYPE lms.observation_domain AS ENUM ('competency', 'value', 'process');
CREATE TYPE lms.next_step_status AS ENUM ('open', 'done', 'dropped');

CREATE TABLE lms.learner_observations (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    enrolment_id             UUID NOT NULL REFERENCES lms.enrolments (id),
    session_id               UUID REFERENCES lms.class_sessions (id),
    observed_on              DATE NOT NULL,
    domain                   lms.observation_domain NOT NULL,
    focus                    TEXT NOT NULL,
    observation              TEXT NOT NULL CHECK (char_length(btrim(observation)) BETWEEN 5 AND 1000),
    evidence_note            TEXT CHECK (evidence_note IS NULL OR char_length(evidence_note) <= 500),
    feedback_given           TEXT CHECK (feedback_given IS NULL OR char_length(feedback_given) <= 500),
    next_step                TEXT CHECK (next_step IS NULL OR char_length(btrim(next_step)) BETWEEN 3 AND 300),
    next_step_status         lms.next_step_status,
    follow_up_note           TEXT CHECK (follow_up_note IS NULL OR char_length(follow_up_note) <= 300),
    followed_up_at           TIMESTAMPTZ,
    followed_up_by_account_id UUID REFERENCES lms.accounts (id),
    recorded_by_account_id   UUID REFERENCES lms.accounts (id),
    recorded_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- Only the agreed focus codes for each domain.
    CONSTRAINT learner_observations_focus_valid CHECK (
        (domain = 'competency' AND focus IN (
            'communication_collaboration', 'self_efficacy', 'critical_thinking_problem_solving',
            'creativity_imagination', 'citizenship', 'digital_literacy', 'learning_to_learn'))
        OR (domain = 'value' AND focus IN (
            'love', 'responsibility', 'respect', 'unity', 'peace', 'patriotism',
            'social_justice', 'integrity'))
        OR (domain = 'process' AND focus = 'general')
    ),
    -- A next step always has a status; no next step, no status or follow-up.
    CONSTRAINT learner_observations_next_step_consistency CHECK (
        (next_step IS NULL AND next_step_status IS NULL AND followed_up_at IS NULL)
        OR (next_step IS NOT NULL AND next_step_status IS NOT NULL)
    ),
    CONSTRAINT learner_observations_follow_up_consistency CHECK (
        (next_step_status IN ('done', 'dropped')) = (followed_up_at IS NOT NULL)
        OR next_step_status IS NULL
    )
);

CREATE INDEX learner_observations_enrolment_idx
    ON lms.learner_observations (enrolment_id, observed_on DESC);
CREATE INDEX learner_observations_open_steps_idx
    ON lms.learner_observations (enrolment_id) WHERE next_step_status = 'open';

CREATE TRIGGER learner_observations_set_updated_at
    BEFORE UPDATE ON lms.learner_observations
    FOR EACH ROW EXECUTE FUNCTION lms.set_updated_at();

CREATE TABLE lms.observation_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    observation_id      UUID NOT NULL REFERENCES lms.learner_observations (id),
    event_type          TEXT NOT NULL CHECK (event_type IN ('recorded', 'next_step_closed')),
    actor_account_id    UUID REFERENCES lms.accounts (id),
    detail              JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX observation_events_observation_idx ON lms.observation_events (observation_id);

-- ─── helpers ────────────────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.enrolment_class_id(p_enrolment_id uuid)
RETURNS uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT e.class_id FROM lms.enrolments e WHERE e.id = p_enrolment_id;
$$;

-- Administrators or the enrolment's lead teacher; raises 42501 otherwise (also for unknown ids,
-- so callers cannot probe which enrolments exist).
CREATE OR REPLACE FUNCTION lms.assert_can_teach_enrolment(p_enrolment_id uuid)
RETURNS uuid
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_class_id uuid := lms.enrolment_class_id(p_enrolment_id);
BEGIN
    IF v_class_id IS NULL OR NOT lms.can_record_class_attendance(v_class_id) THEN
        RAISE EXCEPTION 'Unauthorized: only an administrator or this class''s lead teacher can do this.'
            USING ERRCODE = '42501';
    END IF;
    RETURN v_class_id;
END;
$$;

-- ─── write workflows ────────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.record_learner_observation(
    p_enrolment_id uuid,
    p_session_id uuid,
    p_domain lms.observation_domain,
    p_focus text,
    p_observation text,
    p_evidence_note text,
    p_feedback_given text,
    p_next_step text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_class_id uuid := lms.assert_can_teach_enrolment(p_enrolment_id);
    v_session lms.class_sessions%ROWTYPE;
    v_observed_on date := current_date;
    v_next_step text := NULLIF(btrim(p_next_step), '');
    v_id uuid;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM lms.enrolments e WHERE e.id = p_enrolment_id AND e.status = 'active'
    ) THEN
        RAISE EXCEPTION 'Observations can only be recorded for an active enrolment.'
            USING ERRCODE = '23514';
    END IF;

    IF p_session_id IS NOT NULL THEN
        SELECT * INTO v_session FROM lms.class_sessions cs WHERE cs.id = p_session_id;
        IF NOT FOUND OR v_session.class_id <> v_class_id THEN
            RAISE EXCEPTION 'The session does not belong to this learner''s class.'
                USING ERRCODE = '23514';
        END IF;
        IF v_session.status = 'cancelled' THEN
            RAISE EXCEPTION 'The session was cancelled.' USING ERRCODE = '23514';
        END IF;
        IF v_session.scheduled_on > current_date THEN
            RAISE EXCEPTION 'Observations cannot be recorded for a future session.'
                USING ERRCODE = '23514';
        END IF;
        v_observed_on := v_session.scheduled_on;
    END IF;

    INSERT INTO lms.learner_observations (
        enrolment_id, session_id, observed_on, domain, focus, observation, evidence_note,
        feedback_given, next_step, next_step_status, recorded_by_account_id
    ) VALUES (
        p_enrolment_id, p_session_id, v_observed_on, p_domain, p_focus, btrim(p_observation),
        NULLIF(btrim(p_evidence_note), ''), NULLIF(btrim(p_feedback_given), ''), v_next_step,
        CASE WHEN v_next_step IS NULL THEN NULL ELSE 'open'::lms.next_step_status END,
        lms.current_account_id()
    )
    RETURNING id INTO v_id;

    INSERT INTO lms.observation_events (observation_id, event_type, actor_account_id, detail)
    VALUES (
        v_id, 'recorded', lms.current_account_id(),
        jsonb_build_object('domain', p_domain, 'focus', p_focus, 'session_id', p_session_id)
    );

    RETURN v_id;
END;
$$;

-- Close an open next step as done or dropped, with an optional "did it help?" note.
-- Closing an already-closed step with the same status is a safe replay.
CREATE OR REPLACE FUNCTION lms.close_observation_next_step(
    p_observation_id uuid,
    p_status lms.next_step_status,
    p_note text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_obs lms.learner_observations%ROWTYPE;
BEGIN
    SELECT * INTO v_obs FROM lms.learner_observations lo WHERE lo.id = p_observation_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Unauthorized: only an administrator or this class''s lead teacher can do this.'
            USING ERRCODE = '42501';
    END IF;
    PERFORM lms.assert_can_teach_enrolment(v_obs.enrolment_id);

    IF p_status NOT IN ('done', 'dropped') THEN
        RAISE EXCEPTION 'A next step can only be closed as done or dropped.' USING ERRCODE = '23514';
    END IF;
    IF v_obs.next_step IS NULL THEN
        RAISE EXCEPTION 'This observation has no next step.' USING ERRCODE = '23514';
    END IF;
    IF v_obs.next_step_status = p_status THEN
        RETURN v_obs.enrolment_id;
    END IF;
    IF v_obs.next_step_status <> 'open' THEN
        RAISE EXCEPTION 'Next step conflict: it was already closed as %.', v_obs.next_step_status
            USING ERRCODE = 'P0001';
    END IF;

    UPDATE lms.learner_observations lo
    SET next_step_status = p_status,
        follow_up_note = NULLIF(btrim(p_note), ''),
        followed_up_at = now(),
        followed_up_by_account_id = lms.current_account_id()
    WHERE lo.id = p_observation_id;

    INSERT INTO lms.observation_events (observation_id, event_type, actor_account_id, detail)
    VALUES (
        p_observation_id, 'next_step_closed', lms.current_account_id(),
        jsonb_build_object('status', p_status, 'note', NULLIF(btrim(p_note), ''))
    );
    RETURN v_obs.enrolment_id;
END;
$$;

-- ─── teacher read model ─────────────────────────────────────────────────────

-- One row per active learner in a class the caller teaches: attendance in context, observation
-- coverage and open next steps. Raw evidence only; the Python guidance rules turn it into
-- explainable suggestions and the fair observation focus.
CREATE OR REPLACE FUNCTION lms.teacher_class_growth(p_class_id uuid)
RETURNS TABLE (
    enrolment_id uuid,
    learner_name text,
    enrolled_on date,
    held_sessions integer,
    present integer,
    late integer,
    absent integer,
    excused integer,
    recent jsonb,
    observations_total integer,
    last_observed_on date,
    attended_since_last_observation integer,
    observed_focuses text[],
    open_next_steps jsonb
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF NOT lms.can_record_class_attendance(p_class_id) THEN
        RAISE EXCEPTION 'Unauthorized: only an administrator or this class''s lead teacher can do this.'
            USING ERRCODE = '42501';
    END IF;

    RETURN QUERY
    WITH roster AS (
        SELECT e.id AS eid, e.enrolled_at::date AS enrolled_on,
               lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name) AS name,
               lp.last_name, lp.first_name
        FROM lms.enrolments e
        JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
        WHERE e.class_id = p_class_id AND e.status = 'active'
    ),
    held AS (
        SELECT r.eid, cs.id AS sid, cs.scheduled_on, COALESCE(cs.starts_at, '00:00'::time) AS slot,
               ar.status AS att
        FROM roster r
        JOIN lms.class_sessions cs
          ON cs.class_id = p_class_id AND cs.status = 'held' AND cs.scheduled_on >= r.enrolled_on
        LEFT JOIN lms.attendance_records ar ON ar.session_id = cs.id AND ar.enrolment_id = r.eid
    ),
    obs AS (
        SELECT lo.enrolment_id AS eid, count(*)::int AS total, max(lo.observed_on) AS last_on,
               array_agg(DISTINCT lo.domain::text || ':' || lo.focus) AS focuses
        FROM lms.learner_observations lo
        WHERE lo.enrolment_id IN (SELECT eid FROM roster)
        GROUP BY lo.enrolment_id
    )
    SELECT
        r.eid,
        r.name,
        r.enrolled_on,
        (SELECT count(*)::int FROM held h WHERE h.eid = r.eid),
        (SELECT count(*)::int FROM held h WHERE h.eid = r.eid AND h.att = 'present'),
        (SELECT count(*)::int FROM held h WHERE h.eid = r.eid AND h.att = 'late'),
        (SELECT count(*)::int FROM held h WHERE h.eid = r.eid AND h.att = 'absent'),
        (SELECT count(*)::int FROM held h WHERE h.eid = r.eid AND h.att = 'excused'),
        COALESCE((
            SELECT jsonb_agg(jsonb_build_object('on', x.scheduled_on, 'status', x.att)
                             ORDER BY x.scheduled_on DESC, x.slot DESC)
            FROM (SELECT * FROM held h WHERE h.eid = r.eid
                  ORDER BY h.scheduled_on DESC, h.slot DESC LIMIT 3) x
        ), '[]'::jsonb),
        COALESCE(o.total, 0),
        o.last_on,
        (SELECT count(*)::int FROM held h
          WHERE h.eid = r.eid AND h.att IN ('present', 'late')
            AND (o.last_on IS NULL OR h.scheduled_on > o.last_on)),
        COALESCE(o.focuses, ARRAY[]::text[]),
        COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                       'id', lo.id, 'next_step', lo.next_step, 'agreed_on', lo.observed_on)
                     ORDER BY lo.observed_on, lo.recorded_at)
            FROM lms.learner_observations lo
            WHERE lo.enrolment_id = r.eid AND lo.next_step_status = 'open'
        ), '[]'::jsonb)
    FROM roster r
    LEFT JOIN obs o ON o.eid = r.eid
    ORDER BY r.last_name, r.first_name, r.eid;
END;
$$;

-- Everything the learner growth page needs for one enrolment, as one JSON document:
-- context, the held-session attendance timeline and the observations (newest first).
CREATE OR REPLACE FUNCTION lms.teacher_learner_growth(p_enrolment_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_class_id uuid := lms.assert_can_teach_enrolment(p_enrolment_id);
    v_result jsonb;
BEGIN
    SELECT jsonb_build_object(
        'enrolment_id', e.id,
        'enrolment_status', e.status,
        'enrolled_on', e.enrolled_at::date,
        'learner_name', lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name),
        'class_id', pc.id,
        'class_name', pc.name,
        'program_title', p.title,
        'attendance', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                       'session_id', cs.id, 'on', cs.scheduled_on, 'topic', cs.topic,
                       'status', ar.status, 'note', ar.note)
                     ORDER BY cs.scheduled_on DESC, cs.starts_at DESC NULLS LAST)
            FROM lms.class_sessions cs
            LEFT JOIN lms.attendance_records ar ON ar.session_id = cs.id AND ar.enrolment_id = e.id
            WHERE cs.class_id = v_class_id AND cs.status = 'held'
              AND cs.scheduled_on >= e.enrolled_at::date
        ), '[]'::jsonb),
        'observations', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                       'id', lo.id, 'session_id', lo.session_id, 'observed_on', lo.observed_on,
                       'domain', lo.domain, 'focus', lo.focus, 'observation', lo.observation,
                       'evidence_note', lo.evidence_note, 'feedback_given', lo.feedback_given,
                       'next_step', lo.next_step, 'next_step_status', lo.next_step_status,
                       'follow_up_note', lo.follow_up_note, 'followed_up_at', lo.followed_up_at,
                       'recorded_at', lo.recorded_at,
                       'recorded_by', COALESCE(acc.display_name, acc.email))
                     ORDER BY lo.observed_on DESC, lo.recorded_at DESC)
            FROM lms.learner_observations lo
            LEFT JOIN lms.accounts acc ON acc.id = lo.recorded_by_account_id
            WHERE lo.enrolment_id = e.id
        ), '[]'::jsonb)
    )
    INTO v_result
    FROM lms.enrolments e
    JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
    JOIN lms.program_classes pc ON pc.id = e.class_id
    JOIN lms.programs p ON p.id = pc.program_id
    WHERE e.id = p_enrolment_id;

    RETURN v_result;
END;
$$;

-- Open next steps across every class the caller leads (a teacher's follow-up list), oldest first.
CREATE OR REPLACE FUNCTION lms.teacher_open_next_steps()
RETURNS TABLE (
    observation_id uuid,
    enrolment_id uuid,
    learner_name text,
    class_id uuid,
    class_name text,
    next_step text,
    agreed_on date
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT lo.id, e.id,
           lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name),
           pc.id, pc.name, lo.next_step, lo.observed_on
    FROM lms.learner_observations lo
    JOIN lms.enrolments e ON e.id = lo.enrolment_id AND e.status = 'active'
    JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
    JOIN lms.program_classes pc ON pc.id = e.class_id
    WHERE lo.next_step_status = 'open'
      AND lms.is_class_lead_teacher(pc.id)
    ORDER BY lo.observed_on, lo.recorded_at, lo.id;
$$;

-- ─── grants and row level security ──────────────────────────────────────────

REVOKE ALL ON lms.learner_observations, lms.observation_events FROM PUBLIC;
GRANT SELECT ON lms.learner_observations TO lms_portal;
GRANT SELECT ON lms.observation_events TO lms_portal;

ALTER TABLE lms.learner_observations ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.observation_events ENABLE ROW LEVEL SECURITY;

CREATE POLICY learner_observations_portal_select ON lms.learner_observations
    FOR SELECT TO lms_portal
    USING (lms.can_record_class_attendance(lms.enrolment_class_id(enrolment_id)));

CREATE POLICY observation_events_portal_select ON lms.observation_events
    FOR SELECT TO lms_portal
    USING (
        EXISTS (
            SELECT 1 FROM lms.learner_observations lo
            WHERE lo.id = observation_id
              AND lms.can_record_class_attendance(lms.enrolment_class_id(lo.enrolment_id))
        )
    );

REVOKE ALL ON FUNCTION lms.enrolment_class_id(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.assert_can_teach_enrolment(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.record_learner_observation(uuid, uuid, lms.observation_domain, text, text, text, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.close_observation_next_step(uuid, lms.next_step_status, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.teacher_class_growth(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.teacher_learner_growth(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.teacher_open_next_steps() FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.enrolment_class_id(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.record_learner_observation(uuid, uuid, lms.observation_domain, text, text, text, text, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.close_observation_next_step(uuid, lms.next_step_status, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.teacher_class_growth(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.teacher_learner_growth(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.teacher_open_next_steps() TO lms_portal;

COMMIT;
