-- Migration: learner portal core — assignments, drafts, own submissions, goals, portfolio,
--            and the learning event log
-- Created:  2026-12-27
--
-- LOCAL ONLY / PENDING. Depends on 20261226000001_learner_sign_in.sql. Apply only with the pending
-- migrations before it, in order, after an explicit hosted-apply decision.
--
-- Decisions (student portal spec, phase 2):
--   * A signed-in learner sees the assignments of their active classes, works on them in the
--     activity player (drafts autosave), and hands work in themselves. Resubmitting is allowed
--     only after the teacher asks for a revision — the same rule as teacher-recorded work.
--   * Answer keys never leave the server for learners; "check my answers" is answered by the
--     backend and logged as a learning event, never stored as a score.
--   * Learners keep their own goals (beside the teacher's next steps) and tell the story of
--     their finished work in a portfolio (problem → for whom → what I built → what I changed).
--   * learning_events records attempts, timings, hints and revisions for the learning engine
--     (phase 4). No keystrokes, location or contacts. Events older than 12 months are deleted by
--     lms.purge_learning_events(), run daily by the backend.

BEGIN;

CREATE OR REPLACE FUNCTION lms.current_learner_profile_id()
RETURNS uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT lp.id FROM lms.learner_profiles lp
    WHERE lp.account_id IS NOT NULL AND lp.account_id = lms.current_active_account_id();
$$;

-- The learner's active enrolment in the assignment's class, or an error.
CREATE OR REPLACE FUNCTION lms.assert_learner_assignment(p_assignment_id uuid)
RETURNS uuid
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_learner uuid := lms.current_learner_profile_id();
    v_enrolment uuid;
BEGIN
    IF v_learner IS NULL THEN
        RAISE EXCEPTION 'Unauthorized: learner account required.' USING ERRCODE = '42501';
    END IF;
    SELECT e.id INTO v_enrolment
    FROM lms.assignments a
    JOIN lms.enrolments e ON e.class_id = a.class_id AND e.status = 'active'
    WHERE a.id = p_assignment_id AND e.learner_profile_id = v_learner;
    IF v_enrolment IS NULL THEN
        RAISE EXCEPTION 'Assignment not found.' USING ERRCODE = 'P0002';
    END IF;
    RETURN v_enrolment;
END;
$$;

-- ─── tables ─────────────────────────────────────────────────────────────────

CREATE TABLE lms.learner_drafts (
    assignment_id   UUID NOT NULL REFERENCES lms.assignments (id),
    enrolment_id    UUID NOT NULL REFERENCES lms.enrolments (id),
    answers         JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(answers) = 'object'),
    evidence_note   TEXT CHECK (evidence_note IS NULL OR char_length(evidence_note) <= 2000),
    evidence_url    TEXT CHECK (evidence_url IS NULL OR (char_length(evidence_url) <= 500
                                AND evidence_url ~* '^https?://')),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (assignment_id, enrolment_id)
);

CREATE TABLE lms.learning_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_profile_id  UUID NOT NULL REFERENCES lms.learner_profiles (id) ON DELETE CASCADE,
    enrolment_id        UUID REFERENCES lms.enrolments (id),
    assignment_id       UUID REFERENCES lms.assignments (id),
    submission_id       UUID REFERENCES lms.submissions (id),
    event_type          TEXT NOT NULL CHECK (event_type IN (
                            'activity_opened', 'answer_changed', 'answer_checked', 'hint_opened',
                            'draft_saved', 'submitted', 'resubmitted', 'feedback_viewed')),
    block_id            TEXT CHECK (block_id IS NULL OR block_id ~ '^[a-z0-9][a-z0-9_-]{0,39}$'),
    correct             BOOLEAN,
    elapsed_ms          INTEGER CHECK (elapsed_ms IS NULL OR elapsed_ms BETWEEN 0 AND 86400000),
    shared_device       BOOLEAN NOT NULL DEFAULT false,
    occurred_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX learning_events_learner_idx ON lms.learning_events (learner_profile_id, occurred_at DESC);
CREATE INDEX learning_events_assignment_idx ON lms.learning_events (assignment_id, learner_profile_id);

CREATE TABLE lms.learner_goals (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_profile_id  UUID NOT NULL REFERENCES lms.learner_profiles (id) ON DELETE CASCADE,
    text                TEXT NOT NULL CHECK (char_length(btrim(text)) BETWEEN 3 AND 200),
    status              TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done', 'dropped')),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    done_at             TIMESTAMPTZ,
    CONSTRAINT learner_goals_done CHECK ((status = 'done') = (done_at IS NOT NULL))
);

CREATE TABLE lms.portfolio_items (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_profile_id  UUID NOT NULL REFERENCES lms.learner_profiles (id) ON DELETE CASCADE,
    submission_id       UUID NOT NULL UNIQUE REFERENCES lms.submissions (id),
    problem             TEXT CHECK (problem IS NULL OR char_length(problem) <= 500),
    for_whom            TEXT CHECK (for_whom IS NULL OR char_length(for_whom) <= 300),
    what_i_built        TEXT CHECK (what_i_built IS NULL OR char_length(what_i_built) <= 1000),
    what_i_changed      TEXT CHECK (what_i_changed IS NULL OR char_length(what_i_changed) <= 1000),
    featured            BOOLEAN NOT NULL DEFAULT true,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

REVOKE ALL ON lms.learner_drafts, lms.learning_events, lms.learner_goals, lms.portfolio_items FROM PUBLIC;
ALTER TABLE lms.learner_drafts ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.learning_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.learner_goals ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.portfolio_items ENABLE ROW LEVEL SECURITY;

ALTER TABLE lms.activity_events DROP CONSTRAINT IF EXISTS activity_events_event_type_check;
ALTER TABLE lms.activity_events ADD CONSTRAINT activity_events_event_type_check CHECK (event_type IN (
    'activity_created', 'activity_published', 'activity_archived',
    'assignment_created', 'assignment_closed',
    'submission_recorded', 'submission_reviewed', 'submission_by_learner'));

-- ─── assignments ────────────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.learner_assignments()
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_learner uuid := lms.current_learner_profile_id();
BEGIN
    IF v_learner IS NULL THEN
        RAISE EXCEPTION 'Unauthorized: learner account required.' USING ERRCODE = '42501';
    END IF;
    RETURN COALESCE((
        SELECT jsonb_agg(jsonb_build_object(
            'assignment_id', a.id, 'title', a.title, 'class_name', pc.name,
            'category', v.category, 'due_on', a.due_on, 'status', a.status,
            'created_at', a.created_at,
            'latest_attempt', s.attempt, 'latest_status', s.status,
            'has_draft', d.assignment_id IS NOT NULL)
            ORDER BY (a.status = 'closed'), a.due_on NULLS LAST, a.created_at DESC)
        FROM lms.enrolments e
        JOIN lms.program_classes pc ON pc.id = e.class_id
        JOIN lms.assignments a ON a.class_id = e.class_id
        JOIN lms.activity_versions v ON v.id = a.activity_version_id
        LEFT JOIN LATERAL (
            SELECT * FROM lms.submissions x
            WHERE x.assignment_id = a.id AND x.enrolment_id = e.id
            ORDER BY x.attempt DESC LIMIT 1) s ON true
        LEFT JOIN lms.learner_drafts d ON d.assignment_id = a.id AND d.enrolment_id = e.id
        WHERE e.learner_profile_id = v_learner AND e.status = 'active'
    ), '[]'::jsonb);
END;
$$;

-- One assignment with its activity content. The backend strips answer keys before the learner
-- sees the blocks.
CREATE OR REPLACE FUNCTION lms.learner_assignment(p_assignment_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_enrolment uuid := lms.assert_learner_assignment(p_assignment_id);
BEGIN
    RETURN (
        SELECT jsonb_build_object(
            'assignment_id', a.id, 'title', a.title, 'instructions', a.instructions,
            'class_name', pc.name, 'due_on', a.due_on, 'status', a.status,
            'category', v.category, 'activity_title', v.title, 'blocks', v.blocks,
            'draft', (SELECT jsonb_build_object('answers', d.answers, 'evidence_note', d.evidence_note,
                                                'evidence_url', d.evidence_url, 'updated_at', d.updated_at)
                      FROM lms.learner_drafts d
                      WHERE d.assignment_id = a.id AND d.enrolment_id = v_enrolment),
            'attempts', COALESCE((
                SELECT jsonb_agg(jsonb_build_object(
                    'submission_id', s.id, 'attempt', s.attempt, 'status', s.status,
                    'answers', s.answers, 'evidence_note', s.evidence_note,
                    'evidence_url', s.evidence_url, 'submitted_at', s.submitted_at,
                    'feedback', s.feedback, 'next_step', s.next_step, 'reviewed_at', s.reviewed_at)
                    ORDER BY s.attempt DESC)
                FROM lms.submissions s
                WHERE s.assignment_id = a.id AND s.enrolment_id = v_enrolment), '[]'::jsonb))
        FROM lms.assignments a
        JOIN lms.program_classes pc ON pc.id = a.class_id
        JOIN lms.activity_versions v ON v.id = a.activity_version_id
        WHERE a.id = p_assignment_id
    );
END;
$$;

CREATE OR REPLACE FUNCTION lms.save_learner_draft(
    p_assignment_id uuid,
    p_answers jsonb,
    p_evidence_note text,
    p_evidence_url text
)
RETURNS timestamptz
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_enrolment uuid := lms.assert_learner_assignment(p_assignment_id);
    v_at timestamptz;
BEGIN
    INSERT INTO lms.learner_drafts AS d (assignment_id, enrolment_id, answers, evidence_note, evidence_url)
    VALUES (p_assignment_id, v_enrolment, COALESCE(p_answers, '{}'::jsonb),
            NULLIF(btrim(p_evidence_note), ''), NULLIF(btrim(p_evidence_url), ''))
    ON CONFLICT (assignment_id, enrolment_id) DO UPDATE
    SET answers = EXCLUDED.answers, evidence_note = EXCLUDED.evidence_note,
        evidence_url = EXCLUDED.evidence_url, updated_at = now()
    RETURNING d.updated_at INTO v_at;
    RETURN v_at;
END;
$$;

-- The learner hands work in. Same attempt rules as teacher-recorded work.
CREATE OR REPLACE FUNCTION lms.learner_submit(
    p_assignment_id uuid,
    p_answers jsonb,
    p_evidence_note text,
    p_evidence_url text,
    p_shared_device boolean
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_enrolment uuid := lms.assert_learner_assignment(p_assignment_id);
    v_latest lms.submissions%ROWTYPE;
    v_attempt integer := 1;
    v_id uuid;
BEGIN
    IF EXISTS (SELECT 1 FROM lms.assignments a WHERE a.id = p_assignment_id AND a.status = 'closed') THEN
        RAISE EXCEPTION 'This assignment is closed.' USING ERRCODE = '23514';
    END IF;
    PERFORM 1 FROM lms.enrolments e WHERE e.id = v_enrolment FOR UPDATE;
    SELECT * INTO v_latest FROM lms.submissions s
    WHERE s.assignment_id = p_assignment_id AND s.enrolment_id = v_enrolment
    ORDER BY s.attempt DESC LIMIT 1;
    IF FOUND THEN
        IF v_latest.status <> 'revision_requested' THEN
            RAISE EXCEPTION 'Submission conflict: you already handed this in. Your teacher will review it.'
                USING ERRCODE = 'P0001';
        END IF;
        v_attempt := v_latest.attempt + 1;
    END IF;
    IF NULLIF(btrim(p_evidence_note), '') IS NULL AND NULLIF(btrim(p_evidence_url), '') IS NULL
       AND COALESCE(p_answers, '{}'::jsonb) = '{}'::jsonb THEN
        RAISE EXCEPTION 'Add your answers, a note or a link before handing in.' USING ERRCODE = '23514';
    END IF;
    INSERT INTO lms.submissions (assignment_id, enrolment_id, attempt, evidence_note, evidence_url, answers,
                                 recorded_by_account_id)
    VALUES (p_assignment_id, v_enrolment, v_attempt, NULLIF(btrim(p_evidence_note), ''),
            NULLIF(btrim(p_evidence_url), ''), COALESCE(p_answers, '{}'::jsonb), lms.current_account_id())
    RETURNING id INTO v_id;
    DELETE FROM lms.learner_drafts WHERE assignment_id = p_assignment_id AND enrolment_id = v_enrolment;
    INSERT INTO lms.activity_events (assignment_id, submission_id, event_type, actor_account_id, detail)
    VALUES (p_assignment_id, v_id, 'submission_by_learner', lms.current_account_id(),
            jsonb_build_object('attempt', v_attempt));
    INSERT INTO lms.learning_events (learner_profile_id, enrolment_id, assignment_id, submission_id,
                                     event_type, shared_device)
    VALUES (lms.current_learner_profile_id(), v_enrolment, p_assignment_id, v_id,
            CASE WHEN v_attempt > 1 THEN 'resubmitted' ELSE 'submitted' END, COALESCE(p_shared_device, false));
    RETURN v_id;
END;
$$;

-- ─── learning events ────────────────────────────────────────────────────────

-- Record up to 50 events from the learner's own session. Unknown assignments are refused.
CREATE OR REPLACE FUNCTION lms.log_learning_events(p_events jsonb, p_shared_device boolean)
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_learner uuid := lms.current_learner_profile_id();
    v_count integer := 0;
    e jsonb;
    v_assignment uuid;
    v_enrolment uuid;
BEGIN
    IF v_learner IS NULL THEN
        RAISE EXCEPTION 'Unauthorized: learner account required.' USING ERRCODE = '42501';
    END IF;
    IF jsonb_typeof(p_events) <> 'array' OR jsonb_array_length(p_events) > 50 THEN
        RAISE EXCEPTION 'Send up to 50 events at a time.' USING ERRCODE = '23514';
    END IF;
    FOR e IN SELECT * FROM jsonb_array_elements(p_events) LOOP
        v_assignment := NULLIF(e->>'assignment_id', '')::uuid;
        v_enrolment := NULL;
        IF v_assignment IS NOT NULL THEN
            v_enrolment := lms.assert_learner_assignment(v_assignment);
        END IF;
        INSERT INTO lms.learning_events (learner_profile_id, enrolment_id, assignment_id, event_type,
                                         block_id, correct, elapsed_ms, shared_device)
        VALUES (v_learner, v_enrolment, v_assignment, e->>'event_type', NULLIF(e->>'block_id', ''),
                (e->>'correct')::boolean, (e->>'elapsed_ms')::integer, COALESCE(p_shared_device, false));
        v_count := v_count + 1;
    END LOOP;
    RETURN v_count;
END;
$$;

CREATE OR REPLACE FUNCTION lms.purge_learning_events()
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_count integer;
BEGIN
    DELETE FROM lms.learning_events WHERE occurred_at < now() - interval '12 months';
    GET DIAGNOSTICS v_count = ROW_COUNT;
    RETURN v_count;
END;
$$;

-- ─── goals ──────────────────────────────────────────────────────────────────

-- The learner's own goals and the teacher's next steps (latest review of each assignment).
CREATE OR REPLACE FUNCTION lms.learner_goals_view()
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_learner uuid := lms.current_learner_profile_id();
BEGIN
    IF v_learner IS NULL THEN
        RAISE EXCEPTION 'Unauthorized: learner account required.' USING ERRCODE = '42501';
    END IF;
    RETURN jsonb_build_object(
        'mine', COALESCE((
            SELECT jsonb_agg(jsonb_build_object('goal_id', g.id, 'text', g.text, 'status', g.status,
                                                'created_at', g.created_at, 'done_at', g.done_at)
                             ORDER BY (g.status <> 'open'), g.created_at DESC)
            FROM lms.learner_goals g
            WHERE g.learner_profile_id = v_learner AND g.status <> 'dropped'), '[]'::jsonb),
        'from_teacher', COALESCE((
            SELECT jsonb_agg(jsonb_build_object('assignment_title', x.title, 'next_step', x.next_step,
                                                'reviewed_at', x.reviewed_at) ORDER BY x.reviewed_at DESC)
            FROM (
                SELECT DISTINCT ON (s.assignment_id) a.title, s.next_step, s.reviewed_at
                FROM lms.submissions s
                JOIN lms.enrolments e ON e.id = s.enrolment_id
                JOIN lms.assignments a ON a.id = s.assignment_id
                WHERE e.learner_profile_id = v_learner AND s.reviewed_at IS NOT NULL
                ORDER BY s.assignment_id, s.attempt DESC
            ) x
            WHERE x.next_step IS NOT NULL), '[]'::jsonb));
END;
$$;

CREATE OR REPLACE FUNCTION lms.add_learner_goal(p_text text)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_learner uuid := lms.current_learner_profile_id();
    v_id uuid;
BEGIN
    IF v_learner IS NULL THEN
        RAISE EXCEPTION 'Unauthorized: learner account required.' USING ERRCODE = '42501';
    END IF;
    IF (SELECT count(*) FROM lms.learner_goals WHERE learner_profile_id = v_learner AND status = 'open') >= 10 THEN
        RAISE EXCEPTION 'You have 10 open goals. Finish or remove one first.' USING ERRCODE = '23514';
    END IF;
    INSERT INTO lms.learner_goals (learner_profile_id, text) VALUES (v_learner, btrim(p_text))
    RETURNING id INTO v_id;
    RETURN v_id;
END;
$$;

CREATE OR REPLACE FUNCTION lms.set_learner_goal_status(p_goal_id uuid, p_status text)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF p_status NOT IN ('open', 'done', 'dropped') THEN
        RAISE EXCEPTION 'Unknown goal status.' USING ERRCODE = '23514';
    END IF;
    UPDATE lms.learner_goals
    SET status = p_status, done_at = CASE WHEN p_status = 'done' THEN now() END
    WHERE id = p_goal_id AND learner_profile_id = lms.current_learner_profile_id();
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Goal not found.' USING ERRCODE = 'P0002';
    END IF;
END;
$$;

-- ─── feedback and portfolio ─────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.learner_feedback()
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_learner uuid := lms.current_learner_profile_id();
BEGIN
    IF v_learner IS NULL THEN
        RAISE EXCEPTION 'Unauthorized: learner account required.' USING ERRCODE = '42501';
    END IF;
    RETURN COALESCE((
        SELECT jsonb_agg(jsonb_build_object(
            'submission_id', s.id, 'assignment_id', a.id, 'assignment_title', a.title,
            'class_name', pc.name, 'attempt', s.attempt, 'status', s.status,
            'feedback', s.feedback, 'next_step', s.next_step, 'reviewed_at', s.reviewed_at)
            ORDER BY s.reviewed_at DESC)
        FROM lms.submissions s
        JOIN lms.enrolments e ON e.id = s.enrolment_id
        JOIN lms.assignments a ON a.id = s.assignment_id
        JOIN lms.program_classes pc ON pc.id = a.class_id
        WHERE e.learner_profile_id = v_learner AND s.reviewed_at IS NOT NULL), '[]'::jsonb);
END;
$$;

-- Finished work (latest reviewed attempt of each assignment) with the learner's story of it.
CREATE OR REPLACE FUNCTION lms.learner_portfolio()
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_learner uuid := lms.current_learner_profile_id();
BEGIN
    IF v_learner IS NULL THEN
        RAISE EXCEPTION 'Unauthorized: learner account required.' USING ERRCODE = '42501';
    END IF;
    RETURN COALESCE((
        SELECT jsonb_agg(jsonb_build_object(
            'submission_id', x.id, 'assignment_title', x.title, 'category', x.category,
            'class_name', x.class_name, 'evidence_note', x.evidence_note, 'evidence_url', x.evidence_url,
            'feedback', x.feedback, 'reviewed_at', x.reviewed_at,
            'problem', p.problem, 'for_whom', p.for_whom, 'what_i_built', p.what_i_built,
            'what_i_changed', p.what_i_changed, 'featured', COALESCE(p.featured, false),
            'story_updated_at', p.updated_at)
            ORDER BY COALESCE(p.featured, false) DESC, x.reviewed_at DESC)
        FROM (
            SELECT DISTINCT ON (s.assignment_id)
                   s.id, a.title, v.category, pc.name AS class_name, s.evidence_note, s.evidence_url,
                   s.feedback, s.reviewed_at, s.status
            FROM lms.submissions s
            JOIN lms.enrolments e ON e.id = s.enrolment_id
            JOIN lms.assignments a ON a.id = s.assignment_id
            JOIN lms.activity_versions v ON v.id = a.activity_version_id
            JOIN lms.program_classes pc ON pc.id = a.class_id
            WHERE e.learner_profile_id = v_learner
            ORDER BY s.assignment_id, s.attempt DESC
        ) x
        LEFT JOIN lms.portfolio_items p ON p.submission_id = x.id
        WHERE x.status = 'reviewed'), '[]'::jsonb);
END;
$$;

CREATE OR REPLACE FUNCTION lms.save_portfolio_story(
    p_submission_id uuid,
    p_problem text,
    p_for_whom text,
    p_what_i_built text,
    p_what_i_changed text,
    p_featured boolean
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_learner uuid := lms.current_learner_profile_id();
BEGIN
    IF v_learner IS NULL THEN
        RAISE EXCEPTION 'Unauthorized: learner account required.' USING ERRCODE = '42501';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM lms.submissions s JOIN lms.enrolments e ON e.id = s.enrolment_id
        WHERE s.id = p_submission_id AND e.learner_profile_id = v_learner AND s.status = 'reviewed'
    ) THEN
        RAISE EXCEPTION 'Only your finished (reviewed) work can go in your portfolio.' USING ERRCODE = 'P0002';
    END IF;
    INSERT INTO lms.portfolio_items AS p (learner_profile_id, submission_id, problem, for_whom,
                                          what_i_built, what_i_changed, featured)
    VALUES (v_learner, p_submission_id, NULLIF(btrim(p_problem), ''), NULLIF(btrim(p_for_whom), ''),
            NULLIF(btrim(p_what_i_built), ''), NULLIF(btrim(p_what_i_changed), ''), COALESCE(p_featured, true))
    ON CONFLICT (submission_id) DO UPDATE
    SET problem = EXCLUDED.problem, for_whom = EXCLUDED.for_whom, what_i_built = EXCLUDED.what_i_built,
        what_i_changed = EXCLUDED.what_i_changed, featured = EXCLUDED.featured, updated_at = now();
END;
$$;

-- ─── grants ─────────────────────────────────────────────────────────────────

REVOKE ALL ON FUNCTION lms.current_learner_profile_id() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.assert_learner_assignment(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.learner_assignments() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.learner_assignment(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.save_learner_draft(uuid, jsonb, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.learner_submit(uuid, jsonb, text, text, boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.log_learning_events(jsonb, boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.purge_learning_events() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.learner_goals_view() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.add_learner_goal(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.set_learner_goal_status(uuid, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.learner_feedback() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.learner_portfolio() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.save_portfolio_story(uuid, text, text, text, text, boolean) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.learner_assignments() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.learner_assignment(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.save_learner_draft(uuid, jsonb, text, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.learner_submit(uuid, jsonb, text, text, boolean) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.log_learning_events(jsonb, boolean) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.purge_learning_events() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.learner_goals_view() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.add_learner_goal(text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.set_learner_goal_status(uuid, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.learner_feedback() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.learner_portfolio() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.save_portfolio_story(uuid, text, text, text, text, boolean) TO lms_portal;

COMMIT;
