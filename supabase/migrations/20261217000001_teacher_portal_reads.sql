-- Migration: teacher portal read model
-- Created:  2026-12-17
--
-- LOCAL ONLY / PENDING. Depends on 20261216000001_class_sessions_and_attendance.sql. Apply only with
-- the pending migrations before it, in order, after an explicit hosted-apply decision.
--
-- A teacher sees only the classes they lead, and for those only what teaching needs: class and
-- session details, attendance counts and learners' names. Teachers get NO direct table access to
-- learner profiles, enrolments, applications or guardians, so contact details, dates of birth,
-- guardian links and support notes stay administrator-only. Reads go through the SECURITY DEFINER
-- functions below, which check lms.is_class_lead_teacher() and return a fixed, minimal column set.
-- Attendance writes reuse lms.record_session_attendance (already open to the lead teacher).

BEGIN;

-- Display name for teaching: preferred name when given, otherwise first and last name.
CREATE OR REPLACE FUNCTION lms.learner_display_name(p_first text, p_preferred text, p_last text)
RETURNS text
LANGUAGE sql
IMMUTABLE
AS $$
    SELECT CASE
        WHEN p_preferred IS NOT NULL AND btrim(p_preferred) <> ''
            THEN btrim(p_preferred) || ' ' || btrim(p_last)
        ELSE btrim(p_first) || ' ' || btrim(p_last)
    END;
$$;

-- Classes the caller leads (not cancelled), with what needs attention: the next session and how
-- many past or today's sessions still have no register taken. Empty for anyone else.
CREATE OR REPLACE FUNCTION lms.teacher_classes()
RETURNS TABLE (
    class_id uuid,
    class_name text,
    program_id uuid,
    program_title text,
    class_status text,
    schedule_notes text,
    starts_on date,
    ends_on date,
    active_learners integer,
    next_session_id uuid,
    next_session_on date,
    next_session_starts_at time,
    registers_to_take integer
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT
        pc.id,
        pc.name,
        pc.program_id,
        p.title,
        pc.status::text,
        pc.schedule_notes,
        pc.starts_on,
        pc.ends_on,
        (SELECT count(*)::int FROM lms.enrolments e
          WHERE e.class_id = pc.id AND e.status = 'active'),
        nxt.id,
        nxt.scheduled_on,
        nxt.starts_at,
        (SELECT count(*)::int FROM lms.class_sessions cs
          WHERE cs.class_id = pc.id AND cs.status = 'scheduled'
            AND cs.scheduled_on <= current_date)
    FROM lms.program_classes pc
    JOIN lms.programs p ON p.id = pc.program_id
    LEFT JOIN LATERAL (
        SELECT cs.id, cs.scheduled_on, cs.starts_at
        FROM lms.class_sessions cs
        WHERE cs.class_id = pc.id
          AND cs.status <> 'cancelled'
          AND cs.scheduled_on >= current_date
        ORDER BY cs.scheduled_on, cs.starts_at NULLS FIRST
        LIMIT 1
    ) nxt ON true
    WHERE pc.lead_teacher_account_id = lms.current_active_account_id()
      AND pc.status <> 'cancelled'
      AND lms.is_class_lead_teacher(pc.id)
    ORDER BY pc.starts_on NULLS LAST, lower(pc.name);
$$;

CREATE OR REPLACE FUNCTION lms.assert_class_lead_teacher(p_class_id uuid)
RETURNS void
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF NOT lms.is_class_lead_teacher(p_class_id) THEN
        RAISE EXCEPTION 'Unauthorized: only this class''s lead teacher can view it.'
            USING ERRCODE = '42501';
    END IF;
END;
$$;

-- Sessions of one class the caller leads, with attendance counts.
CREATE OR REPLACE FUNCTION lms.teacher_class_sessions(p_class_id uuid)
RETURNS TABLE (
    id uuid,
    class_id uuid,
    class_name text,
    class_status text,
    scheduled_on date,
    starts_at time,
    ends_at time,
    topic text,
    status text,
    cancellation_reason text,
    created_at timestamptz,
    updated_at timestamptz,
    present_count integer,
    late_count integer,
    absent_count integer,
    excused_count integer,
    active_roster integer
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    PERFORM lms.assert_class_lead_teacher(p_class_id);
    RETURN QUERY
    SELECT
        cs.id, cs.class_id, pc.name, pc.status::text, cs.scheduled_on, cs.starts_at, cs.ends_at,
        cs.topic, cs.status::text, cs.cancellation_reason, cs.created_at, cs.updated_at,
        (count(ar.id) FILTER (WHERE ar.status = 'present'))::int,
        (count(ar.id) FILTER (WHERE ar.status = 'late'))::int,
        (count(ar.id) FILTER (WHERE ar.status = 'absent'))::int,
        (count(ar.id) FILTER (WHERE ar.status = 'excused'))::int,
        (SELECT count(*)::int FROM lms.enrolments e
          WHERE e.class_id = cs.class_id AND e.status = 'active')
    FROM lms.class_sessions cs
    JOIN lms.program_classes pc ON pc.id = cs.class_id
    LEFT JOIN lms.attendance_records ar ON ar.session_id = cs.id
    WHERE cs.class_id = p_class_id
    GROUP BY cs.id, pc.name, pc.status
    ORDER BY cs.scheduled_on, cs.starts_at NULLS FIRST, cs.id;
END;
$$;

-- One learner per row for a session the caller teaches: name only, today's status and note, and
-- their status at the class's previous held session (for the recap hint).
CREATE OR REPLACE FUNCTION lms.teacher_session_register(p_session_id uuid)
RETURNS TABLE (
    enrolment_id uuid,
    learner_profile_id uuid,
    learner_name text,
    enrolment_status text,
    status text,
    note text,
    recorded_at timestamptz,
    previous_status text
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_session lms.class_sessions%ROWTYPE;
    v_prev uuid;
BEGIN
    SELECT * INTO v_session FROM lms.class_sessions cs WHERE cs.id = p_session_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Unauthorized: only this class''s lead teacher can view it.'
            USING ERRCODE = '42501';
    END IF;
    PERFORM lms.assert_class_lead_teacher(v_session.class_id);

    SELECT cs2.id INTO v_prev
    FROM lms.class_sessions cs2
    WHERE cs2.class_id = v_session.class_id
      AND cs2.status = 'held'
      AND (cs2.scheduled_on, COALESCE(cs2.starts_at, '00:00'::time))
          < (v_session.scheduled_on, COALESCE(v_session.starts_at, '00:00'::time))
    ORDER BY cs2.scheduled_on DESC, COALESCE(cs2.starts_at, '00:00'::time) DESC
    LIMIT 1;

    RETURN QUERY
    SELECT
        e.id,
        e.learner_profile_id,
        lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name),
        e.status::text,
        ar.status::text,
        ar.note,
        ar.recorded_at,
        pr.status::text
    FROM lms.enrolments e
    JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
    LEFT JOIN lms.attendance_records ar
      ON ar.session_id = p_session_id AND ar.enrolment_id = e.id
    LEFT JOIN lms.attendance_records pr
      ON pr.session_id = v_prev AND pr.enrolment_id = e.id
    WHERE e.class_id = v_session.class_id
      AND (e.status = 'active' OR ar.id IS NOT NULL)
    ORDER BY lp.last_name, lp.first_name, e.id;
END;
$$;

REVOKE ALL ON FUNCTION lms.learner_display_name(text, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.teacher_classes() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.assert_class_lead_teacher(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.teacher_class_sessions(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.teacher_session_register(uuid) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.learner_display_name(text, text, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.teacher_classes() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.teacher_class_sessions(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.teacher_session_register(uuid) TO lms_portal;

COMMIT;
