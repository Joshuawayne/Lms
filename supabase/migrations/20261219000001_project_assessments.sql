-- Migration: versioned rubrics and practical project assessment
-- Created:  2026-12-19
--
-- LOCAL ONLY / PENDING. Depends on 20261218000001_learner_observations.sql. Apply only with the
-- pending migrations before it, in order, after an explicit hosted-apply decision.
--
-- Assessment model (plan.md "Practical project assessment", docs/product/assessment-model.md):
--   * A rubric is a versioned list of criteria. A published version never changes: "editing" a
--     rubric publishes the next version in the same family, so every historical assessment keeps
--     the exact criteria it was judged against.
--   * A project assessment rates a learner's project per criterion on the example scale
--     Beginning / Developing / Achieving / Exceeding. A criterion with no rating row was not
--     assessed (uncertainty), never "Beginning". There is NO total, average or overall grade:
--     aggregation rules and thresholds still need agreement (plan.md), and project performance is
--     kept separate from competencies and values.
--   * Group projects record the learner's own contribution; each learner gets their own judgment.
--   * An optional next step stays open until the teacher closes it, like observation next steps.
--   * Staff-only until a reviewed release workflow exists.
--
-- Security: lms_api has no access. Rubrics are readable by active teachers and administrators;
-- assessments by administrators and the lead teacher of the learner's class. All writes go through
-- the SECURITY DEFINER functions below.

BEGIN;

CREATE TYPE lms.rubric_level AS ENUM ('beginning', 'developing', 'achieving', 'exceeding');

CREATE TABLE lms.rubrics (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    family_id               UUID NOT NULL,
    version                 INTEGER NOT NULL CHECK (version >= 1),
    title                   TEXT NOT NULL CHECK (char_length(btrim(title)) BETWEEN 3 AND 120),
    description             TEXT CHECK (description IS NULL OR char_length(description) <= 500),
    created_by_account_id   UUID REFERENCES lms.accounts (id),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT rubrics_family_version_unique UNIQUE (family_id, version)
);

CREATE TABLE lms.rubric_criteria (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rubric_id   UUID NOT NULL REFERENCES lms.rubrics (id),
    position    SMALLINT NOT NULL CHECK (position BETWEEN 1 AND 12),
    label       TEXT NOT NULL CHECK (char_length(btrim(label)) BETWEEN 2 AND 80),
    look_for    TEXT NOT NULL CHECK (char_length(btrim(look_for)) BETWEEN 3 AND 300),
    CONSTRAINT rubric_criteria_position_unique UNIQUE (rubric_id, position),
    CONSTRAINT rubric_criteria_id_rubric_unique UNIQUE (id, rubric_id)
);

CREATE TABLE lms.project_assessments (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    enrolment_id                UUID NOT NULL REFERENCES lms.enrolments (id),
    rubric_id                   UUID NOT NULL REFERENCES lms.rubrics (id),
    session_id                  UUID REFERENCES lms.class_sessions (id),
    assessed_on                 DATE NOT NULL,
    project_title               TEXT NOT NULL CHECK (char_length(btrim(project_title)) BETWEEN 3 AND 120),
    group_project               BOOLEAN NOT NULL DEFAULT false,
    contribution                TEXT CHECK (contribution IS NULL OR char_length(contribution) <= 500),
    overall_feedback            TEXT CHECK (overall_feedback IS NULL OR char_length(overall_feedback) <= 1000),
    evidence_note               TEXT CHECK (evidence_note IS NULL OR char_length(evidence_note) <= 500),
    next_step                   TEXT CHECK (next_step IS NULL OR char_length(btrim(next_step)) BETWEEN 3 AND 300),
    next_step_status            lms.next_step_status,
    follow_up_note              TEXT CHECK (follow_up_note IS NULL OR char_length(follow_up_note) <= 300),
    followed_up_at              TIMESTAMPTZ,
    followed_up_by_account_id   UUID REFERENCES lms.accounts (id),
    recorded_by_account_id      UUID REFERENCES lms.accounts (id),
    recorded_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT project_assessments_group_contribution CHECK (
        NOT group_project OR char_length(btrim(COALESCE(contribution, ''))) >= 5
    ),
    CONSTRAINT project_assessments_next_step_consistency CHECK (
        (next_step IS NULL AND next_step_status IS NULL AND followed_up_at IS NULL)
        OR (next_step IS NOT NULL AND next_step_status IS NOT NULL)
    )
);

CREATE INDEX project_assessments_enrolment_idx
    ON lms.project_assessments (enrolment_id, assessed_on DESC);
CREATE INDEX project_assessments_open_steps_idx
    ON lms.project_assessments (enrolment_id) WHERE next_step_status = 'open';

CREATE TABLE lms.project_assessment_ratings (
    assessment_id   UUID NOT NULL REFERENCES lms.project_assessments (id),
    criterion_id    UUID NOT NULL REFERENCES lms.rubric_criteria (id),
    level           lms.rubric_level NOT NULL,
    comment         TEXT CHECK (comment IS NULL OR char_length(comment) <= 300),
    PRIMARY KEY (assessment_id, criterion_id)
);

CREATE TABLE lms.assessment_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assessment_id       UUID REFERENCES lms.project_assessments (id),
    rubric_id           UUID REFERENCES lms.rubrics (id),
    event_type          TEXT NOT NULL CHECK (event_type IN ('rubric_published', 'recorded', 'next_step_closed')),
    actor_account_id    UUID REFERENCES lms.accounts (id),
    detail              JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT assessment_events_subject CHECK (assessment_id IS NOT NULL OR rubric_id IS NOT NULL)
);

-- ─── built-in rubric (plan.md example criteria; not official KICD descriptors) ──

WITH r AS (
    INSERT INTO lms.rubrics (id, family_id, version, title, description)
    VALUES (
        '5f0b6a8e-1c3d-4e2f-9a7b-000000000001', '5f0b6a8e-1c3d-4e2f-9a7b-000000000001', 1,
        'Practical project',
        'Jjenga Code default for builds such as an Arduino traffic light, a Scratch game or a web page.'
    )
    RETURNING id
)
INSERT INTO lms.rubric_criteria (rubric_id, position, label, look_for)
SELECT r.id, c.position, c.label, c.look_for
FROM r, (VALUES
    (1, 'Understanding', 'Explains the intended sequence and its purpose.'),
    (2, 'Technical skills', 'Connects components and uses or writes code appropriately.'),
    (3, 'Problem solving', 'Finds errors, tries solutions and explains a debugging decision.'),
    (4, 'Creativity', 'Improves the design or adds an original, useful feature.'),
    (5, 'Functionality', 'Demonstrates that the project performs its intended task.'),
    (6, 'Communication', 'Explains how the circuit and code work.'),
    (7, 'Collaboration', 'Contributes fairly and explains an individual contribution.')
) AS c(position, label, look_for);

-- ─── helpers ────────────────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.is_active_teacher()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT lms.current_active_account_id() IS NOT NULL AND EXISTS (
        SELECT 1 FROM lms.account_role_assignments ra
        WHERE ra.account_id = lms.current_active_account_id()
          AND ra.role = 'teacher'
          AND ra.status = 'active'
    );
$$;

CREATE OR REPLACE FUNCTION lms.can_use_rubrics()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT lms.is_active_teacher() OR lms.is_verified_administrator();
$$;

-- ─── rubric versions ────────────────────────────────────────────────────────

-- Publish a rubric. With p_based_on (any version of a family) it publishes the next version of
-- that family; earlier versions stay untouched for the assessments that used them.
-- p_criteria: [{"label": "...", "look_for": "..."}, ...] (1–12, in order).
CREATE OR REPLACE FUNCTION lms.publish_rubric(
    p_title text,
    p_description text,
    p_criteria jsonb,
    p_based_on uuid
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_family uuid;
    v_version integer := 1;
    v_id uuid := gen_random_uuid();
    v_count integer;
    v_item jsonb;
    v_position smallint := 0;
BEGIN
    IF NOT lms.can_use_rubrics() THEN
        RAISE EXCEPTION 'Unauthorized: teacher or administrator authority is required.'
            USING ERRCODE = '42501';
    END IF;
    IF p_criteria IS NULL OR jsonb_typeof(p_criteria) <> 'array' THEN
        RAISE EXCEPTION 'Criteria must be a list.' USING ERRCODE = '23514';
    END IF;
    v_count := jsonb_array_length(p_criteria);
    IF v_count < 1 OR v_count > 12 THEN
        RAISE EXCEPTION 'A rubric needs 1 to 12 criteria.' USING ERRCODE = '23514';
    END IF;

    IF p_based_on IS NULL THEN
        v_family := v_id;
    ELSE
        SELECT r.family_id INTO v_family FROM lms.rubrics r WHERE r.id = p_based_on;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Rubric not found.' USING ERRCODE = 'P0002';
        END IF;
        PERFORM 1 FROM lms.rubrics r WHERE r.family_id = v_family FOR UPDATE;
        SELECT max(r.version) + 1 INTO v_version FROM lms.rubrics r WHERE r.family_id = v_family;
    END IF;

    INSERT INTO lms.rubrics (id, family_id, version, title, description, created_by_account_id)
    VALUES (v_id, v_family, v_version, btrim(p_title), NULLIF(btrim(p_description), ''),
            lms.current_account_id());

    FOR v_item IN SELECT * FROM jsonb_array_elements(p_criteria) LOOP
        v_position := v_position + 1;
        INSERT INTO lms.rubric_criteria (rubric_id, position, label, look_for)
        VALUES (v_id, v_position, btrim(v_item ->> 'label'), btrim(v_item ->> 'look_for'));
    END LOOP;

    INSERT INTO lms.assessment_events (rubric_id, event_type, actor_account_id, detail)
    VALUES (v_id, 'rubric_published', lms.current_account_id(),
            jsonb_build_object('family_id', v_family, 'version', v_version));
    RETURN v_id;
END;
$$;

-- ─── project assessment ─────────────────────────────────────────────────────

-- p_ratings: [{"criterion_id": "...", "level": "achieving", "comment": "..."}, ...].
-- Criteria left out were not assessed. At least one rating is required.
CREATE OR REPLACE FUNCTION lms.record_project_assessment(
    p_enrolment_id uuid,
    p_rubric_id uuid,
    p_session_id uuid,
    p_project_title text,
    p_group_project boolean,
    p_contribution text,
    p_ratings jsonb,
    p_overall_feedback text,
    p_evidence_note text,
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
    v_assessed_on date := current_date;
    v_next_step text := NULLIF(btrim(p_next_step), '');
    v_id uuid;
    v_item jsonb;
    v_rated integer := 0;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM lms.enrolments e WHERE e.id = p_enrolment_id AND e.status = 'active'
    ) THEN
        RAISE EXCEPTION 'Assessments can only be recorded for an active enrolment.'
            USING ERRCODE = '23514';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM lms.rubrics r WHERE r.id = p_rubric_id) THEN
        RAISE EXCEPTION 'The rubric does not exist.' USING ERRCODE = '23514';
    END IF;
    IF p_ratings IS NULL OR jsonb_typeof(p_ratings) <> 'array' OR jsonb_array_length(p_ratings) = 0 THEN
        RAISE EXCEPTION 'Rate at least one criterion.' USING ERRCODE = '23514';
    END IF;

    IF p_session_id IS NOT NULL THEN
        SELECT * INTO v_session FROM lms.class_sessions cs WHERE cs.id = p_session_id;
        IF NOT FOUND OR v_session.class_id <> v_class_id THEN
            RAISE EXCEPTION 'The session does not belong to this learner''s class.'
                USING ERRCODE = '23514';
        END IF;
        IF v_session.status = 'cancelled' OR v_session.scheduled_on > current_date THEN
            RAISE EXCEPTION 'Assessments cannot be recorded for a cancelled or future session.'
                USING ERRCODE = '23514';
        END IF;
        v_assessed_on := v_session.scheduled_on;
    END IF;

    INSERT INTO lms.project_assessments (
        enrolment_id, rubric_id, session_id, assessed_on, project_title, group_project,
        contribution, overall_feedback, evidence_note, next_step, next_step_status,
        recorded_by_account_id
    ) VALUES (
        p_enrolment_id, p_rubric_id, p_session_id, v_assessed_on, btrim(p_project_title),
        COALESCE(p_group_project, false), NULLIF(btrim(p_contribution), ''),
        NULLIF(btrim(p_overall_feedback), ''), NULLIF(btrim(p_evidence_note), ''), v_next_step,
        CASE WHEN v_next_step IS NULL THEN NULL ELSE 'open'::lms.next_step_status END,
        lms.current_account_id()
    )
    RETURNING id INTO v_id;

    FOR v_item IN SELECT * FROM jsonb_array_elements(p_ratings) LOOP
        IF NOT EXISTS (
            SELECT 1 FROM lms.rubric_criteria rc
            WHERE rc.id = (v_item ->> 'criterion_id')::uuid AND rc.rubric_id = p_rubric_id
        ) THEN
            RAISE EXCEPTION 'A rated criterion is not part of this rubric version.'
                USING ERRCODE = '23514';
        END IF;
        INSERT INTO lms.project_assessment_ratings (assessment_id, criterion_id, level, comment)
        VALUES (
            v_id, (v_item ->> 'criterion_id')::uuid, (v_item ->> 'level')::lms.rubric_level,
            NULLIF(btrim(v_item ->> 'comment'), '')
        );
        v_rated := v_rated + 1;
    END LOOP;

    INSERT INTO lms.assessment_events (assessment_id, rubric_id, event_type, actor_account_id, detail)
    VALUES (v_id, p_rubric_id, 'recorded', lms.current_account_id(),
            jsonb_build_object('rated', v_rated, 'session_id', p_session_id));
    RETURN v_id;
END;
$$;

CREATE OR REPLACE FUNCTION lms.close_assessment_next_step(
    p_assessment_id uuid,
    p_status lms.next_step_status,
    p_note text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_row lms.project_assessments%ROWTYPE;
BEGIN
    SELECT * INTO v_row FROM lms.project_assessments pa WHERE pa.id = p_assessment_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Unauthorized: only an administrator or this class''s lead teacher can do this.'
            USING ERRCODE = '42501';
    END IF;
    PERFORM lms.assert_can_teach_enrolment(v_row.enrolment_id);
    IF p_status NOT IN ('done', 'dropped') THEN
        RAISE EXCEPTION 'A next step can only be closed as done or dropped.' USING ERRCODE = '23514';
    END IF;
    IF v_row.next_step IS NULL THEN
        RAISE EXCEPTION 'This assessment has no next step.' USING ERRCODE = '23514';
    END IF;
    IF v_row.next_step_status = p_status THEN
        RETURN v_row.enrolment_id;
    END IF;
    IF v_row.next_step_status <> 'open' THEN
        RAISE EXCEPTION 'Next step conflict: it was already closed as %.', v_row.next_step_status
            USING ERRCODE = 'P0001';
    END IF;
    UPDATE lms.project_assessments pa
    SET next_step_status = p_status,
        follow_up_note = NULLIF(btrim(p_note), ''),
        followed_up_at = now(),
        followed_up_by_account_id = lms.current_account_id()
    WHERE pa.id = p_assessment_id;
    INSERT INTO lms.assessment_events (assessment_id, event_type, actor_account_id, detail)
    VALUES (p_assessment_id, 'next_step_closed', lms.current_account_id(),
            jsonb_build_object('status', p_status, 'note', NULLIF(btrim(p_note), '')));
    RETURN v_row.enrolment_id;
END;
$$;

-- ─── teacher reads ──────────────────────────────────────────────────────────

-- Full assessments (with the rubric version's criteria and the ratings) for one enrolment.
CREATE OR REPLACE FUNCTION lms.teacher_learner_assessments(p_enrolment_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    PERFORM lms.assert_can_teach_enrolment(p_enrolment_id);
    RETURN COALESCE((
        SELECT jsonb_agg(lms.project_assessment_document(pa.id)
                         ORDER BY pa.assessed_on DESC, pa.recorded_at DESC)
        FROM lms.project_assessments pa
        WHERE pa.enrolment_id = p_enrolment_id
    ), '[]'::jsonb);
END;
$$;

CREATE OR REPLACE FUNCTION lms.project_assessment_document(p_assessment_id uuid)
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT jsonb_build_object(
        'id', pa.id,
        'enrolment_id', pa.enrolment_id,
        'learner_name', lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name),
        'class_id', e.class_id,
        'class_name', pc.name,
        'session_id', pa.session_id,
        'assessed_on', pa.assessed_on,
        'project_title', pa.project_title,
        'group_project', pa.group_project,
        'contribution', pa.contribution,
        'overall_feedback', pa.overall_feedback,
        'evidence_note', pa.evidence_note,
        'next_step', pa.next_step,
        'next_step_status', pa.next_step_status,
        'follow_up_note', pa.follow_up_note,
        'followed_up_at', pa.followed_up_at,
        'recorded_at', pa.recorded_at,
        'recorded_by', COALESCE(acc.display_name, acc.email),
        'rubric', jsonb_build_object('id', r.id, 'family_id', r.family_id, 'version', r.version,
                                     'title', r.title),
        'criteria', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                       'criterion_id', rc.id, 'position', rc.position, 'label', rc.label,
                       'look_for', rc.look_for, 'level', par.level, 'comment', par.comment)
                     ORDER BY rc.position)
            FROM lms.rubric_criteria rc
            LEFT JOIN lms.project_assessment_ratings par
              ON par.criterion_id = rc.id AND par.assessment_id = pa.id
            WHERE rc.rubric_id = r.id
        ), '[]'::jsonb)
    )
    FROM lms.project_assessments pa
    JOIN lms.enrolments e ON e.id = pa.enrolment_id
    JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
    JOIN lms.program_classes pc ON pc.id = e.class_id
    JOIN lms.rubrics r ON r.id = pa.rubric_id
    LEFT JOIN lms.accounts acc ON acc.id = pa.recorded_by_account_id
    WHERE pa.id = p_assessment_id;
$$;

-- One assessment, for administrators or the lead teacher of the learner's class.
CREATE OR REPLACE FUNCTION lms.teacher_project_assessment(p_assessment_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_enrolment uuid;
BEGIN
    SELECT pa.enrolment_id INTO v_enrolment FROM lms.project_assessments pa WHERE pa.id = p_assessment_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Unauthorized: only an administrator or this class''s lead teacher can do this.'
            USING ERRCODE = '42501';
    END IF;
    PERFORM lms.assert_can_teach_enrolment(v_enrolment);
    RETURN lms.project_assessment_document(p_assessment_id);
END;
$$;

-- Recent assessments across the classes the caller leads (newest first, at most 100).
CREATE OR REPLACE FUNCTION lms.teacher_recent_assessments()
RETURNS TABLE (
    assessment_id uuid,
    enrolment_id uuid,
    learner_name text,
    class_id uuid,
    class_name text,
    project_title text,
    assessed_on date,
    rubric_title text,
    rubric_version integer,
    rated integer,
    criteria integer,
    next_step_status lms.next_step_status
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT pa.id, e.id,
           lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name),
           pc.id, pc.name, pa.project_title, pa.assessed_on, r.title, r.version,
           (SELECT count(*)::int FROM lms.project_assessment_ratings par WHERE par.assessment_id = pa.id),
           (SELECT count(*)::int FROM lms.rubric_criteria rc WHERE rc.rubric_id = r.id),
           pa.next_step_status
    FROM lms.project_assessments pa
    JOIN lms.enrolments e ON e.id = pa.enrolment_id
    JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
    JOIN lms.program_classes pc ON pc.id = e.class_id
    JOIN lms.rubrics r ON r.id = pa.rubric_id
    WHERE lms.is_class_lead_teacher(pc.id)
    ORDER BY pa.assessed_on DESC, pa.recorded_at DESC
    LIMIT 100;
$$;

-- Open assessment next steps for the caller's classes (merged with observation next steps).
CREATE OR REPLACE FUNCTION lms.teacher_open_assessment_next_steps(p_class_id uuid)
RETURNS TABLE (
    assessment_id uuid,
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
    SELECT pa.id, e.id,
           lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name),
           pc.id, pc.name, pa.next_step, pa.assessed_on
    FROM lms.project_assessments pa
    JOIN lms.enrolments e ON e.id = pa.enrolment_id AND e.status = 'active'
    JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
    JOIN lms.program_classes pc ON pc.id = e.class_id
    WHERE pa.next_step_status = 'open'
      AND (p_class_id IS NULL OR pc.id = p_class_id)
      AND lms.can_record_class_attendance(pc.id)
    ORDER BY pa.assessed_on, pa.recorded_at, pa.id;
$$;

-- ─── grants and row level security ──────────────────────────────────────────

REVOKE ALL ON lms.rubrics, lms.rubric_criteria, lms.project_assessments,
    lms.project_assessment_ratings, lms.assessment_events FROM PUBLIC;
GRANT SELECT ON lms.rubrics, lms.rubric_criteria, lms.project_assessments,
    lms.project_assessment_ratings TO lms_portal;

ALTER TABLE lms.rubrics ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.rubric_criteria ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.project_assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.project_assessment_ratings ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.assessment_events ENABLE ROW LEVEL SECURITY;

CREATE POLICY rubrics_portal_select ON lms.rubrics
    FOR SELECT TO lms_portal USING (lms.can_use_rubrics());
CREATE POLICY rubric_criteria_portal_select ON lms.rubric_criteria
    FOR SELECT TO lms_portal USING (lms.can_use_rubrics());
CREATE POLICY project_assessments_portal_select ON lms.project_assessments
    FOR SELECT TO lms_portal
    USING (lms.can_record_class_attendance(lms.enrolment_class_id(enrolment_id)));
CREATE POLICY project_assessment_ratings_portal_select ON lms.project_assessment_ratings
    FOR SELECT TO lms_portal
    USING (EXISTS (
        SELECT 1 FROM lms.project_assessments pa
        WHERE pa.id = assessment_id
          AND lms.can_record_class_attendance(lms.enrolment_class_id(pa.enrolment_id))
    ));

REVOKE ALL ON FUNCTION lms.is_active_teacher() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.can_use_rubrics() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.publish_rubric(text, text, jsonb, uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.record_project_assessment(uuid, uuid, uuid, text, boolean, text, jsonb, text, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.close_assessment_next_step(uuid, lms.next_step_status, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.project_assessment_document(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.teacher_learner_assessments(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.teacher_project_assessment(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.teacher_recent_assessments() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.teacher_open_assessment_next_steps(uuid) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.is_active_teacher() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.can_use_rubrics() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.publish_rubric(text, text, jsonb, uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.record_project_assessment(uuid, uuid, uuid, text, boolean, text, jsonb, text, text, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.close_assessment_next_step(uuid, lms.next_step_status, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.teacher_learner_assessments(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.teacher_project_assessment(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.teacher_recent_assessments() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.teacher_open_assessment_next_steps(uuid) TO lms_portal;

COMMIT;
