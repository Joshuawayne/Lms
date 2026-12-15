-- Migration: private teacher reflections
-- Created:  2026-12-20
--
-- LOCAL ONLY / PENDING. Depends on 20261219000001_project_assessments.sql. Apply only with the
-- pending migrations before it, in order, after an explicit hosted-apply decision.
--
-- A reflection is a teacher's private note on their own practice (docs/product/teacher-workload.md,
-- docs/product/growth-design.md "Private Reflection Notes"): how a session went and what to change,
-- or what support was tried for a learner and what happened. Visibility rule agreed for now:
--   * ONLY the author can read or change a reflection. Administrators cannot read it, it never
--     appears in reports, and it is never shown to learners or guardians.
--   * A reflection can be linked to a class, a session of that class or a learner in that class,
--     but only one the author leads when writing it. The author keeps their notes if the class
--     later moves to another teacher.
--   * Notes are archived, never hard-deleted, so the history of an intervention is not lost.
--
-- Security: lms_api has no access. lms_portal reads through author-only RLS; writes only through
-- the SECURITY DEFINER functions below.

BEGIN;

CREATE TYPE lms.reflection_kind AS ENUM ('session', 'learner_support', 'general');

CREATE TABLE lms.teacher_reflections (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    author_account_id   UUID NOT NULL REFERENCES lms.accounts (id),
    kind                lms.reflection_kind NOT NULL,
    class_id            UUID REFERENCES lms.program_classes (id),
    session_id          UUID REFERENCES lms.class_sessions (id),
    enrolment_id        UUID REFERENCES lms.enrolments (id),
    reflected_on        DATE NOT NULL DEFAULT current_date,
    what_worked         TEXT CHECK (what_worked IS NULL OR char_length(what_worked) <= 2000),
    what_to_change      TEXT CHECK (what_to_change IS NULL OR char_length(what_to_change) <= 2000),
    notes               TEXT CHECK (notes IS NULL OR char_length(notes) <= 4000),
    archived_at         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT teacher_reflections_has_content CHECK (
        char_length(btrim(COALESCE(what_worked, '') || COALESCE(what_to_change, '')
                          || COALESCE(notes, ''))) >= 3
    ),
    CONSTRAINT teacher_reflections_kind_links CHECK (
        (kind = 'session' AND session_id IS NOT NULL AND class_id IS NOT NULL AND enrolment_id IS NULL)
        OR (kind = 'learner_support' AND enrolment_id IS NOT NULL AND class_id IS NOT NULL
            AND session_id IS NULL)
        OR (kind = 'general' AND session_id IS NULL AND enrolment_id IS NULL)
    )
);

CREATE INDEX teacher_reflections_author_idx
    ON lms.teacher_reflections (author_account_id, reflected_on DESC);

CREATE TRIGGER teacher_reflections_set_updated_at
    BEFORE UPDATE ON lms.teacher_reflections
    FOR EACH ROW EXECUTE FUNCTION lms.set_updated_at();

-- ─── write workflows ────────────────────────────────────────────────────────

-- Create (p_id NULL) or update (p_id + p_expected_updated_at for an optimistic lock) a reflection.
-- The links are fixed at creation; an update changes only the text.
CREATE OR REPLACE FUNCTION lms.save_teacher_reflection(
    p_id uuid,
    p_expected_updated_at timestamptz,
    p_kind lms.reflection_kind,
    p_class_id uuid,
    p_session_id uuid,
    p_enrolment_id uuid,
    p_what_worked text,
    p_what_to_change text,
    p_notes text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_author uuid := lms.current_active_account_id();
    v_row lms.teacher_reflections%ROWTYPE;
    v_class uuid := p_class_id;
    v_on date := current_date;
    v_id uuid;
BEGIN
    IF v_author IS NULL OR NOT lms.is_active_teacher() THEN
        RAISE EXCEPTION 'Unauthorized: an active teacher role is required.' USING ERRCODE = '42501';
    END IF;

    IF p_id IS NOT NULL THEN
        SELECT * INTO v_row FROM lms.teacher_reflections tr
        WHERE tr.id = p_id AND tr.author_account_id = v_author
        FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Reflection not found.' USING ERRCODE = 'P0002';
        END IF;
        IF v_row.archived_at IS NOT NULL THEN
            RAISE EXCEPTION 'Archived reflections cannot be changed.' USING ERRCODE = '23514';
        END IF;
        IF p_expected_updated_at IS NULL OR v_row.updated_at <> p_expected_updated_at THEN
            RAISE EXCEPTION 'Reflection conflict: it changed since you opened it.'
                USING ERRCODE = 'P0001';
        END IF;
        UPDATE lms.teacher_reflections tr
        SET what_worked = NULLIF(btrim(p_what_worked), ''),
            what_to_change = NULLIF(btrim(p_what_to_change), ''),
            notes = NULLIF(btrim(p_notes), '')
        WHERE tr.id = p_id;
        RETURN p_id;
    END IF;

    -- Resolve and check links: only classes, sessions and learners the author leads.
    IF p_session_id IS NOT NULL THEN
        SELECT cs.class_id, cs.scheduled_on INTO v_class, v_on
        FROM lms.class_sessions cs WHERE cs.id = p_session_id;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Reflection link not found.' USING ERRCODE = 'P0002';
        END IF;
    ELSIF p_enrolment_id IS NOT NULL THEN
        v_class := lms.enrolment_class_id(p_enrolment_id);
        IF v_class IS NULL THEN
            RAISE EXCEPTION 'Reflection link not found.' USING ERRCODE = 'P0002';
        END IF;
    END IF;
    IF p_class_id IS NOT NULL AND v_class <> p_class_id THEN
        RAISE EXCEPTION 'The session or learner does not belong to that class.' USING ERRCODE = '23514';
    END IF;
    IF v_class IS NOT NULL AND NOT lms.is_class_lead_teacher(v_class) THEN
        RAISE EXCEPTION 'Reflection link not found.' USING ERRCODE = 'P0002';
    END IF;
    IF p_session_id IS NOT NULL AND v_on > current_date THEN
        RAISE EXCEPTION 'You can reflect on a session once it has happened.' USING ERRCODE = '23514';
    END IF;
    IF p_session_id IS NULL THEN
        v_on := current_date;
    END IF;

    INSERT INTO lms.teacher_reflections (
        author_account_id, kind, class_id, session_id, enrolment_id, reflected_on,
        what_worked, what_to_change, notes
    ) VALUES (
        v_author, p_kind, v_class, p_session_id, p_enrolment_id, v_on,
        NULLIF(btrim(p_what_worked), ''), NULLIF(btrim(p_what_to_change), ''),
        NULLIF(btrim(p_notes), '')
    )
    RETURNING id INTO v_id;
    RETURN v_id;
END;
$$;

CREATE OR REPLACE FUNCTION lms.archive_teacher_reflection(p_id uuid)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    UPDATE lms.teacher_reflections tr
    SET archived_at = COALESCE(tr.archived_at, now())
    WHERE tr.id = p_id AND tr.author_account_id = lms.current_active_account_id();
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Reflection not found.' USING ERRCODE = 'P0002';
    END IF;
END;
$$;

-- ─── reads (author only) ────────────────────────────────────────────────────

-- The caller's own reflections with display context, newest first. Optional filters.
CREATE OR REPLACE FUNCTION lms.my_teacher_reflections(
    p_class_id uuid,
    p_enrolment_id uuid,
    p_include_archived boolean
)
RETURNS TABLE (
    id uuid,
    kind lms.reflection_kind,
    class_id uuid,
    class_name text,
    session_id uuid,
    session_on date,
    session_topic text,
    enrolment_id uuid,
    learner_name text,
    reflected_on date,
    what_worked text,
    what_to_change text,
    notes text,
    archived_at timestamptz,
    created_at timestamptz,
    updated_at timestamptz
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT tr.id, tr.kind, tr.class_id, pc.name, tr.session_id, cs.scheduled_on, cs.topic,
           tr.enrolment_id,
           CASE WHEN e.id IS NULL THEN NULL
                ELSE lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name) END,
           tr.reflected_on, tr.what_worked, tr.what_to_change, tr.notes, tr.archived_at,
           tr.created_at, tr.updated_at
    FROM lms.teacher_reflections tr
    LEFT JOIN lms.program_classes pc ON pc.id = tr.class_id
    LEFT JOIN lms.class_sessions cs ON cs.id = tr.session_id
    LEFT JOIN lms.enrolments e ON e.id = tr.enrolment_id
    LEFT JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
    WHERE tr.author_account_id = lms.current_active_account_id()
      AND (p_class_id IS NULL OR tr.class_id = p_class_id)
      AND (p_enrolment_id IS NULL OR tr.enrolment_id = p_enrolment_id)
      AND (p_include_archived OR tr.archived_at IS NULL)
    ORDER BY tr.reflected_on DESC, tr.created_at DESC
    LIMIT 200;
$$;

-- Held sessions in the caller's classes during the last p_days days with no session reflection by
-- the caller yet: gentle prompts, never a requirement.
CREATE OR REPLACE FUNCTION lms.teacher_sessions_to_reflect(p_days integer)
RETURNS TABLE (
    session_id uuid,
    class_id uuid,
    class_name text,
    scheduled_on date,
    topic text
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT cs.id, pc.id, pc.name, cs.scheduled_on, cs.topic
    FROM lms.class_sessions cs
    JOIN lms.program_classes pc ON pc.id = cs.class_id
    WHERE cs.status = 'held'
      AND cs.scheduled_on BETWEEN current_date - GREATEST(LEAST(p_days, 60), 1) AND current_date
      AND lms.is_class_lead_teacher(pc.id)
      AND NOT EXISTS (
          SELECT 1 FROM lms.teacher_reflections tr
          WHERE tr.session_id = cs.id
            AND tr.author_account_id = lms.current_active_account_id()
            AND tr.archived_at IS NULL
      )
    ORDER BY cs.scheduled_on DESC, cs.starts_at DESC NULLS LAST;
$$;

-- ─── grants and row level security ──────────────────────────────────────────

REVOKE ALL ON lms.teacher_reflections FROM PUBLIC;
GRANT SELECT ON lms.teacher_reflections TO lms_portal;
ALTER TABLE lms.teacher_reflections ENABLE ROW LEVEL SECURITY;

-- Author only: not administrators, not other teachers.
CREATE POLICY teacher_reflections_author_select ON lms.teacher_reflections
    FOR SELECT TO lms_portal
    USING (author_account_id = lms.current_active_account_id());

REVOKE ALL ON FUNCTION lms.save_teacher_reflection(uuid, timestamptz, lms.reflection_kind, uuid, uuid, uuid, text, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.archive_teacher_reflection(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.my_teacher_reflections(uuid, uuid, boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.teacher_sessions_to_reflect(integer) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.save_teacher_reflection(uuid, timestamptz, lms.reflection_kind, uuid, uuid, uuid, text, text, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.archive_teacher_reflection(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.my_teacher_reflections(uuid, uuid, boolean) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.teacher_sessions_to_reflect(integer) TO lms_portal;

COMMIT;
