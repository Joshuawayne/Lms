-- Migration: activity library (versioned blocks), class assignments and submissions
-- Created:  2026-12-22
--
-- LOCAL ONLY / PENDING. Depends on 20261221000001_learner_reports.sql. Apply only with the
-- pending migrations before it, in order, after an explicit hosted-apply decision.
--
-- plan.md "Dynamic activities and integrations" and "Teacher and learner workflow":
--   * An activity is a sequence of blocks from the reserved families (instruction, resource,
--     question, video, decision, code, project, reflection). The block contract is validated by
--     the backend (app/modules/activities/domain/blocks.py); the database stores the JSON.
--   * Activity definitions, published versions, assignments and attempts are distinct. A teacher
--     edits a private draft (autosaved); publishing creates an immutable version N. Assignments
--     point at an exact version, so editing never changes the meaning of earlier work.
--   * The library is shared: every active teacher can use published activities and templates
--     and duplicate them into their own draft. Drafts are visible only to their owner.
--   * An assignment publishes an activity version to a class the teacher leads.
--   * Submissions are attempts by one learner for one assignment. Until the learner portal
--     exists, the teacher records a submission on the learner's behalf (in-person work, a file
--     or link as evidence). Review gives specific feedback and a next step, or requests a
--     revision; earlier attempts are kept.
--   * No learner code is executed anywhere in this migration.
--
-- Security: lms_api has no access. Everything goes through SECURITY DEFINER functions.

BEGIN;

CREATE TYPE lms.activity_category AS ENUM (
    'lesson', 'worksheet', 'quiz', 'interactive_video', 'branching', 'coding', 'project', 'reflection'
);
CREATE TYPE lms.assignment_status AS ENUM ('open', 'closed');
CREATE TYPE lms.submission_status AS ENUM ('submitted', 'reviewed', 'revision_requested');

CREATE TABLE lms.activities (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_account_id    UUID REFERENCES lms.accounts (id),
    is_template         BOOLEAN NOT NULL DEFAULT false,
    based_on_version_id UUID,
    title               TEXT NOT NULL CHECK (char_length(btrim(title)) BETWEEN 3 AND 120),
    summary             TEXT CHECK (summary IS NULL OR char_length(summary) <= 500),
    category            lms.activity_category NOT NULL,
    draft_blocks        JSONB NOT NULL DEFAULT '[]'::jsonb
                            CHECK (jsonb_typeof(draft_blocks) = 'array'
                                   AND jsonb_array_length(draft_blocks) <= 60),
    draft_updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    archived_at         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT activities_owner_or_template CHECK (owner_account_id IS NOT NULL OR is_template)
);

CREATE TABLE lms.activity_versions (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    activity_id             UUID NOT NULL REFERENCES lms.activities (id),
    version                 INTEGER NOT NULL CHECK (version >= 1),
    title                   TEXT NOT NULL,
    summary                 TEXT,
    category                lms.activity_category NOT NULL,
    blocks                  JSONB NOT NULL CHECK (jsonb_typeof(blocks) = 'array'
                                                  AND jsonb_array_length(blocks) BETWEEN 1 AND 60),
    published_by_account_id UUID REFERENCES lms.accounts (id),
    published_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT activity_versions_unique UNIQUE (activity_id, version)
);

ALTER TABLE lms.activities
    ADD CONSTRAINT activities_based_on_fk
    FOREIGN KEY (based_on_version_id) REFERENCES lms.activity_versions (id);

CREATE TABLE lms.assignments (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    class_id                UUID NOT NULL REFERENCES lms.program_classes (id),
    activity_version_id     UUID NOT NULL REFERENCES lms.activity_versions (id),
    title                   TEXT NOT NULL CHECK (char_length(btrim(title)) BETWEEN 3 AND 120),
    instructions            TEXT CHECK (instructions IS NULL OR char_length(instructions) <= 2000),
    due_on                  DATE,
    status                  lms.assignment_status NOT NULL DEFAULT 'open',
    created_by_account_id   UUID REFERENCES lms.accounts (id),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_at               TIMESTAMPTZ,
    CONSTRAINT assignments_closed_consistency CHECK ((status = 'closed') = (closed_at IS NOT NULL))
);

CREATE INDEX assignments_class_idx ON lms.assignments (class_id, created_at DESC);

CREATE TABLE lms.submissions (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assignment_id           UUID NOT NULL REFERENCES lms.assignments (id),
    enrolment_id            UUID NOT NULL REFERENCES lms.enrolments (id),
    attempt                 INTEGER NOT NULL CHECK (attempt >= 1),
    status                  lms.submission_status NOT NULL DEFAULT 'submitted',
    evidence_note           TEXT CHECK (evidence_note IS NULL OR char_length(evidence_note) <= 2000),
    evidence_url            TEXT CHECK (evidence_url IS NULL OR (char_length(evidence_url) <= 500
                                        AND evidence_url ~* '^https?://')),
    answers                 JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(answers) = 'object'),
    submitted_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    recorded_by_account_id  UUID REFERENCES lms.accounts (id),
    feedback                TEXT CHECK (feedback IS NULL OR char_length(feedback) <= 2000),
    next_step               TEXT CHECK (next_step IS NULL OR char_length(next_step) <= 300),
    reviewed_at             TIMESTAMPTZ,
    reviewed_by_account_id  UUID REFERENCES lms.accounts (id),
    CONSTRAINT submissions_attempt_unique UNIQUE (assignment_id, enrolment_id, attempt),
    CONSTRAINT submissions_review_consistency CHECK (
        (status = 'submitted') = (reviewed_at IS NULL)
    ),
    CONSTRAINT submissions_has_evidence CHECK (
        evidence_note IS NOT NULL OR evidence_url IS NOT NULL OR answers <> '{}'::jsonb
    )
);

CREATE INDEX submissions_assignment_idx ON lms.submissions (assignment_id, enrolment_id, attempt DESC);

CREATE TABLE lms.activity_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    activity_id         UUID REFERENCES lms.activities (id),
    assignment_id       UUID REFERENCES lms.assignments (id),
    submission_id       UUID REFERENCES lms.submissions (id),
    event_type          TEXT NOT NULL CHECK (event_type IN (
                            'activity_created', 'activity_published', 'activity_archived',
                            'assignment_created', 'assignment_closed',
                            'submission_recorded', 'submission_reviewed')),
    actor_account_id    UUID REFERENCES lms.accounts (id),
    detail              JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ─── templates (Jjenga Code examples; teachers duplicate them) ─────────────────

INSERT INTO lms.activities (id, is_template, title, summary, category, draft_blocks)
VALUES
('6a1c0f00-0000-4000-8000-000000000001', true, 'Arduino traffic light',
 'Build a traffic light with three LEDs, then improve it.', 'project',
 '[{"id":"b1","type":"instruction","data":{"text":"Today you will build a traffic light that changes from green to amber to red, like the ones on Kenyan roads."}},
   {"id":"b2","type":"project","data":{"brief":"Wire three LEDs to the Arduino and write code that runs the light sequence with sensible timings.","milestones":["Wire one LED and make it blink","Add amber and red","Get the full sequence and timings right","Add one improvement of your own"],"group_work":true}},
   {"id":"b3","type":"code","data":{"language":"arduino","starter":"void setup() {\n  pinMode(13, OUTPUT);\n}\n\nvoid loop() {\n  digitalWrite(13, HIGH);\n  delay(1000);\n  digitalWrite(13, LOW);\n  delay(1000);\n}","hints":["Each LED needs its own pin and pinMode.","Test one LED at a time before running the whole sequence."]}},
   {"id":"b4","type":"reflection","data":{"prompts":["What problem did you solve, and how did you find it?","What would you add next (a pedestrian button? a buzzer?)"]}}]'::jsonb),
('6a1c0f00-0000-4000-8000-000000000002', true, 'Loops check-in quiz',
 'Three quick questions to check understanding of loops.', 'quiz',
 '[{"id":"q1","type":"question","data":{"prompt":"What does a loop do?","kind":"single_choice","options":[{"id":"a","text":"Repeats instructions"},{"id":"b","text":"Stops the program"},{"id":"c","text":"Deletes a variable"}],"correct_option_id":"a","feedback":"A loop repeats a set of instructions."}},
   {"id":"q2","type":"question","data":{"prompt":"In Scratch, which block repeats forever?","kind":"single_choice","options":[{"id":"a","text":"wait 1 seconds"},{"id":"b","text":"forever"},{"id":"c","text":"say Hello"}],"correct_option_id":"b"}},
   {"id":"q3","type":"question","data":{"prompt":"Describe a loop you have seen in real life.","kind":"short_answer","options":[]}}]'::jsonb),
('6a1c0f00-0000-4000-8000-000000000003', true, 'End-of-project reflection',
 'Plan, review and choose a next step after a project.', 'reflection',
 '[{"id":"r1","type":"reflection","data":{"prompts":["What worked?","What surprised you?","What would you change next time?","What is one thing you want to learn next?"]}}]'::jsonb);

INSERT INTO lms.activity_versions (activity_id, version, title, summary, category, blocks)
SELECT a.id, 1, a.title, a.summary, a.category, a.draft_blocks
FROM lms.activities a WHERE a.is_template;

-- ─── helpers ────────────────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.can_edit_activity(p_activity_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1 FROM lms.activities a
        WHERE a.id = p_activity_id AND a.archived_at IS NULL AND NOT a.is_template
          AND (a.owner_account_id = lms.current_active_account_id() OR lms.is_verified_administrator())
    );
$$;

CREATE OR REPLACE FUNCTION lms.assert_can_use_library()
RETURNS void
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF NOT lms.can_use_rubrics() THEN
        RAISE EXCEPTION 'Unauthorized: teacher or administrator authority is required.'
            USING ERRCODE = '42501';
    END IF;
END;
$$;

-- ─── activity library ───────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.create_activity(
    p_title text,
    p_summary text,
    p_category lms.activity_category,
    p_blocks jsonb,
    p_based_on_version_id uuid
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_id uuid;
BEGIN
    PERFORM lms.assert_can_use_library();
    IF p_based_on_version_id IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM lms.activity_versions v WHERE v.id = p_based_on_version_id) THEN
        RAISE EXCEPTION 'Activity version not found.' USING ERRCODE = 'P0002';
    END IF;
    INSERT INTO lms.activities (owner_account_id, based_on_version_id, title, summary, category, draft_blocks)
    VALUES (lms.current_active_account_id(), p_based_on_version_id, btrim(p_title),
            NULLIF(btrim(p_summary), ''), p_category, COALESCE(p_blocks, '[]'::jsonb))
    RETURNING id INTO v_id;
    INSERT INTO lms.activity_events (activity_id, event_type, actor_account_id, detail)
    VALUES (v_id, 'activity_created', lms.current_account_id(),
            jsonb_build_object('based_on_version_id', p_based_on_version_id));
    RETURN v_id;
END;
$$;

CREATE OR REPLACE FUNCTION lms.save_activity_draft(
    p_activity_id uuid,
    p_expected_draft_updated_at timestamptz,
    p_title text,
    p_summary text,
    p_category lms.activity_category,
    p_blocks jsonb
)
RETURNS timestamptz
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_row lms.activities%ROWTYPE;
    v_now timestamptz := clock_timestamp();
BEGIN
    IF NOT lms.can_edit_activity(p_activity_id) THEN
        RAISE EXCEPTION 'Activity not found.' USING ERRCODE = 'P0002';
    END IF;
    SELECT * INTO v_row FROM lms.activities a WHERE a.id = p_activity_id FOR UPDATE;
    IF p_expected_draft_updated_at IS NULL OR v_row.draft_updated_at <> p_expected_draft_updated_at THEN
        RAISE EXCEPTION 'Draft conflict: it was saved elsewhere since you opened it.'
            USING ERRCODE = 'P0001';
    END IF;
    UPDATE lms.activities a
    SET title = btrim(p_title), summary = NULLIF(btrim(p_summary), ''), category = p_category,
        draft_blocks = p_blocks, draft_updated_at = v_now
    WHERE a.id = p_activity_id;
    RETURN v_now;
END;
$$;

CREATE OR REPLACE FUNCTION lms.publish_activity(p_activity_id uuid, p_expected_draft_updated_at timestamptz)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_row lms.activities%ROWTYPE;
    v_version integer;
    v_id uuid;
BEGIN
    IF NOT lms.can_edit_activity(p_activity_id) THEN
        RAISE EXCEPTION 'Activity not found.' USING ERRCODE = 'P0002';
    END IF;
    SELECT * INTO v_row FROM lms.activities a WHERE a.id = p_activity_id FOR UPDATE;
    IF p_expected_draft_updated_at IS NULL OR v_row.draft_updated_at <> p_expected_draft_updated_at THEN
        RAISE EXCEPTION 'Draft conflict: it was saved elsewhere since you opened it.'
            USING ERRCODE = 'P0001';
    END IF;
    IF jsonb_array_length(v_row.draft_blocks) = 0 THEN
        RAISE EXCEPTION 'Add at least one block before publishing.' USING ERRCODE = '23514';
    END IF;
    SELECT COALESCE(max(v.version), 0) + 1 INTO v_version
    FROM lms.activity_versions v WHERE v.activity_id = p_activity_id;
    INSERT INTO lms.activity_versions (activity_id, version, title, summary, category, blocks,
                                       published_by_account_id)
    VALUES (p_activity_id, v_version, v_row.title, v_row.summary, v_row.category, v_row.draft_blocks,
            lms.current_account_id())
    RETURNING id INTO v_id;
    INSERT INTO lms.activity_events (activity_id, event_type, actor_account_id, detail)
    VALUES (p_activity_id, 'activity_published', lms.current_account_id(),
            jsonb_build_object('version', v_version, 'version_id', v_id));
    RETURN v_id;
END;
$$;

CREATE OR REPLACE FUNCTION lms.archive_activity(p_activity_id uuid)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF NOT lms.can_edit_activity(p_activity_id) THEN
        RAISE EXCEPTION 'Activity not found.' USING ERRCODE = 'P0002';
    END IF;
    UPDATE lms.activities a SET archived_at = now() WHERE a.id = p_activity_id;
    INSERT INTO lms.activity_events (activity_id, event_type, actor_account_id)
    VALUES (p_activity_id, 'activity_archived', lms.current_account_id());
END;
$$;

-- Library: templates, every published activity, and the caller's own drafts.
CREATE OR REPLACE FUNCTION lms.activity_library()
RETURNS TABLE (
    activity_id uuid,
    title text,
    summary text,
    category lms.activity_category,
    is_template boolean,
    is_mine boolean,
    owner_name text,
    latest_version_id uuid,
    latest_version integer,
    published_at timestamptz,
    has_unpublished_changes boolean,
    block_count integer,
    draft_updated_at timestamptz
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    PERFORM lms.assert_can_use_library();
    RETURN QUERY
    SELECT a.id,
           COALESCE(CASE WHEN a.owner_account_id = lms.current_active_account_id() THEN a.title END,
                    lv.title, a.title),
           COALESCE(CASE WHEN a.owner_account_id = lms.current_active_account_id() THEN a.summary END,
                    lv.summary),
           a.category, a.is_template,
           COALESCE(a.owner_account_id = lms.current_active_account_id(), false),
           COALESCE(acc.display_name, acc.email, 'Jjenga Code'),
           lv.id, lv.version, lv.published_at,
           lv.id IS NULL OR lv.blocks <> a.draft_blocks OR lv.title <> a.title
               OR lv.category <> a.category OR lv.summary IS DISTINCT FROM a.summary,
           jsonb_array_length(CASE WHEN a.owner_account_id = lms.current_active_account_id()
                                   THEN a.draft_blocks ELSE COALESCE(lv.blocks, a.draft_blocks) END),
           a.draft_updated_at
    FROM lms.activities a
    LEFT JOIN LATERAL (
        SELECT v.* FROM lms.activity_versions v WHERE v.activity_id = a.id
        ORDER BY v.version DESC LIMIT 1
    ) lv ON true
    LEFT JOIN lms.accounts acc ON acc.id = a.owner_account_id
    WHERE a.archived_at IS NULL
      AND (lv.id IS NOT NULL OR a.owner_account_id = lms.current_active_account_id())
    ORDER BY a.is_template DESC, (a.owner_account_id = lms.current_active_account_id()) DESC NULLS LAST,
             a.title;
END;
$$;

-- One activity as the caller may see it: the draft (owner) plus its published versions.
CREATE OR REPLACE FUNCTION lms.get_activity(p_activity_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_row lms.activities%ROWTYPE;
    v_mine boolean;
BEGIN
    PERFORM lms.assert_can_use_library();
    SELECT * INTO v_row FROM lms.activities a WHERE a.id = p_activity_id AND a.archived_at IS NULL;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Activity not found.' USING ERRCODE = 'P0002';
    END IF;
    v_mine := lms.can_edit_activity(p_activity_id);
    IF NOT v_mine AND NOT EXISTS (SELECT 1 FROM lms.activity_versions v WHERE v.activity_id = p_activity_id) THEN
        RAISE EXCEPTION 'Activity not found.' USING ERRCODE = 'P0002';
    END IF;
    RETURN jsonb_build_object(
        'id', v_row.id,
        'is_template', v_row.is_template,
        'can_edit', v_mine,
        'based_on_version_id', v_row.based_on_version_id,
        'draft', CASE WHEN v_mine THEN jsonb_build_object(
            'title', v_row.title, 'summary', v_row.summary, 'category', v_row.category,
            'blocks', v_row.draft_blocks, 'updated_at', v_row.draft_updated_at) END,
        'versions', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'id', v.id, 'version', v.version, 'title', v.title, 'summary', v.summary,
                'category', v.category, 'blocks', v.blocks, 'published_at', v.published_at)
                ORDER BY v.version DESC)
            FROM lms.activity_versions v WHERE v.activity_id = v_row.id
        ), '[]'::jsonb)
    );
END;
$$;

-- ─── assignments ────────────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.create_assignment(
    p_class_id uuid,
    p_activity_version_id uuid,
    p_title text,
    p_instructions text,
    p_due_on date
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_id uuid;
BEGIN
    IF NOT lms.can_record_class_attendance(p_class_id) THEN
        RAISE EXCEPTION 'Unauthorized: only an administrator or this class''s lead teacher can do this.'
            USING ERRCODE = '42501';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM lms.activity_versions v JOIN lms.activities a ON a.id = v.activity_id
        WHERE v.id = p_activity_version_id AND a.archived_at IS NULL
    ) THEN
        RAISE EXCEPTION 'Only a published activity version can be assigned.' USING ERRCODE = '23514';
    END IF;
    IF p_due_on IS NOT NULL AND p_due_on < current_date THEN
        RAISE EXCEPTION 'The due date cannot be in the past.' USING ERRCODE = '23514';
    END IF;
    INSERT INTO lms.assignments (class_id, activity_version_id, title, instructions, due_on, created_by_account_id)
    VALUES (p_class_id, p_activity_version_id, btrim(p_title), NULLIF(btrim(p_instructions), ''), p_due_on,
            lms.current_account_id())
    RETURNING id INTO v_id;
    INSERT INTO lms.activity_events (assignment_id, event_type, actor_account_id, detail)
    VALUES (v_id, 'assignment_created', lms.current_account_id(),
            jsonb_build_object('activity_version_id', p_activity_version_id));
    RETURN v_id;
END;
$$;

CREATE OR REPLACE FUNCTION lms.assignment_class_id(p_assignment_id uuid)
RETURNS uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT a.class_id FROM lms.assignments a WHERE a.id = p_assignment_id;
$$;

CREATE OR REPLACE FUNCTION lms.assert_can_teach_assignment(p_assignment_id uuid)
RETURNS uuid
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_class uuid := lms.assignment_class_id(p_assignment_id);
BEGIN
    IF v_class IS NULL OR NOT lms.can_record_class_attendance(v_class) THEN
        RAISE EXCEPTION 'Unauthorized: only an administrator or this class''s lead teacher can do this.'
            USING ERRCODE = '42501';
    END IF;
    RETURN v_class;
END;
$$;

CREATE OR REPLACE FUNCTION lms.close_assignment(p_assignment_id uuid)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    PERFORM lms.assert_can_teach_assignment(p_assignment_id);
    UPDATE lms.assignments a SET status = 'closed', closed_at = COALESCE(a.closed_at, now())
    WHERE a.id = p_assignment_id;
    INSERT INTO lms.activity_events (assignment_id, event_type, actor_account_id)
    VALUES (p_assignment_id, 'assignment_closed', lms.current_account_id());
END;
$$;

-- Assignments of a class with submission counts per status (latest attempt per learner).
CREATE OR REPLACE FUNCTION lms.class_assignments(p_class_id uuid)
RETURNS TABLE (
    assignment_id uuid,
    title text,
    instructions text,
    due_on date,
    status lms.assignment_status,
    created_at timestamptz,
    activity_id uuid,
    activity_version_id uuid,
    activity_version integer,
    category lms.activity_category,
    active_learners integer,
    submitted integer,
    reviewed integer,
    revision_requested integer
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
    WITH latest AS (
        SELECT DISTINCT ON (s.assignment_id, s.enrolment_id) s.assignment_id, s.status
        FROM lms.submissions s
        JOIN lms.enrolments e ON e.id = s.enrolment_id AND e.status = 'active'
        JOIN lms.assignments a ON a.id = s.assignment_id AND a.class_id = p_class_id
        ORDER BY s.assignment_id, s.enrolment_id, s.attempt DESC
    )
    SELECT a.id, a.title, a.instructions, a.due_on, a.status, a.created_at,
           v.activity_id, v.id, v.version, v.category,
           (SELECT count(*)::int FROM lms.enrolments e WHERE e.class_id = p_class_id AND e.status = 'active'),
           (SELECT count(*)::int FROM latest l WHERE l.assignment_id = a.id AND l.status = 'submitted'),
           (SELECT count(*)::int FROM latest l WHERE l.assignment_id = a.id AND l.status = 'reviewed'),
           (SELECT count(*)::int FROM latest l WHERE l.assignment_id = a.id AND l.status = 'revision_requested')
    FROM lms.assignments a
    JOIN lms.activity_versions v ON v.id = a.activity_version_id
    WHERE a.class_id = p_class_id
    ORDER BY (a.status = 'open') DESC, a.due_on NULLS LAST, a.created_at DESC;
END;
$$;

-- ─── submissions ────────────────────────────────────────────────────────────

-- Record an attempt (teacher on the learner's behalf until the learner portal exists).
CREATE OR REPLACE FUNCTION lms.record_submission(
    p_assignment_id uuid,
    p_enrolment_id uuid,
    p_evidence_note text,
    p_evidence_url text,
    p_answers jsonb
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_class uuid := lms.assert_can_teach_assignment(p_assignment_id);
    v_latest lms.submissions%ROWTYPE;
    v_attempt integer := 1;
    v_id uuid;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM lms.enrolments e
        WHERE e.id = p_enrolment_id AND e.class_id = v_class AND e.status = 'active'
    ) THEN
        RAISE EXCEPTION 'The learner is not active in this assignment''s class.' USING ERRCODE = '23514';
    END IF;
    IF EXISTS (SELECT 1 FROM lms.assignments a WHERE a.id = p_assignment_id AND a.status = 'closed') THEN
        RAISE EXCEPTION 'This assignment is closed.' USING ERRCODE = '23514';
    END IF;
    PERFORM 1 FROM lms.enrolments e WHERE e.id = p_enrolment_id FOR UPDATE;
    SELECT * INTO v_latest FROM lms.submissions s
    WHERE s.assignment_id = p_assignment_id AND s.enrolment_id = p_enrolment_id
    ORDER BY s.attempt DESC LIMIT 1;
    IF FOUND THEN
        IF v_latest.status <> 'revision_requested' THEN
            RAISE EXCEPTION 'Submission conflict: attempt % is already %.', v_latest.attempt, v_latest.status
                USING ERRCODE = 'P0001';
        END IF;
        v_attempt := v_latest.attempt + 1;
    END IF;
    INSERT INTO lms.submissions (assignment_id, enrolment_id, attempt, evidence_note, evidence_url, answers,
                                 recorded_by_account_id)
    VALUES (p_assignment_id, p_enrolment_id, v_attempt, NULLIF(btrim(p_evidence_note), ''),
            NULLIF(btrim(p_evidence_url), ''), COALESCE(p_answers, '{}'::jsonb), lms.current_account_id())
    RETURNING id INTO v_id;
    INSERT INTO lms.activity_events (assignment_id, submission_id, event_type, actor_account_id, detail)
    VALUES (p_assignment_id, v_id, 'submission_recorded', lms.current_account_id(),
            jsonb_build_object('attempt', v_attempt));
    RETURN v_id;
END;
$$;

CREATE OR REPLACE FUNCTION lms.review_submission(
    p_submission_id uuid,
    p_decision lms.submission_status,
    p_feedback text,
    p_next_step text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_row lms.submissions%ROWTYPE;
BEGIN
    SELECT * INTO v_row FROM lms.submissions s WHERE s.id = p_submission_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Unauthorized: only an administrator or this class''s lead teacher can do this.'
            USING ERRCODE = '42501';
    END IF;
    PERFORM lms.assert_can_teach_assignment(v_row.assignment_id);
    IF p_decision NOT IN ('reviewed', 'revision_requested') THEN
        RAISE EXCEPTION 'Decide reviewed or revision requested.' USING ERRCODE = '23514';
    END IF;
    IF v_row.status <> 'submitted' THEN
        RAISE EXCEPTION 'Submission conflict: this attempt was already reviewed.' USING ERRCODE = 'P0001';
    END IF;
    IF char_length(btrim(COALESCE(p_feedback, ''))) < 5 THEN
        RAISE EXCEPTION 'Give specific feedback (at least a few words).' USING ERRCODE = '23514';
    END IF;
    UPDATE lms.submissions s
    SET status = p_decision, feedback = btrim(p_feedback), next_step = NULLIF(btrim(p_next_step), ''),
        reviewed_at = now(), reviewed_by_account_id = lms.current_account_id()
    WHERE s.id = p_submission_id;
    INSERT INTO lms.activity_events (assignment_id, submission_id, event_type, actor_account_id, detail)
    VALUES (v_row.assignment_id, p_submission_id, 'submission_reviewed', lms.current_account_id(),
            jsonb_build_object('decision', p_decision));
    RETURN v_row.assignment_id;
END;
$$;

-- An assignment with its activity version and every active learner's attempts.
CREATE OR REPLACE FUNCTION lms.assignment_review_board(p_assignment_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_class uuid := lms.assert_can_teach_assignment(p_assignment_id);
BEGIN
    RETURN (
        SELECT jsonb_build_object(
            'id', a.id, 'class_id', a.class_id, 'class_name', pc.name, 'title', a.title,
            'instructions', a.instructions, 'due_on', a.due_on, 'status', a.status,
            'created_at', a.created_at,
            'activity', jsonb_build_object('activity_id', v.activity_id, 'version_id', v.id,
                'version', v.version, 'title', v.title, 'category', v.category, 'blocks', v.blocks),
            'learners', COALESCE((
                SELECT jsonb_agg(jsonb_build_object(
                    'enrolment_id', e.id,
                    'learner_name', lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name),
                    'attempts', COALESCE((
                        SELECT jsonb_agg(jsonb_build_object(
                            'id', s.id, 'attempt', s.attempt, 'status', s.status,
                            'evidence_note', s.evidence_note, 'evidence_url', s.evidence_url,
                            'answers', s.answers, 'submitted_at', s.submitted_at,
                            'feedback', s.feedback, 'next_step', s.next_step,
                            'reviewed_at', s.reviewed_at,
                            'reviewed_by', COALESCE(ra.display_name, ra.email))
                            ORDER BY s.attempt DESC)
                        FROM lms.submissions s
                        LEFT JOIN lms.accounts ra ON ra.id = s.reviewed_by_account_id
                        WHERE s.assignment_id = a.id AND s.enrolment_id = e.id
                    ), '[]'::jsonb))
                    ORDER BY lp.last_name, lp.first_name, e.id)
                FROM lms.enrolments e
                JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
                WHERE e.class_id = v_class AND e.status = 'active'
            ), '[]'::jsonb)
        )
        FROM lms.assignments a
        JOIN lms.activity_versions v ON v.id = a.activity_version_id
        JOIN lms.program_classes pc ON pc.id = a.class_id
        WHERE a.id = p_assignment_id
    );
END;
$$;

-- ─── grants ─────────────────────────────────────────────────────────────────

REVOKE ALL ON lms.activities, lms.activity_versions, lms.assignments, lms.submissions,
    lms.activity_events FROM PUBLIC;
ALTER TABLE lms.activities ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.activity_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.submissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.activity_events ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON FUNCTION lms.can_edit_activity(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.assert_can_use_library() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.create_activity(text, text, lms.activity_category, jsonb, uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.save_activity_draft(uuid, timestamptz, text, text, lms.activity_category, jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.publish_activity(uuid, timestamptz) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.archive_activity(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.activity_library() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.get_activity(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.create_assignment(uuid, uuid, text, text, date) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.assignment_class_id(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.assert_can_teach_assignment(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.close_assignment(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.class_assignments(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.record_submission(uuid, uuid, text, text, jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.review_submission(uuid, lms.submission_status, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.assignment_review_board(uuid) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.create_activity(text, text, lms.activity_category, jsonb, uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.save_activity_draft(uuid, timestamptz, text, text, lms.activity_category, jsonb) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.publish_activity(uuid, timestamptz) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.archive_activity(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.activity_library() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.get_activity(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.create_assignment(uuid, uuid, text, text, date) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.close_assignment(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.class_assignments(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.record_submission(uuid, uuid, text, text, jsonb) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.review_submission(uuid, lms.submission_status, text, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.assignment_review_board(uuid) TO lms_portal;

COMMIT;
