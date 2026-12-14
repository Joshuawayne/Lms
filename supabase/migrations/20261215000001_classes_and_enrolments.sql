-- Migration: program classes and learner enrolments
-- Created:  2026-12-15
--
-- LOCAL ONLY / PENDING. Depends on 20261106000001_family_foundation_and_consent.sql, which is
-- itself pending and must not be applied to hosted Supabase yet. Apply both together, in order,
-- only after an explicit hosted-apply decision.
--
-- Turns an approved admissions decision into a real placement:
--   * lms.program_classes: a teachable group (cohort) under a program, with an optional lead
--     teacher, schedule notes, dates, its own capacity and a planned -> active -> completed /
--     cancelled lifecycle.
--   * lms.enrolments: one learner placed in one class of the application's program. Created only
--     from an approved, profile-matched application. Capacity is a warning, not a wall: going over
--     the class or program capacity requires a recorded override reason.
--   * lms.class_events / lms.enrolment_events: append-only audit of who did what and why.
--
-- Security model:
--   * lms_api (public website) has no access to any of these tables.
--   * lms_portal reads through RLS policies restricted to verified global administrators (aal2).
--   * Every write goes through a SECURITY DEFINER function that re-checks the administrator,
--     validates state under row locks and writes the audit event in the same transaction.
--     lms_portal holds no INSERT/UPDATE/DELETE grants on these tables.

BEGIN;

-- ─── enum types ─────────────────────────────────────────────────────────────

CREATE TYPE lms.class_status AS ENUM (
    'planned',
    'active',
    'completed',
    'cancelled'
);

CREATE TYPE lms.enrolment_status AS ENUM (
    'active',
    'withdrawn',
    'completed'
);

CREATE TYPE lms.class_event_type AS ENUM (
    'created',
    'updated'
);

CREATE TYPE lms.enrolment_event_type AS ENUM (
    'enrolled',
    'capacity_overridden',
    'withdrawn'
);

-- ─── program classes ────────────────────────────────────────────────────────

CREATE TABLE lms.program_classes (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    program_id               UUID NOT NULL REFERENCES lms.programs (id),
    name                     TEXT NOT NULL
                                 CHECK (char_length(btrim(name)) BETWEEN 2 AND 120),
    schedule_notes           TEXT
                                 CHECK (schedule_notes IS NULL OR char_length(schedule_notes) <= 500),
    starts_on                DATE,
    ends_on                  DATE,
    capacity                 SMALLINT CHECK (capacity IS NULL OR capacity > 0),
    lead_teacher_account_id  UUID REFERENCES lms.accounts (id),
    status                   lms.class_status NOT NULL DEFAULT 'planned',
    created_by_account_id    UUID REFERENCES lms.accounts (id),
    created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- Composite key lets lms.enrolments prove its class belongs to its program.
    CONSTRAINT program_classes_id_program_unique UNIQUE (id, program_id),
    CONSTRAINT program_classes_date_range_valid CHECK (
        starts_on IS NULL OR ends_on IS NULL OR ends_on >= starts_on
    )
);

CREATE UNIQUE INDEX program_classes_program_name_uidx
    ON lms.program_classes (program_id, lower(btrim(name)));
CREATE INDEX program_classes_teacher_idx
    ON lms.program_classes (lead_teacher_account_id)
    WHERE lead_teacher_account_id IS NOT NULL;

CREATE TRIGGER program_classes_set_updated_at
    BEFORE UPDATE ON lms.program_classes
    FOR EACH ROW EXECUTE FUNCTION lms.set_updated_at();

CREATE TABLE lms.class_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    class_id            UUID NOT NULL REFERENCES lms.program_classes (id),
    event_type          lms.class_event_type NOT NULL,
    actor_account_id    UUID REFERENCES lms.accounts (id),
    detail              JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX class_events_class_idx ON lms.class_events (class_id, occurred_at);

-- ─── enrolments ─────────────────────────────────────────────────────────────

CREATE TABLE lms.enrolments (
    id                         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_profile_id         UUID NOT NULL REFERENCES lms.learner_profiles (id),
    program_id                 UUID NOT NULL REFERENCES lms.programs (id),
    class_id                   UUID NOT NULL,
    application_id             UUID REFERENCES lms.enrolment_applications (id),
    status                     lms.enrolment_status NOT NULL DEFAULT 'active',
    notes                      TEXT CHECK (notes IS NULL OR char_length(notes) <= 1000),
    capacity_override_reason   TEXT
                                   CHECK (capacity_override_reason IS NULL
                                          OR char_length(btrim(capacity_override_reason)) BETWEEN 5 AND 500),
    enrolled_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
    enrolled_by_account_id     UUID REFERENCES lms.accounts (id),
    withdrawn_at               TIMESTAMPTZ,
    withdrawn_by_account_id    UUID REFERENCES lms.accounts (id),
    withdrawal_reason          TEXT
                                   CHECK (withdrawal_reason IS NULL
                                          OR char_length(btrim(withdrawal_reason)) BETWEEN 5 AND 500),
    updated_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT enrolments_class_in_program_fk
        FOREIGN KEY (class_id, program_id)
        REFERENCES lms.program_classes (id, program_id),
    CONSTRAINT enrolments_withdrawal_consistency CHECK (
        (status = 'withdrawn'
            AND withdrawn_at IS NOT NULL
            AND withdrawal_reason IS NOT NULL)
        OR (status <> 'withdrawn'
            AND withdrawn_at IS NULL
            AND withdrawn_by_account_id IS NULL
            AND withdrawal_reason IS NULL)
    )
);

-- One placement per application, and a learner holds at most one active seat in a class.
CREATE UNIQUE INDEX enrolments_application_uidx
    ON lms.enrolments (application_id) WHERE application_id IS NOT NULL;
CREATE UNIQUE INDEX enrolments_active_learner_class_uidx
    ON lms.enrolments (learner_profile_id, class_id) WHERE status = 'active';
CREATE INDEX enrolments_class_status_idx ON lms.enrolments (class_id, status);
CREATE INDEX enrolments_program_status_idx ON lms.enrolments (program_id, status);
CREATE INDEX enrolments_learner_idx ON lms.enrolments (learner_profile_id);

CREATE TRIGGER enrolments_set_updated_at
    BEFORE UPDATE ON lms.enrolments
    FOR EACH ROW EXECUTE FUNCTION lms.set_updated_at();

CREATE TABLE lms.enrolment_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    enrolment_id        UUID NOT NULL REFERENCES lms.enrolments (id),
    event_type          lms.enrolment_event_type NOT NULL,
    actor_account_id    UUID REFERENCES lms.accounts (id),
    detail              JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX enrolment_events_enrolment_idx ON lms.enrolment_events (enrolment_id, occurred_at);

-- ─── helpers ────────────────────────────────────────────────────────────────

-- A lead teacher must be an active account holding an active teacher role, either global
-- (program_id IS NULL) or scoped to this class's program.
CREATE OR REPLACE FUNCTION lms.assert_eligible_lead_teacher(
    p_account_id uuid,
    p_program_id uuid
)
RETURNS void
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF p_account_id IS NULL THEN
        RETURN;
    END IF;
    IF NOT EXISTS (
        SELECT 1
        FROM lms.accounts acc
        JOIN lms.account_role_assignments ra
          ON ra.account_id = acc.id
         AND ra.role = 'teacher'
         AND ra.status = 'active'
         AND (ra.program_id IS NULL OR ra.program_id = p_program_id)
        WHERE acc.id = p_account_id
          AND acc.status = 'active'
    ) THEN
        RAISE EXCEPTION 'Lead teacher must be an active account with an active teacher role for this program.'
            USING ERRCODE = '23514';
    END IF;
END;
$$;

-- ─── class workflows ────────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.create_program_class(
    p_program_id uuid,
    p_name text,
    p_schedule_notes text,
    p_starts_on date,
    p_ends_on date,
    p_capacity smallint,
    p_lead_teacher_account_id uuid
)
RETURNS SETOF lms.program_classes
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

    IF NOT EXISTS (SELECT 1 FROM lms.programs p WHERE p.id = p_program_id) THEN
        RAISE EXCEPTION 'Program % not found.', p_program_id
            USING ERRCODE = 'P0002';
    END IF;

    PERFORM lms.assert_eligible_lead_teacher(p_lead_teacher_account_id, p_program_id);

    BEGIN
        INSERT INTO lms.program_classes (
            program_id, name, schedule_notes, starts_on, ends_on, capacity,
            lead_teacher_account_id, created_by_account_id
        ) VALUES (
            p_program_id, btrim(p_name), NULLIF(btrim(p_schedule_notes), ''), p_starts_on,
            p_ends_on, p_capacity, p_lead_teacher_account_id, lms.current_account_id()
        )
        RETURNING * INTO v_class;
    EXCEPTION WHEN unique_violation THEN
        RAISE EXCEPTION 'Class name conflict: this program already has a class with that name.'
            USING ERRCODE = '23505';
    END;

    INSERT INTO lms.class_events (class_id, event_type, actor_account_id, detail)
    VALUES (
        v_class.id,
        'created',
        lms.current_account_id(),
        jsonb_build_object(
            'name', v_class.name,
            'capacity', v_class.capacity,
            'lead_teacher_account_id', v_class.lead_teacher_account_id
        )
    );

    RETURN NEXT v_class;
END;
$$;

-- Full replacement of the editable fields, guarded by optimistic locking on updated_at.
-- Lifecycle: planned -> active | cancelled; active -> completed | cancelled.
-- completed and cancelled are final.
CREATE OR REPLACE FUNCTION lms.update_program_class(
    p_class_id uuid,
    p_expected_updated_at timestamptz,
    p_name text,
    p_schedule_notes text,
    p_starts_on date,
    p_ends_on date,
    p_capacity smallint,
    p_lead_teacher_account_id uuid,
    p_status lms.class_status
)
RETURNS SETOF lms.program_classes
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_current lms.program_classes%ROWTYPE;
    v_updated lms.program_classes%ROWTYPE;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;

    SELECT * INTO v_current
    FROM lms.program_classes pc
    WHERE pc.id = p_class_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Class % not found.', p_class_id
            USING ERRCODE = 'P0002';
    END IF;

    IF v_current.updated_at IS DISTINCT FROM p_expected_updated_at THEN
        RAISE EXCEPTION 'Class update conflict: the class was changed by someone else. Reload and try again.'
            USING ERRCODE = 'P0001';
    END IF;

    IF v_current.status IN ('completed', 'cancelled') THEN
        RAISE EXCEPTION 'Class is % and can no longer be changed.', v_current.status
            USING ERRCODE = '23514';
    END IF;

    IF p_status IS DISTINCT FROM v_current.status AND NOT (
        (v_current.status = 'planned' AND p_status IN ('active', 'cancelled'))
        OR (v_current.status = 'active' AND p_status IN ('completed', 'cancelled'))
    ) THEN
        RAISE EXCEPTION 'Class status cannot move from % to %.', v_current.status, p_status
            USING ERRCODE = '23514';
    END IF;

    PERFORM lms.assert_eligible_lead_teacher(p_lead_teacher_account_id, v_current.program_id);

    BEGIN
        UPDATE lms.program_classes pc
        SET name = btrim(p_name),
            schedule_notes = NULLIF(btrim(p_schedule_notes), ''),
            starts_on = p_starts_on,
            ends_on = p_ends_on,
            capacity = p_capacity,
            lead_teacher_account_id = p_lead_teacher_account_id,
            status = p_status
        WHERE pc.id = p_class_id
        RETURNING * INTO v_updated;
    EXCEPTION WHEN unique_violation THEN
        RAISE EXCEPTION 'Class name conflict: this program already has a class with that name.'
            USING ERRCODE = '23505';
    END;

    INSERT INTO lms.class_events (class_id, event_type, actor_account_id, detail)
    VALUES (
        p_class_id,
        'updated',
        lms.current_account_id(),
        jsonb_build_object(
            'from_status', v_current.status,
            'to_status', v_updated.status,
            'capacity', v_updated.capacity,
            'lead_teacher_account_id', v_updated.lead_teacher_account_id
        )
    );

    RETURN NEXT v_updated;
END;
$$;

-- ─── enrolment workflows ────────────────────────────────────────────────────

-- Place the learner from an approved, profile-matched application into a class of the same
-- program. Safe to retry: the same application and class returns the existing enrolment.
-- Over capacity (class or program), the caller must supply p_capacity_override_reason; the error
-- message starts with "Capacity reached" so adapters can ask the administrator for a reason.
CREATE OR REPLACE FUNCTION lms.enrol_application_in_class(
    p_application_id uuid,
    p_class_id uuid,
    p_notes text,
    p_capacity_override_reason text
)
RETURNS SETOF lms.enrolments
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_app lms.enrolment_applications%ROWTYPE;
    v_class lms.program_classes%ROWTYPE;
    v_program lms.programs%ROWTYPE;
    v_existing lms.enrolments%ROWTYPE;
    v_enrolment lms.enrolments%ROWTYPE;
    v_class_active integer;
    v_program_active integer;
    v_class_full boolean;
    v_program_full boolean;
    v_reason text := NULLIF(btrim(p_capacity_override_reason), '');
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;

    SELECT * INTO v_app
    FROM lms.enrolment_applications ea
    WHERE ea.id = p_application_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Application % not found.', p_application_id
            USING ERRCODE = 'P0002';
    END IF;

    SELECT * INTO v_existing
    FROM lms.enrolments e
    WHERE e.application_id = p_application_id;

    IF FOUND THEN
        IF v_existing.class_id = p_class_id THEN
            RETURN NEXT v_existing;
            RETURN;
        END IF;
        RAISE EXCEPTION 'Enrolment conflict: this application is already enrolled in a different class.'
            USING ERRCODE = 'P0001';
    END IF;

    IF v_app.status <> 'approved' THEN
        RAISE EXCEPTION 'Only approved applications can be enrolled (current status: %).', v_app.status
            USING ERRCODE = '23514';
    END IF;

    IF v_app.matched_learner_profile_id IS NULL THEN
        RAISE EXCEPTION 'Application must be matched to a learner profile before enrolment.'
            USING ERRCODE = '23514';
    END IF;

    -- Lock order: application, program, class. Program and class locks serialise capacity counts.
    SELECT * INTO v_program
    FROM lms.programs p
    WHERE p.id = v_app.program_id
    FOR UPDATE;

    SELECT * INTO v_class
    FROM lms.program_classes pc
    WHERE pc.id = p_class_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Class % not found.', p_class_id
            USING ERRCODE = 'P0002';
    END IF;

    IF v_class.program_id <> v_app.program_id THEN
        RAISE EXCEPTION 'The class belongs to a different program than the application.'
            USING ERRCODE = '23514';
    END IF;

    IF v_class.status NOT IN ('planned', 'active') THEN
        RAISE EXCEPTION 'Class is % and is not accepting enrolments.', v_class.status
            USING ERRCODE = '23514';
    END IF;

    IF EXISTS (
        SELECT 1 FROM lms.enrolments e
        WHERE e.learner_profile_id = v_app.matched_learner_profile_id
          AND e.class_id = p_class_id
          AND e.status = 'active'
    ) THEN
        RAISE EXCEPTION 'Enrolment conflict: this learner is already actively enrolled in the class.'
            USING ERRCODE = 'P0001';
    END IF;

    SELECT count(*) INTO v_class_active
    FROM lms.enrolments e
    WHERE e.class_id = p_class_id AND e.status = 'active';

    SELECT count(*) INTO v_program_active
    FROM lms.enrolments e
    WHERE e.program_id = v_app.program_id AND e.status = 'active';

    v_class_full := v_class.capacity IS NOT NULL AND v_class_active >= v_class.capacity;
    v_program_full := v_program.max_enrolments IS NOT NULL
        AND v_program_active >= v_program.max_enrolments;

    IF (v_class_full OR v_program_full) AND (v_reason IS NULL OR char_length(v_reason) < 5) THEN
        RAISE EXCEPTION 'Capacity reached: class %/%, program %/%. Record a reason of at least 5 characters to enrol over capacity.',
            v_class_active, COALESCE(v_class.capacity::text, 'unlimited'),
            v_program_active, COALESCE(v_program.max_enrolments::text, 'unlimited')
            USING ERRCODE = '23514';
    END IF;

    INSERT INTO lms.enrolments (
        learner_profile_id, program_id, class_id, application_id, notes,
        capacity_override_reason, enrolled_by_account_id
    ) VALUES (
        v_app.matched_learner_profile_id, v_app.program_id, p_class_id, p_application_id,
        NULLIF(btrim(p_notes), ''),
        CASE WHEN v_class_full OR v_program_full THEN v_reason ELSE NULL END,
        lms.current_account_id()
    )
    RETURNING * INTO v_enrolment;

    INSERT INTO lms.enrolment_events (enrolment_id, event_type, actor_account_id, detail)
    VALUES (
        v_enrolment.id,
        'enrolled',
        lms.current_account_id(),
        jsonb_build_object(
            'application_id', p_application_id,
            'class_id', p_class_id,
            'program_id', v_app.program_id,
            'notes', v_enrolment.notes
        )
    );

    IF v_class_full OR v_program_full THEN
        INSERT INTO lms.enrolment_events (enrolment_id, event_type, actor_account_id, detail)
        VALUES (
            v_enrolment.id,
            'capacity_overridden',
            lms.current_account_id(),
            jsonb_build_object(
                'reason', v_reason,
                'class_active_before', v_class_active,
                'class_capacity', v_class.capacity,
                'program_active_before', v_program_active,
                'program_capacity', v_program.max_enrolments
            )
        );
    END IF;

    RETURN NEXT v_enrolment;
END;
$$;

CREATE OR REPLACE FUNCTION lms.withdraw_enrolment(
    p_enrolment_id uuid,
    p_reason text
)
RETURNS SETOF lms.enrolments
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_current lms.enrolments%ROWTYPE;
    v_updated lms.enrolments%ROWTYPE;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;

    SELECT * INTO v_current
    FROM lms.enrolments e
    WHERE e.id = p_enrolment_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Enrolment % not found.', p_enrolment_id
            USING ERRCODE = 'P0002';
    END IF;

    -- Safe replay.
    IF v_current.status = 'withdrawn' THEN
        RETURN NEXT v_current;
        RETURN;
    END IF;

    IF v_current.status <> 'active' THEN
        RAISE EXCEPTION 'Only active enrolments can be withdrawn (current status: %).', v_current.status
            USING ERRCODE = '23514';
    END IF;

    IF p_reason IS NULL OR char_length(btrim(p_reason)) < 5 THEN
        RAISE EXCEPTION 'A withdrawal reason of at least 5 characters is required.'
            USING ERRCODE = '23514';
    END IF;

    UPDATE lms.enrolments e
    SET status = 'withdrawn',
        withdrawn_at = now(),
        withdrawn_by_account_id = lms.current_account_id(),
        withdrawal_reason = btrim(p_reason)
    WHERE e.id = p_enrolment_id
    RETURNING * INTO v_updated;

    INSERT INTO lms.enrolment_events (enrolment_id, event_type, actor_account_id, detail)
    VALUES (
        p_enrolment_id,
        'withdrawn',
        lms.current_account_id(),
        jsonb_build_object('reason', btrim(p_reason))
    );

    RETURN NEXT v_updated;
END;
$$;

-- ─── grants ─────────────────────────────────────────────────────────────────

REVOKE ALL ON lms.program_classes, lms.class_events, lms.enrolments, lms.enrolment_events
    FROM PUBLIC;

GRANT SELECT ON lms.program_classes TO lms_portal;
GRANT SELECT ON lms.class_events TO lms_portal;
GRANT SELECT ON lms.enrolments TO lms_portal;
GRANT SELECT ON lms.enrolment_events TO lms_portal;

REVOKE ALL ON FUNCTION lms.assert_eligible_lead_teacher(uuid, uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.create_program_class(uuid, text, text, date, date, smallint, uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.update_program_class(uuid, timestamptz, text, text, date, date, smallint, uuid, lms.class_status) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.enrol_application_in_class(uuid, uuid, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.withdraw_enrolment(uuid, text) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.create_program_class(uuid, text, text, date, date, smallint, uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.update_program_class(uuid, timestamptz, text, text, date, date, smallint, uuid, lms.class_status) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.enrol_application_in_class(uuid, uuid, text, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.withdraw_enrolment(uuid, text) TO lms_portal;

-- ─── row level security ─────────────────────────────────────────────────────

ALTER TABLE lms.program_classes ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.class_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.enrolments ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.enrolment_events ENABLE ROW LEVEL SECURITY;

CREATE POLICY program_classes_admin_select ON lms.program_classes
    FOR SELECT TO lms_portal
    USING (lms.is_verified_administrator());

CREATE POLICY class_events_admin_select ON lms.class_events
    FOR SELECT TO lms_portal
    USING (lms.is_verified_administrator());

CREATE POLICY enrolments_admin_select ON lms.enrolments
    FOR SELECT TO lms_portal
    USING (lms.is_verified_administrator());

CREATE POLICY enrolment_events_admin_select ON lms.enrolment_events
    FOR SELECT TO lms_portal
    USING (lms.is_verified_administrator());

COMMIT;
