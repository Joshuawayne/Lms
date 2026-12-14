-- Migration: class sessions and attendance
-- Created:  2026-12-16
--
-- LOCAL ONLY / PENDING. Depends on 20261215000001_classes_and_enrolments.sql (and therefore on
-- 20261106000001). Apply all three together, in order, only after an explicit hosted-apply decision.
--
-- Gives every piece of learning evidence a "when and where":
--   * lms.class_sessions: one scheduled meeting of a class (date, optional times, topic), with a
--     scheduled -> held lifecycle, or cancelled with a reason.
--   * lms.attendance_records: one learner's attendance at one session, keyed by enrolment.
--     Statuses are present, late, absent and excused. "Not recorded" is the ABSENCE of a row and
--     is never stored as a status, so missing data stays distinguishable from an absence.
--   * lms.attendance_events: append-only audit of every change (who, from, to, note, when).
--
-- Growth model: attendance is context, not judgment. Nothing here produces a score, and
-- attendance must never be used to infer a learner's values or character (plan.md).
--
-- Security model:
--   * lms_api (public website) has no access.
--   * Reads: verified global administrators, or the class's lead teacher (active teacher role).
--   * Writes only through SECURITY DEFINER functions. Scheduling and cancelling sessions are
--     administrator actions; recording attendance is allowed to administrators and to the class's
--     lead teacher, so the teacher portal can use the same function later.

BEGIN;

CREATE TYPE lms.class_session_status AS ENUM (
    'scheduled',
    'held',
    'cancelled'
);

CREATE TYPE lms.attendance_status AS ENUM (
    'present',
    'late',
    'absent',
    'excused'
);

-- ─── sessions ───────────────────────────────────────────────────────────────

CREATE TABLE lms.class_sessions (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    class_id                UUID NOT NULL REFERENCES lms.program_classes (id),
    scheduled_on            DATE NOT NULL,
    starts_at               TIME,
    ends_at                 TIME,
    topic                   TEXT CHECK (topic IS NULL OR char_length(btrim(topic)) BETWEEN 1 AND 200),
    status                  lms.class_session_status NOT NULL DEFAULT 'scheduled',
    cancellation_reason     TEXT
                                CHECK (cancellation_reason IS NULL
                                       OR char_length(btrim(cancellation_reason)) BETWEEN 5 AND 500),
    created_by_account_id   UUID REFERENCES lms.accounts (id),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT class_sessions_time_range_valid CHECK (
        starts_at IS NULL OR ends_at IS NULL OR ends_at > starts_at
    ),
    CONSTRAINT class_sessions_cancellation_consistency CHECK (
        (status = 'cancelled' AND cancellation_reason IS NOT NULL)
        OR (status <> 'cancelled' AND cancellation_reason IS NULL)
    )
);

-- One meeting per class per date and start time (a missing start time counts as one slot).
CREATE UNIQUE INDEX class_sessions_slot_uidx
    ON lms.class_sessions (class_id, scheduled_on, COALESCE(starts_at, '00:00'::time));
CREATE INDEX class_sessions_class_date_idx ON lms.class_sessions (class_id, scheduled_on);

CREATE TRIGGER class_sessions_set_updated_at
    BEFORE UPDATE ON lms.class_sessions
    FOR EACH ROW EXECUTE FUNCTION lms.set_updated_at();

-- ─── attendance ─────────────────────────────────────────────────────────────

CREATE TABLE lms.attendance_records (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id              UUID NOT NULL REFERENCES lms.class_sessions (id),
    enrolment_id            UUID NOT NULL REFERENCES lms.enrolments (id),
    status                  lms.attendance_status NOT NULL,
    note                    TEXT CHECK (note IS NULL OR char_length(note) <= 300),
    recorded_by_account_id  UUID REFERENCES lms.accounts (id),
    recorded_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT attendance_records_session_enrolment_unique UNIQUE (session_id, enrolment_id)
);

CREATE INDEX attendance_records_enrolment_idx ON lms.attendance_records (enrolment_id);

CREATE TRIGGER attendance_records_set_updated_at
    BEFORE UPDATE ON lms.attendance_records
    FOR EACH ROW EXECUTE FUNCTION lms.set_updated_at();

CREATE TABLE lms.attendance_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    record_id           UUID NOT NULL REFERENCES lms.attendance_records (id),
    from_status         lms.attendance_status,
    to_status           lms.attendance_status NOT NULL,
    note                TEXT,
    actor_account_id    UUID REFERENCES lms.accounts (id),
    occurred_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX attendance_events_record_idx ON lms.attendance_events (record_id, occurred_at);

-- ─── authorization helpers ──────────────────────────────────────────────────

-- True when the caller has an active session, an active account, an active teacher role (global
-- or for this class's program) and is the class's lead teacher. MFA is not required for teachers.
CREATE OR REPLACE FUNCTION lms.is_class_lead_teacher(p_class_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT CASE
        WHEN lms.current_active_account_id() IS NULL THEN false
        ELSE EXISTS (
            SELECT 1
            FROM lms.program_classes pc
            JOIN lms.account_role_assignments ra
              ON ra.account_id = pc.lead_teacher_account_id
             AND ra.role = 'teacher'
             AND ra.status = 'active'
             AND (ra.program_id IS NULL OR ra.program_id = pc.program_id)
            WHERE pc.id = p_class_id
              AND pc.lead_teacher_account_id = lms.current_active_account_id()
        )
    END;
$$;

CREATE OR REPLACE FUNCTION lms.can_record_class_attendance(p_class_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT lms.is_verified_administrator() OR lms.is_class_lead_teacher(p_class_id);
$$;

-- ─── session workflows ──────────────────────────────────────────────────────

-- Schedule one or more sessions on the given dates. Dates that already have a session in the
-- same slot are skipped, so retrying the same schedule is safe. Returns only newly created rows.
CREATE OR REPLACE FUNCTION lms.schedule_class_sessions(
    p_class_id uuid,
    p_dates date[],
    p_starts_at time,
    p_ends_at time,
    p_topic text
)
RETURNS SETOF lms.class_sessions
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_class lms.program_classes%ROWTYPE;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;

    SELECT * INTO v_class FROM lms.program_classes pc WHERE pc.id = p_class_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Class % not found.', p_class_id USING ERRCODE = 'P0002';
    END IF;

    IF v_class.status IN ('completed', 'cancelled') THEN
        RAISE EXCEPTION 'Class is % and cannot have new sessions.', v_class.status
            USING ERRCODE = '23514';
    END IF;

    IF p_dates IS NULL OR cardinality(p_dates) = 0 OR cardinality(p_dates) > 60 THEN
        RAISE EXCEPTION 'Schedule between 1 and 60 session dates at a time.'
            USING ERRCODE = '23514';
    END IF;

    RETURN QUERY
    INSERT INTO lms.class_sessions AS cs (
        class_id, scheduled_on, starts_at, ends_at, topic, created_by_account_id
    )
    SELECT p_class_id, d, p_starts_at, p_ends_at, NULLIF(btrim(p_topic), ''), lms.current_account_id()
    FROM (SELECT DISTINCT unnest(p_dates) AS d) dates
    ON CONFLICT (class_id, scheduled_on, COALESCE(starts_at, '00:00'::time)) DO NOTHING
    RETURNING cs.*;
END;
$$;

-- Cancel a session that has no attendance yet. Sessions with records keep their history.
CREATE OR REPLACE FUNCTION lms.cancel_class_session(
    p_session_id uuid,
    p_reason text
)
RETURNS SETOF lms.class_sessions
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_session lms.class_sessions%ROWTYPE;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;

    SELECT * INTO v_session FROM lms.class_sessions cs WHERE cs.id = p_session_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Session % not found.', p_session_id USING ERRCODE = 'P0002';
    END IF;

    IF v_session.status = 'cancelled' THEN
        RETURN NEXT v_session;
        RETURN;
    END IF;

    IF EXISTS (SELECT 1 FROM lms.attendance_records ar WHERE ar.session_id = p_session_id) THEN
        RAISE EXCEPTION 'Session has attendance recorded and cannot be cancelled.'
            USING ERRCODE = '23514';
    END IF;

    IF p_reason IS NULL OR char_length(btrim(p_reason)) < 5 THEN
        RAISE EXCEPTION 'A cancellation reason of at least 5 characters is required.'
            USING ERRCODE = '23514';
    END IF;

    UPDATE lms.class_sessions cs
    SET status = 'cancelled', cancellation_reason = btrim(p_reason)
    WHERE cs.id = p_session_id
    RETURNING cs.* INTO v_session;

    RETURN NEXT v_session;
END;
$$;

-- ─── attendance workflow ────────────────────────────────────────────────────

-- Save the register for one session in a single transaction.
-- p_entries: JSON array of {"enrolment_id": uuid, "status": attendance_status, "note": text|null}.
-- Each enrolment must be an ACTIVE enrolment in the session's class. Unchanged entries write no
-- audit event. Learners left out of p_entries are untouched (they stay "not recorded").
-- Recording attendance marks a scheduled session as held. Returns the number of changed records.
CREATE OR REPLACE FUNCTION lms.record_session_attendance(
    p_session_id uuid,
    p_entries jsonb
)
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_session lms.class_sessions%ROWTYPE;
    v_class_status lms.class_status;
    v_entry jsonb;
    v_enrolment_id uuid;
    v_status lms.attendance_status;
    v_note text;
    v_existing lms.attendance_records%ROWTYPE;
    v_record_id uuid;
    v_changed integer := 0;
BEGIN
    SELECT * INTO v_session FROM lms.class_sessions cs WHERE cs.id = p_session_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Session % not found.', p_session_id USING ERRCODE = 'P0002';
    END IF;

    IF NOT lms.can_record_class_attendance(v_session.class_id) THEN
        RAISE EXCEPTION 'Unauthorized: an administrator or this class''s lead teacher is required.'
            USING ERRCODE = '42501';
    END IF;

    IF v_session.status = 'cancelled' THEN
        RAISE EXCEPTION 'Session was cancelled; attendance cannot be recorded.'
            USING ERRCODE = '23514';
    END IF;

    SELECT pc.status INTO v_class_status FROM lms.program_classes pc WHERE pc.id = v_session.class_id;
    IF v_class_status = 'cancelled' THEN
        RAISE EXCEPTION 'Class was cancelled; attendance cannot be recorded.'
            USING ERRCODE = '23514';
    END IF;

    IF v_session.scheduled_on > current_date THEN
        RAISE EXCEPTION 'Attendance can only be recorded on or after the session date (%).', v_session.scheduled_on
            USING ERRCODE = '23514';
    END IF;

    IF p_entries IS NULL OR jsonb_typeof(p_entries) <> 'array' OR jsonb_array_length(p_entries) = 0 THEN
        RAISE EXCEPTION 'Provide at least one attendance entry.' USING ERRCODE = '23514';
    END IF;

    FOR v_entry IN SELECT * FROM jsonb_array_elements(p_entries)
    LOOP
        v_enrolment_id := (v_entry->>'enrolment_id')::uuid;
        v_status := (v_entry->>'status')::lms.attendance_status;
        v_note := NULLIF(btrim(v_entry->>'note'), '');

        IF NOT EXISTS (
            SELECT 1 FROM lms.enrolments e
            WHERE e.id = v_enrolment_id
              AND e.class_id = v_session.class_id
              AND e.status = 'active'
        ) THEN
            RAISE EXCEPTION 'Enrolment % is not an active enrolment in this class.', v_enrolment_id
                USING ERRCODE = '23514';
        END IF;

        SELECT * INTO v_existing
        FROM lms.attendance_records ar
        WHERE ar.session_id = p_session_id AND ar.enrolment_id = v_enrolment_id
        FOR UPDATE;

        IF FOUND THEN
            IF v_existing.status = v_status AND v_existing.note IS NOT DISTINCT FROM v_note THEN
                CONTINUE;
            END IF;
            UPDATE lms.attendance_records ar
            SET status = v_status,
                note = v_note,
                recorded_by_account_id = lms.current_account_id(),
                recorded_at = now()
            WHERE ar.id = v_existing.id;
            v_record_id := v_existing.id;
        ELSE
            INSERT INTO lms.attendance_records (
                session_id, enrolment_id, status, note, recorded_by_account_id
            ) VALUES (
                p_session_id, v_enrolment_id, v_status, v_note, lms.current_account_id()
            )
            RETURNING id INTO v_record_id;
        END IF;

        INSERT INTO lms.attendance_events (
            record_id, from_status, to_status, note, actor_account_id
        ) VALUES (
            v_record_id,
            CASE WHEN v_existing.id IS NOT NULL THEN v_existing.status ELSE NULL END,
            v_status,
            v_note,
            lms.current_account_id()
        );
        v_changed := v_changed + 1;
        v_existing := NULL;
    END LOOP;

    IF v_session.status = 'scheduled' THEN
        UPDATE lms.class_sessions cs SET status = 'held' WHERE cs.id = p_session_id;
    END IF;

    RETURN v_changed;
END;
$$;

-- ─── grants ─────────────────────────────────────────────────────────────────

REVOKE ALL ON lms.class_sessions, lms.attendance_records, lms.attendance_events FROM PUBLIC;

GRANT SELECT ON lms.class_sessions TO lms_portal;
GRANT SELECT ON lms.attendance_records TO lms_portal;
GRANT SELECT ON lms.attendance_events TO lms_portal;

REVOKE ALL ON FUNCTION lms.is_class_lead_teacher(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.can_record_class_attendance(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.schedule_class_sessions(uuid, date[], time, time, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.cancel_class_session(uuid, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.record_session_attendance(uuid, jsonb) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.is_class_lead_teacher(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.can_record_class_attendance(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.schedule_class_sessions(uuid, date[], time, time, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.cancel_class_session(uuid, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.record_session_attendance(uuid, jsonb) TO lms_portal;

-- ─── row level security ─────────────────────────────────────────────────────

ALTER TABLE lms.class_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.attendance_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.attendance_events ENABLE ROW LEVEL SECURITY;

CREATE POLICY class_sessions_portal_select ON lms.class_sessions
    FOR SELECT TO lms_portal
    USING (lms.can_record_class_attendance(class_id));

CREATE POLICY attendance_records_portal_select ON lms.attendance_records
    FOR SELECT TO lms_portal
    USING (
        EXISTS (
            SELECT 1 FROM lms.class_sessions cs
            WHERE cs.id = session_id AND lms.can_record_class_attendance(cs.class_id)
        )
    );

CREATE POLICY attendance_events_portal_select ON lms.attendance_events
    FOR SELECT TO lms_portal
    USING (
        EXISTS (
            SELECT 1
            FROM lms.attendance_records ar
            JOIN lms.class_sessions cs ON cs.id = ar.session_id
            WHERE ar.id = record_id AND lms.can_record_class_attendance(cs.class_id)
        )
    );

COMMIT;
