-- Migration: learner report drafts, teacher review, administrator release
-- Created:  2026-12-21
--
-- LOCAL ONLY / PENDING. Depends on 20261220000001_teacher_reflections.sql. Apply only with the
-- pending migrations before it, in order, after an explicit hosted-apply decision.
--
-- Reports (plan.md "Portfolio and reports", docs/product/teacher-workload.md):
--   * The backend assembles a draft from existing records for one enrolment and period:
--     attendance as context, projects per criterion, competencies and values kept separate, goals.
--     The draft stores the text sections AND a snapshot of the source evidence it used.
--   * Two audiences: 'teacher' (detailed) and 'parent' (ordinary language, released information).
--   * The lead teacher reviews and edits every section, writes their own comment and submits.
--     An administrator releases it or returns it with a note. Nothing is released automatically.
--   * A released report never changes. A later report for the same enrolment and audience is a
--     new version that links to the previous one; history is kept.
--   * Private teacher reflections are never used.
--   * Parent-facing display is not built yet; 'released' records the decision only.
--
-- Security: lms_api has no access. Reads and writes go through SECURITY DEFINER functions:
-- the lead teacher of the class (or an administrator) drafts and submits; only a verified
-- administrator returns or releases.

BEGIN;

CREATE TYPE lms.report_audience AS ENUM ('teacher', 'parent');
CREATE TYPE lms.report_status AS ENUM ('draft', 'submitted', 'returned', 'released');

CREATE TABLE lms.learner_reports (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    enrolment_id            UUID NOT NULL REFERENCES lms.enrolments (id),
    audience                lms.report_audience NOT NULL,
    period_start            DATE NOT NULL,
    period_end              DATE NOT NULL,
    version                 INTEGER NOT NULL CHECK (version >= 1),
    previous_report_id      UUID REFERENCES lms.learner_reports (id),
    status                  lms.report_status NOT NULL DEFAULT 'draft',
    sections                JSONB NOT NULL,
    sources                 JSONB NOT NULL,
    review_note             TEXT CHECK (review_note IS NULL OR char_length(review_note) <= 1000),
    created_by_account_id   UUID REFERENCES lms.accounts (id),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    submitted_at            TIMESTAMPTZ,
    submitted_by_account_id UUID REFERENCES lms.accounts (id),
    reviewed_at             TIMESTAMPTZ,
    reviewed_by_account_id  UUID REFERENCES lms.accounts (id),
    released_at             TIMESTAMPTZ,
    CONSTRAINT learner_reports_period CHECK (period_start <= period_end),
    CONSTRAINT learner_reports_sections_array CHECK (jsonb_typeof(sections) = 'array'),
    CONSTRAINT learner_reports_version_unique UNIQUE (enrolment_id, audience, version),
    CONSTRAINT learner_reports_released_consistency CHECK (
        (status = 'released') = (released_at IS NOT NULL)
    )
);

-- At most one report in progress per enrolment and audience.
CREATE UNIQUE INDEX learner_reports_one_open_idx
    ON lms.learner_reports (enrolment_id, audience)
    WHERE status IN ('draft', 'submitted', 'returned');

CREATE TRIGGER learner_reports_set_updated_at
    BEFORE UPDATE ON lms.learner_reports
    FOR EACH ROW EXECUTE FUNCTION lms.set_updated_at();

CREATE TABLE lms.report_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_id           UUID NOT NULL REFERENCES lms.learner_reports (id),
    event_type          TEXT NOT NULL CHECK (event_type IN (
                            'created', 'refreshed', 'edited', 'submitted', 'returned', 'released')),
    actor_account_id    UUID REFERENCES lms.accounts (id),
    detail              JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX report_events_report_idx ON lms.report_events (report_id, occurred_at);

-- ─── helpers ────────────────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.lock_report_for_teacher(p_report_id uuid)
RETURNS lms.learner_reports
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_row lms.learner_reports%ROWTYPE;
BEGIN
    SELECT * INTO v_row FROM lms.learner_reports lr WHERE lr.id = p_report_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Unauthorized: only an administrator or this class''s lead teacher can do this.'
            USING ERRCODE = '42501';
    END IF;
    PERFORM lms.assert_can_teach_enrolment(v_row.enrolment_id);
    RETURN v_row;
END;
$$;

-- ─── teacher workflows ──────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.create_learner_report(
    p_enrolment_id uuid,
    p_audience lms.report_audience,
    p_period_start date,
    p_period_end date,
    p_sections jsonb,
    p_sources jsonb
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_previous uuid;
    v_version integer;
    v_id uuid;
BEGIN
    PERFORM lms.assert_can_teach_enrolment(p_enrolment_id);
    PERFORM 1 FROM lms.enrolments e WHERE e.id = p_enrolment_id FOR UPDATE;

    IF EXISTS (
        SELECT 1 FROM lms.learner_reports lr
        WHERE lr.enrolment_id = p_enrolment_id AND lr.audience = p_audience
          AND lr.status IN ('draft', 'submitted', 'returned')
    ) THEN
        RAISE EXCEPTION 'Report conflict: a % report for this learner is already in progress.', p_audience
            USING ERRCODE = 'P0001';
    END IF;

    SELECT lr.id, lr.version + 1 INTO v_previous, v_version
    FROM lms.learner_reports lr
    WHERE lr.enrolment_id = p_enrolment_id AND lr.audience = p_audience
    ORDER BY lr.version DESC LIMIT 1;

    INSERT INTO lms.learner_reports (
        enrolment_id, audience, period_start, period_end, version, previous_report_id,
        sections, sources, created_by_account_id
    ) VALUES (
        p_enrolment_id, p_audience, p_period_start, p_period_end, COALESCE(v_version, 1),
        v_previous, p_sections, p_sources, lms.current_account_id()
    )
    RETURNING id INTO v_id;

    INSERT INTO lms.report_events (report_id, event_type, actor_account_id, detail)
    VALUES (v_id, 'created', lms.current_account_id(),
            jsonb_build_object('audience', p_audience, 'version', COALESCE(v_version, 1)));
    RETURN v_id;
END;
$$;

-- Save edited sections (p_sources NULL) or a refresh from records (new sections and sources,
-- optionally a new period). Only drafts and returned reports can change.
CREATE OR REPLACE FUNCTION lms.update_learner_report(
    p_report_id uuid,
    p_expected_updated_at timestamptz,
    p_sections jsonb,
    p_sources jsonb,
    p_period_start date,
    p_period_end date
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_row lms.learner_reports := lms.lock_report_for_teacher(p_report_id);
BEGIN
    IF v_row.status NOT IN ('draft', 'returned') THEN
        RAISE EXCEPTION 'Only a draft or returned report can be changed (this one is %).', v_row.status
            USING ERRCODE = '23514';
    END IF;
    IF p_expected_updated_at IS NULL OR v_row.updated_at <> p_expected_updated_at THEN
        RAISE EXCEPTION 'Report conflict: it changed since you opened it.' USING ERRCODE = 'P0001';
    END IF;
    UPDATE lms.learner_reports lr
    SET sections = p_sections,
        sources = COALESCE(p_sources, lr.sources),
        period_start = COALESCE(p_period_start, lr.period_start),
        period_end = COALESCE(p_period_end, lr.period_end)
    WHERE lr.id = p_report_id;
    INSERT INTO lms.report_events (report_id, event_type, actor_account_id)
    VALUES (p_report_id, CASE WHEN p_sources IS NULL THEN 'edited' ELSE 'refreshed' END,
            lms.current_account_id());
END;
$$;

CREATE OR REPLACE FUNCTION lms.submit_learner_report(p_report_id uuid, p_expected_updated_at timestamptz)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_row lms.learner_reports := lms.lock_report_for_teacher(p_report_id);
BEGIN
    IF v_row.status = 'submitted' THEN
        RETURN;
    END IF;
    IF v_row.status NOT IN ('draft', 'returned') THEN
        RAISE EXCEPTION 'Only a draft or returned report can be submitted.' USING ERRCODE = '23514';
    END IF;
    IF p_expected_updated_at IS NULL OR v_row.updated_at <> p_expected_updated_at THEN
        RAISE EXCEPTION 'Report conflict: it changed since you opened it.' USING ERRCODE = 'P0001';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM jsonb_array_elements(v_row.sections) s
        WHERE s ->> 'key' = 'teacher_comment' AND char_length(btrim(COALESCE(s ->> 'body', ''))) >= 10
    ) THEN
        RAISE EXCEPTION 'Write your own comment (at least a sentence) before submitting.'
            USING ERRCODE = '23514';
    END IF;
    UPDATE lms.learner_reports lr
    SET status = 'submitted', submitted_at = now(),
        submitted_by_account_id = lms.current_account_id(), review_note = NULL
    WHERE lr.id = p_report_id;
    INSERT INTO lms.report_events (report_id, event_type, actor_account_id)
    VALUES (p_report_id, 'submitted', lms.current_account_id());
END;
$$;

-- ─── administrator review ───────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.review_learner_report(
    p_report_id uuid,
    p_decision text,
    p_note text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_row lms.learner_reports%ROWTYPE;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: a verified administrator is required.' USING ERRCODE = '42501';
    END IF;
    SELECT * INTO v_row FROM lms.learner_reports lr WHERE lr.id = p_report_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Report not found.' USING ERRCODE = 'P0002';
    END IF;
    IF p_decision = 'release' AND v_row.status = 'released' THEN
        RETURN;
    END IF;
    IF v_row.status <> 'submitted' THEN
        RAISE EXCEPTION 'Report conflict: only a submitted report can be reviewed (this one is %).', v_row.status
            USING ERRCODE = 'P0001';
    END IF;
    IF p_decision = 'release' THEN
        UPDATE lms.learner_reports lr
        SET status = 'released', released_at = now(), reviewed_at = now(),
            reviewed_by_account_id = lms.current_account_id(),
            review_note = NULLIF(btrim(p_note), '')
        WHERE lr.id = p_report_id;
        INSERT INTO lms.report_events (report_id, event_type, actor_account_id)
        VALUES (p_report_id, 'released', lms.current_account_id());
    ELSIF p_decision = 'return' THEN
        IF char_length(btrim(COALESCE(p_note, ''))) < 5 THEN
            RAISE EXCEPTION 'Say what to change when returning a report.' USING ERRCODE = '23514';
        END IF;
        UPDATE lms.learner_reports lr
        SET status = 'returned', reviewed_at = now(),
            reviewed_by_account_id = lms.current_account_id(), review_note = btrim(p_note)
        WHERE lr.id = p_report_id;
        INSERT INTO lms.report_events (report_id, event_type, actor_account_id, detail)
        VALUES (p_report_id, 'returned', lms.current_account_id(),
                jsonb_build_object('note', btrim(p_note)));
    ELSE
        RAISE EXCEPTION 'Decision must be release or return.' USING ERRCODE = '23514';
    END IF;
END;
$$;

-- ─── reads ──────────────────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.learner_report_document(p_report_id uuid)
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT jsonb_build_object(
        'id', lr.id, 'enrolment_id', lr.enrolment_id, 'audience', lr.audience,
        'period_start', lr.period_start, 'period_end', lr.period_end, 'version', lr.version,
        'previous_report_id', lr.previous_report_id, 'status', lr.status,
        'sections', lr.sections, 'sources', lr.sources, 'review_note', lr.review_note,
        'created_at', lr.created_at, 'updated_at', lr.updated_at,
        'submitted_at', lr.submitted_at, 'reviewed_at', lr.reviewed_at,
        'released_at', lr.released_at,
        'learner_name', lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name),
        'class_id', pc.id, 'class_name', pc.name, 'program_title', p.title,
        'created_by', COALESCE(ca.display_name, ca.email),
        'submitted_by', COALESCE(sa.display_name, sa.email)
    )
    FROM lms.learner_reports lr
    JOIN lms.enrolments e ON e.id = lr.enrolment_id
    JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
    JOIN lms.program_classes pc ON pc.id = e.class_id
    JOIN lms.programs p ON p.id = pc.program_id
    LEFT JOIN lms.accounts ca ON ca.id = lr.created_by_account_id
    LEFT JOIN lms.accounts sa ON sa.id = lr.submitted_by_account_id
    WHERE lr.id = p_report_id;
$$;

-- One report: the class's lead teacher or a verified administrator.
CREATE OR REPLACE FUNCTION lms.get_learner_report(p_report_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_enrolment uuid;
BEGIN
    SELECT lr.enrolment_id INTO v_enrolment FROM lms.learner_reports lr WHERE lr.id = p_report_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Unauthorized: only an administrator or this class''s lead teacher can do this.'
            USING ERRCODE = '42501';
    END IF;
    PERFORM lms.assert_can_teach_enrolment(v_enrolment);
    RETURN lms.learner_report_document(p_report_id);
END;
$$;

-- Report status per active learner in a class the caller teaches (latest report per audience).
CREATE OR REPLACE FUNCTION lms.class_report_overview(p_class_id uuid)
RETURNS TABLE (
    enrolment_id uuid,
    learner_name text,
    enrolled_on date,
    teacher_report_id uuid,
    teacher_status lms.report_status,
    teacher_version integer,
    parent_report_id uuid,
    parent_status lms.report_status,
    parent_version integer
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
    SELECT e.id,
           lms.learner_display_name(lp.first_name, lp.preferred_name, lp.last_name),
           e.enrolled_at::date,
           t.id, t.status, t.version, pr.id, pr.status, pr.version
    FROM lms.enrolments e
    JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
    LEFT JOIN LATERAL (
        SELECT lr.id, lr.status, lr.version FROM lms.learner_reports lr
        WHERE lr.enrolment_id = e.id AND lr.audience = 'teacher'
        ORDER BY lr.version DESC LIMIT 1
    ) t ON true
    LEFT JOIN LATERAL (
        SELECT lr.id, lr.status, lr.version FROM lms.learner_reports lr
        WHERE lr.enrolment_id = e.id AND lr.audience = 'parent'
        ORDER BY lr.version DESC LIMIT 1
    ) pr ON true
    WHERE e.class_id = p_class_id AND e.status = 'active'
    ORDER BY lp.last_name, lp.first_name, e.id;
END;
$$;

-- Reports waiting for, or recently through, administrator review.
CREATE OR REPLACE FUNCTION lms.admin_reports_for_review(p_status lms.report_status)
RETURNS SETOF jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: a verified administrator is required.' USING ERRCODE = '42501';
    END IF;
    RETURN QUERY
    SELECT lms.learner_report_document(lr.id) - 'sections' - 'sources'
    FROM lms.learner_reports lr
    WHERE lr.status = COALESCE(p_status, 'submitted'::lms.report_status)
    ORDER BY COALESCE(lr.submitted_at, lr.updated_at), lr.id
    LIMIT 200;
END;
$$;

-- ─── grants ─────────────────────────────────────────────────────────────────

REVOKE ALL ON lms.learner_reports, lms.report_events FROM PUBLIC;
ALTER TABLE lms.learner_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.report_events ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON FUNCTION lms.lock_report_for_teacher(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.create_learner_report(uuid, lms.report_audience, date, date, jsonb, jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.update_learner_report(uuid, timestamptz, jsonb, jsonb, date, date) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.submit_learner_report(uuid, timestamptz) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.review_learner_report(uuid, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.learner_report_document(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.get_learner_report(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.class_report_overview(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.admin_reports_for_review(lms.report_status) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.create_learner_report(uuid, lms.report_audience, date, date, jsonb, jsonb) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.update_learner_report(uuid, timestamptz, jsonb, jsonb, date, date) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.submit_learner_report(uuid, timestamptz) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.review_learner_report(uuid, text, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.get_learner_report(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.class_report_overview(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.admin_reports_for_review(lms.report_status) TO lms_portal;

COMMIT;
