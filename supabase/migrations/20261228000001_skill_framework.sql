-- Phase 3 of the student portal: the program skill framework.
--
-- Pending, local only. Do not apply to hosted Supabase.
--
-- Each program has one skill framework that its teachers build from scratch. Skills sit in five
-- areas (technical, creative, communication, business, teamwork) and may build on an earlier
-- skill. Any teacher in the program proposes a change (add, edit, merge, retire); the program's
-- lead teacher (lead of any class in it) or an administrator approves it, and a change they make
-- themselves applies at once. Every change is kept in lms.skill_changes, so the framework has a
-- full history. Renaming keeps the skill id; merging points the old skill at the survivor and
-- moves its tags, so learners' history stays attached (lms.resolve_skill follows merges).
--
-- Activities, and single questions or other blocks inside them, are tagged with the skills they
-- build. Tags belong to the program's framework, not to the activity's content, so a teacher may
-- tag a Jjenga Code template for their program without editing it. Untagged work still counts
-- as work; it just does not move the skill map (phase 4).
--
-- The administrator's meeting view brings together, per program: which skills each class's
-- assigned content covers and which skills have no activity yet; changes waiting for approval
-- and who proposed them; where learners are commonly stuck, by skill (counts only, never names);
-- and content each teacher has added since the last recorded meeting.

-- ─── who may do what ────────────────────────────────────────────────────────

-- A teacher of the program: an active teacher role for this program or for all programs.
CREATE OR REPLACE FUNCTION lms.is_program_teacher(p_program_id uuid)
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
          AND (ra.program_id IS NULL OR ra.program_id = p_program_id)
    );
$$;

-- The program's lead teacher: an active teacher who leads at least one class in the program.
CREATE OR REPLACE FUNCTION lms.is_program_lead(p_program_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT lms.is_program_teacher(p_program_id) AND EXISTS (
        SELECT 1 FROM lms.program_classes pc
        WHERE pc.program_id = p_program_id
          AND pc.lead_teacher_account_id = lms.current_active_account_id()
          AND pc.status IN ('planned', 'active')
    );
$$;

CREATE OR REPLACE FUNCTION lms.can_approve_skills(p_program_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT lms.is_verified_administrator() OR lms.is_program_lead(p_program_id);
$$;

CREATE OR REPLACE FUNCTION lms.can_read_skills(p_program_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT lms.is_verified_administrator() OR lms.is_program_teacher(p_program_id);
$$;

-- ─── tables ─────────────────────────────────────────────────────────────────

CREATE TABLE lms.program_skills (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    program_id            UUID NOT NULL REFERENCES lms.programs (id),
    area                  TEXT NOT NULL
                              CHECK (area IN ('technical', 'creative', 'communication',
                                              'business', 'teamwork')),
    name                  TEXT NOT NULL CHECK (char_length(btrim(name)) BETWEEN 2 AND 80),
    description           TEXT CHECK (description IS NULL OR char_length(description) <= 500),
    builds_on_skill_id    UUID REFERENCES lms.program_skills (id),
    status                TEXT NOT NULL DEFAULT 'active'
                              CHECK (status IN ('active', 'retired', 'merged')),
    merged_into_skill_id  UUID REFERENCES lms.program_skills (id),
    created_by_account_id UUID REFERENCES lms.accounts (id),
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT program_skills_merge_consistency
        CHECK ((status = 'merged') = (merged_into_skill_id IS NOT NULL)),
    CONSTRAINT program_skills_not_own_base CHECK (builds_on_skill_id IS DISTINCT FROM id)
);

CREATE UNIQUE INDEX program_skills_active_name_unique
    ON lms.program_skills (program_id, lower(btrim(name))) WHERE status = 'active';
CREATE INDEX program_skills_program_idx ON lms.program_skills (program_id, area, name);

CREATE TABLE lms.skill_changes (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    program_id            UUID NOT NULL REFERENCES lms.programs (id),
    kind                  TEXT NOT NULL CHECK (kind IN ('add', 'edit', 'merge', 'retire')),
    skill_id              UUID REFERENCES lms.program_skills (id),
    payload               JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(payload) = 'object'),
    reason                TEXT CHECK (reason IS NULL OR char_length(reason) <= 500),
    status                TEXT NOT NULL DEFAULT 'pending'
                              CHECK (status IN ('pending', 'applied', 'rejected', 'withdrawn')),
    proposed_by_account_id UUID NOT NULL REFERENCES lms.accounts (id),
    proposed_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_by_account_id UUID REFERENCES lms.accounts (id),
    decided_at            TIMESTAMPTZ,
    decision_note         TEXT CHECK (decision_note IS NULL OR char_length(decision_note) <= 500),
    result_skill_id       UUID REFERENCES lms.program_skills (id),
    CONSTRAINT skill_changes_target CHECK ((kind = 'add') = (skill_id IS NULL)),
    CONSTRAINT skill_changes_decided CHECK ((status = 'pending') = (decided_at IS NULL))
);

CREATE INDEX skill_changes_program_idx ON lms.skill_changes (program_id, status, proposed_at DESC);

CREATE TABLE lms.activity_skill_tags (
    activity_id         UUID NOT NULL REFERENCES lms.activities (id),
    block_id            TEXT NOT NULL DEFAULT ''
                            CHECK (block_id = '' OR block_id ~ '^[A-Za-z0-9_-]{1,40}$'),
    skill_id            UUID NOT NULL REFERENCES lms.program_skills (id),
    tagged_by_account_id UUID REFERENCES lms.accounts (id),
    tagged_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (activity_id, block_id, skill_id)
);

CREATE INDEX activity_skill_tags_skill_idx ON lms.activity_skill_tags (skill_id);

CREATE TABLE lms.skill_meetings (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    program_id            UUID NOT NULL REFERENCES lms.programs (id),
    held_on               DATE NOT NULL,
    notes                 TEXT CHECK (notes IS NULL OR char_length(notes) <= 2000),
    recorded_by_account_id UUID REFERENCES lms.accounts (id),
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX skill_meetings_program_idx ON lms.skill_meetings (program_id, held_on DESC);

ALTER TABLE lms.program_skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.skill_changes ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.activity_skill_tags ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.skill_meetings ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON lms.program_skills, lms.skill_changes, lms.activity_skill_tags, lms.skill_meetings
    FROM PUBLIC;

-- ─── helpers ────────────────────────────────────────────────────────────────

-- Follow merges to the skill that carries a learner's history today.
CREATE OR REPLACE FUNCTION lms.resolve_skill(p_skill_id uuid)
RETURNS uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    WITH RECURSIVE chain(id, next, depth) AS (
        SELECT s.id, s.merged_into_skill_id, 0 FROM lms.program_skills s WHERE s.id = p_skill_id
        UNION ALL
        SELECT s.id, s.merged_into_skill_id, c.depth + 1
        FROM chain c JOIN lms.program_skills s ON s.id = c.next
        WHERE c.depth < 50
    )
    SELECT id FROM chain WHERE next IS NULL ORDER BY depth DESC LIMIT 1;
$$;

-- Areas in the order the spec lists them, for every list of skills.
CREATE OR REPLACE FUNCTION lms.skill_area_order(p_area text)
RETURNS integer
LANGUAGE sql
IMMUTABLE
SET search_path = lms, pg_temp
AS $$
    SELECT COALESCE(array_position(
        ARRAY['technical', 'creative', 'communication', 'business', 'teamwork'], p_area), 99);
$$;

CREATE OR REPLACE FUNCTION lms.skill_actor_name(p_account_id uuid)
RETURNS text
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT COALESCE(a.display_name, a.email) FROM lms.accounts a WHERE a.id = p_account_id;
$$;

-- Validate the fields of an add or edit; returns the cleaned payload.
CREATE OR REPLACE FUNCTION lms.clean_skill_payload(
    p_program_id uuid, p_skill_id uuid, p_payload jsonb, p_require_all boolean
)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_out jsonb := '{}'::jsonb;
    v_name text;
    v_area text;
    v_desc text;
    v_base uuid;
    v_walk uuid;
    v_steps integer := 0;
BEGIN
    IF p_payload ? 'name' THEN
        v_name := btrim(p_payload->>'name');
        IF v_name IS NULL OR char_length(v_name) NOT BETWEEN 2 AND 80 THEN
            RAISE EXCEPTION 'A skill name needs 2 to 80 characters.' USING ERRCODE = 'P0001';
        END IF;
        v_out := v_out || jsonb_build_object('name', v_name);
    ELSIF p_require_all THEN
        RAISE EXCEPTION 'A skill name needs 2 to 80 characters.' USING ERRCODE = 'P0001';
    END IF;

    IF p_payload ? 'area' THEN
        v_area := p_payload->>'area';
        IF v_area IS NULL OR v_area NOT IN ('technical', 'creative', 'communication', 'business', 'teamwork') THEN
            RAISE EXCEPTION 'Choose an area: technical, creative, communication, business or teamwork.'
                USING ERRCODE = 'P0001';
        END IF;
        v_out := v_out || jsonb_build_object('area', v_area);
    ELSIF p_require_all THEN
        RAISE EXCEPTION 'Choose an area: technical, creative, communication, business or teamwork.'
            USING ERRCODE = 'P0001';
    END IF;

    IF p_payload ? 'description' THEN
        v_desc := NULLIF(btrim(p_payload->>'description'), '');
        IF v_desc IS NOT NULL AND char_length(v_desc) > 500 THEN
            RAISE EXCEPTION 'Keep the description under 500 characters.' USING ERRCODE = 'P0001';
        END IF;
        v_out := v_out || jsonb_build_object('description', v_desc);
    END IF;

    IF p_payload ? 'builds_on_skill_id' THEN
        v_base := NULLIF(p_payload->>'builds_on_skill_id', '')::uuid;
        IF v_base IS NOT NULL THEN
            IF NOT EXISTS (
                SELECT 1 FROM lms.program_skills s
                WHERE s.id = v_base AND s.program_id = p_program_id AND s.status = 'active'
            ) THEN
                RAISE EXCEPTION 'A skill can only build on an active skill in the same program.'
                    USING ERRCODE = 'P0001';
            END IF;
            IF p_skill_id IS NOT NULL THEN
                v_walk := v_base;
                WHILE v_walk IS NOT NULL AND v_steps < 100 LOOP
                    IF v_walk = p_skill_id THEN
                        RAISE EXCEPTION 'That would make the skill build on itself.'
                            USING ERRCODE = 'P0001';
                    END IF;
                    SELECT s.builds_on_skill_id INTO v_walk FROM lms.program_skills s WHERE s.id = v_walk;
                    v_steps := v_steps + 1;
                END LOOP;
            END IF;
        END IF;
        v_out := v_out || jsonb_build_object('builds_on_skill_id', v_base);
    END IF;

    IF v_name IS NOT NULL AND EXISTS (
        SELECT 1 FROM lms.program_skills s
        WHERE s.program_id = p_program_id AND s.status = 'active'
          AND lower(btrim(s.name)) = lower(v_name)
          AND s.id IS DISTINCT FROM p_skill_id
    ) THEN
        RAISE EXCEPTION 'This program already has a skill called "%".', v_name USING ERRCODE = 'P0001';
    END IF;
    RETURN v_out;
END;
$$;

-- Apply one change. Caller has already checked authority. Returns the resulting skill id.
CREATE OR REPLACE FUNCTION lms.apply_skill_change(p_change_id uuid)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    c lms.skill_changes%ROWTYPE;
    v_payload jsonb;
    v_skill uuid;
    v_into uuid;
BEGIN
    SELECT * INTO c FROM lms.skill_changes WHERE id = p_change_id FOR UPDATE;
    IF c.kind <> 'add' AND NOT EXISTS (
        SELECT 1 FROM lms.program_skills s WHERE s.id = c.skill_id AND s.status = 'active'
    ) THEN
        RAISE EXCEPTION 'Skill change conflict: this skill was already merged or retired.';
    END IF;

    IF c.kind = 'add' THEN
        v_payload := lms.clean_skill_payload(c.program_id, NULL, c.payload, true);
        INSERT INTO lms.program_skills (program_id, area, name, description, builds_on_skill_id,
                                        created_by_account_id)
        VALUES (c.program_id, v_payload->>'area', v_payload->>'name', v_payload->>'description',
                (v_payload->>'builds_on_skill_id')::uuid, c.proposed_by_account_id)
        RETURNING id INTO v_skill;

    ELSIF c.kind = 'edit' THEN
        v_payload := lms.clean_skill_payload(c.program_id, c.skill_id, c.payload, false);
        UPDATE lms.program_skills s SET
            name = COALESCE(v_payload->>'name', s.name),
            area = COALESCE(v_payload->>'area', s.area),
            description = CASE WHEN v_payload ? 'description' THEN v_payload->>'description' ELSE s.description END,
            builds_on_skill_id = CASE WHEN v_payload ? 'builds_on_skill_id'
                                      THEN (v_payload->>'builds_on_skill_id')::uuid ELSE s.builds_on_skill_id END,
            updated_at = now()
        WHERE s.id = c.skill_id;
        v_skill := c.skill_id;

    ELSIF c.kind = 'merge' THEN
        v_into := NULLIF(c.payload->>'into_skill_id', '')::uuid;
        IF v_into IS NULL OR v_into = c.skill_id OR NOT EXISTS (
            SELECT 1 FROM lms.program_skills s
            WHERE s.id = v_into AND s.program_id = c.program_id AND s.status = 'active'
        ) THEN
            RAISE EXCEPTION 'Choose another active skill in this program to merge into.'
                USING ERRCODE = 'P0001';
        END IF;
        INSERT INTO lms.activity_skill_tags (activity_id, block_id, skill_id, tagged_by_account_id, tagged_at)
        SELECT t.activity_id, t.block_id, v_into, t.tagged_by_account_id, t.tagged_at
        FROM lms.activity_skill_tags t WHERE t.skill_id = c.skill_id
        ON CONFLICT DO NOTHING;
        DELETE FROM lms.activity_skill_tags WHERE skill_id = c.skill_id;
        UPDATE lms.program_skills SET builds_on_skill_id = CASE WHEN id = v_into THEN NULL ELSE v_into END,
                                      updated_at = now()
        WHERE builds_on_skill_id = c.skill_id;
        UPDATE lms.program_skills SET status = 'merged', merged_into_skill_id = v_into, updated_at = now()
        WHERE id = c.skill_id;
        v_skill := v_into;

    ELSE -- retire
        UPDATE lms.program_skills SET status = 'retired', updated_at = now() WHERE id = c.skill_id;
        v_skill := c.skill_id;
    END IF;

    UPDATE lms.skill_changes SET
        status = 'applied',
        decided_by_account_id = lms.current_active_account_id(),
        decided_at = now(),
        result_skill_id = v_skill
    WHERE id = p_change_id;
    RETURN v_skill;
END;
$$;

-- ─── framework workflows ────────────────────────────────────────────────────

-- Programs where the caller can see the framework, with their authority in each.
CREATE OR REPLACE FUNCTION lms.my_skill_programs()
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT COALESCE(jsonb_agg(jsonb_build_object(
        'program_id', p.id,
        'title', p.title,
        'can_approve', lms.can_approve_skills(p.id),
        'skill_count', (SELECT count(*) FROM lms.program_skills s WHERE s.program_id = p.id AND s.status = 'active'),
        'pending_count', (SELECT count(*) FROM lms.skill_changes c WHERE c.program_id = p.id AND c.status = 'pending')
    ) ORDER BY p.title), '[]'::jsonb)
    FROM lms.programs p
    WHERE p.status <> 'archived' AND lms.can_read_skills(p.id);
$$;

CREATE OR REPLACE FUNCTION lms.program_skill_framework(p_program_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_title text;
BEGIN
    SELECT title INTO v_title FROM lms.programs WHERE id = p_program_id;
    IF v_title IS NULL THEN
        RAISE EXCEPTION 'Program not found.' USING ERRCODE = 'P0002';
    END IF;
    IF NOT lms.can_read_skills(p_program_id) THEN
        RAISE EXCEPTION 'Unauthorized: a teacher of this program or an administrator is required.'
            USING ERRCODE = '42501';
    END IF;

    RETURN jsonb_build_object(
        'program_id', p_program_id,
        'title', v_title,
        'can_approve', lms.can_approve_skills(p_program_id),
        'can_propose', lms.is_program_teacher(p_program_id) OR lms.is_verified_administrator(),
        'skills', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'skill_id', s.id,
                'area', s.area,
                'name', s.name,
                'description', s.description,
                'builds_on_skill_id', s.builds_on_skill_id,
                'builds_on_name', b.name,
                'activity_count', (SELECT count(DISTINCT t.activity_id) FROM lms.activity_skill_tags t WHERE t.skill_id = s.id),
                'updated_at', s.updated_at
            ) ORDER BY lms.skill_area_order(s.area), lower(s.name))
            FROM lms.program_skills s
            LEFT JOIN lms.program_skills b ON b.id = s.builds_on_skill_id
            WHERE s.program_id = p_program_id AND s.status = 'active'
        ), '[]'::jsonb),
        'changes', COALESCE((
            SELECT jsonb_agg(row ORDER BY (row->>'status') <> 'pending', row->>'proposed_at' DESC)
            FROM (
                SELECT jsonb_build_object(
                    'change_id', c.id,
                    'kind', c.kind,
                    'skill_id', c.skill_id,
                    'skill_name', s.name,
                    'payload', c.payload,
                    'into_skill_name', (SELECT i.name FROM lms.program_skills i
                                        WHERE i.id = NULLIF(c.payload->>'into_skill_id', '')::uuid),
                    'reason', c.reason,
                    'status', c.status,
                    'proposed_by', lms.skill_actor_name(c.proposed_by_account_id),
                    'is_mine', c.proposed_by_account_id = lms.current_active_account_id(),
                    'proposed_at', c.proposed_at,
                    'decided_by', lms.skill_actor_name(c.decided_by_account_id),
                    'decided_at', c.decided_at,
                    'decision_note', c.decision_note
                ) AS row
                FROM lms.skill_changes c
                LEFT JOIN lms.program_skills s ON s.id = c.skill_id
                WHERE c.program_id = p_program_id
                  AND (c.status = 'pending' OR c.decided_at > now() - interval '90 days')
                ORDER BY c.proposed_at DESC
                LIMIT 100
            ) recent
        ), '[]'::jsonb)
    );
END;
$$;

-- Propose a change. When the caller can approve, it applies at once (still recorded).
-- p_payload: add/edit → {name, area, description, builds_on_skill_id}; merge → {into_skill_id}.
CREATE OR REPLACE FUNCTION lms.propose_skill_change(
    p_program_id uuid, p_kind text, p_skill_id uuid, p_payload jsonb, p_reason text
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_id uuid;
    v_payload jsonb := COALESCE(p_payload, '{}'::jsonb);
    v_applied boolean := false;
    v_skill uuid;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM lms.programs WHERE id = p_program_id) THEN
        RAISE EXCEPTION 'Program not found.' USING ERRCODE = 'P0002';
    END IF;
    IF NOT (lms.is_program_teacher(p_program_id) OR lms.is_verified_administrator()) THEN
        RAISE EXCEPTION 'Unauthorized: a teacher of this program or an administrator is required.'
            USING ERRCODE = '42501';
    END IF;
    IF p_kind NOT IN ('add', 'edit', 'merge', 'retire') THEN
        RAISE EXCEPTION 'Unknown kind of change.' USING ERRCODE = 'P0001';
    END IF;
    IF (p_kind = 'add') <> (p_skill_id IS NULL) THEN
        RAISE EXCEPTION 'Name the skill to change (but not for a new skill).' USING ERRCODE = 'P0001';
    END IF;
    IF p_skill_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM lms.program_skills s
        WHERE s.id = p_skill_id AND s.program_id = p_program_id AND s.status = 'active'
    ) THEN
        RAISE EXCEPTION 'Skill not found in this program.' USING ERRCODE = 'P0002';
    END IF;

    -- Validate now so a teacher hears about a mistake straight away, not at approval.
    IF p_kind = 'add' THEN
        v_payload := lms.clean_skill_payload(p_program_id, NULL, v_payload, true);
    ELSIF p_kind = 'edit' THEN
        v_payload := lms.clean_skill_payload(p_program_id, p_skill_id, v_payload, false);
        IF v_payload = '{}'::jsonb THEN
            RAISE EXCEPTION 'Nothing to change.' USING ERRCODE = 'P0001';
        END IF;
    ELSIF p_kind = 'merge' THEN
        IF NOT EXISTS (
            SELECT 1 FROM lms.program_skills s
            WHERE s.id = NULLIF(v_payload->>'into_skill_id', '')::uuid
              AND s.id <> p_skill_id AND s.program_id = p_program_id AND s.status = 'active'
        ) THEN
            RAISE EXCEPTION 'Choose another active skill in this program to merge into.'
                USING ERRCODE = 'P0001';
        END IF;
        v_payload := jsonb_build_object('into_skill_id', v_payload->>'into_skill_id');
    ELSE
        v_payload := '{}'::jsonb;
    END IF;

    IF p_reason IS NOT NULL AND char_length(p_reason) > 500 THEN
        RAISE EXCEPTION 'Keep the reason under 500 characters.' USING ERRCODE = 'P0001';
    END IF;

    INSERT INTO lms.skill_changes (program_id, kind, skill_id, payload, reason, proposed_by_account_id)
    VALUES (p_program_id, p_kind, p_skill_id, v_payload, NULLIF(btrim(p_reason), ''),
            lms.current_active_account_id())
    RETURNING id INTO v_id;

    IF lms.can_approve_skills(p_program_id) THEN
        v_skill := lms.apply_skill_change(v_id);
        v_applied := true;
    END IF;

    RETURN jsonb_build_object('change_id', v_id, 'applied', v_applied, 'skill_id', v_skill);
END;
$$;

CREATE OR REPLACE FUNCTION lms.decide_skill_change(p_change_id uuid, p_decision text, p_note text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    c lms.skill_changes%ROWTYPE;
    v_skill uuid;
BEGIN
    SELECT * INTO c FROM lms.skill_changes WHERE id = p_change_id FOR UPDATE;
    IF NOT FOUND OR NOT lms.can_read_skills(c.program_id) THEN
        RAISE EXCEPTION 'Change not found.' USING ERRCODE = 'P0002';
    END IF;
    IF NOT lms.can_approve_skills(c.program_id) THEN
        RAISE EXCEPTION 'Unauthorized: the program lead teacher or an administrator approves changes.'
            USING ERRCODE = '42501';
    END IF;
    IF c.status <> 'pending' THEN
        RAISE EXCEPTION 'Skill change conflict: this change was already decided.';
    END IF;
    IF p_note IS NOT NULL AND char_length(p_note) > 500 THEN
        RAISE EXCEPTION 'Keep the note under 500 characters.' USING ERRCODE = 'P0001';
    END IF;

    IF p_decision = 'approve' THEN
        v_skill := lms.apply_skill_change(p_change_id);
        UPDATE lms.skill_changes SET decision_note = NULLIF(btrim(p_note), '') WHERE id = p_change_id;
    ELSIF p_decision = 'reject' THEN
        IF p_note IS NULL OR char_length(btrim(p_note)) < 3 THEN
            RAISE EXCEPTION 'Say briefly why, so the teacher can learn from it.' USING ERRCODE = 'P0001';
        END IF;
        UPDATE lms.skill_changes SET status = 'rejected', decided_by_account_id = lms.current_active_account_id(),
                                     decided_at = now(), decision_note = btrim(p_note)
        WHERE id = p_change_id;
    ELSE
        RAISE EXCEPTION 'Decide approve or reject.' USING ERRCODE = 'P0001';
    END IF;
    RETURN jsonb_build_object('change_id', p_change_id, 'program_id', c.program_id, 'status',
                              CASE WHEN p_decision = 'approve' THEN 'applied' ELSE 'rejected' END,
                              'skill_id', v_skill);
END;
$$;

CREATE OR REPLACE FUNCTION lms.withdraw_skill_change(p_change_id uuid)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    UPDATE lms.skill_changes SET status = 'withdrawn', decided_by_account_id = lms.current_active_account_id(),
                                 decided_at = now()
    WHERE id = p_change_id AND status = 'pending'
      AND proposed_by_account_id = lms.current_active_account_id();
    IF NOT FOUND THEN
        RAISE EXCEPTION 'No pending change of yours with that id.' USING ERRCODE = 'P0002';
    END IF;
END;
$$;

-- ─── tagging ────────────────────────────────────────────────────────────────

-- The activity is usable from the caller's library: their own, a template, or published.
CREATE OR REPLACE FUNCTION lms.can_tag_activity(p_activity_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT lms.can_use_rubrics() AND EXISTS (
        SELECT 1 FROM lms.activities a
        WHERE a.id = p_activity_id AND a.archived_at IS NULL
          AND (a.is_template
               OR a.owner_account_id = lms.current_active_account_id()
               OR lms.is_verified_administrator()
               OR EXISTS (SELECT 1 FROM lms.activity_versions v WHERE v.activity_id = a.id))
    );
$$;

-- Tags on an activity, and the frameworks the caller may tag from.
CREATE OR REPLACE FUNCTION lms.activity_skill_tags_view(p_activity_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF NOT lms.can_tag_activity(p_activity_id) THEN
        RAISE EXCEPTION 'Activity not found.' USING ERRCODE = 'P0002';
    END IF;
    RETURN jsonb_build_object(
        'activity_id', p_activity_id,
        'tags', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'block_id', t.block_id, 'skill_id', s.id, 'skill_name', s.name, 'area', s.area,
                'program_id', s.program_id
            ) ORDER BY t.block_id, lms.skill_area_order(s.area), lower(s.name))
            FROM lms.activity_skill_tags t
            JOIN lms.program_skills s ON s.id = t.skill_id AND s.status = 'active'
            WHERE t.activity_id = p_activity_id AND lms.can_read_skills(s.program_id)
        ), '[]'::jsonb),
        'frameworks', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'program_id', p.id, 'title', p.title,
                'skills', COALESCE((
                    SELECT jsonb_agg(jsonb_build_object('skill_id', s.id, 'name', s.name, 'area', s.area)
                                     ORDER BY lms.skill_area_order(s.area), lower(s.name))
                    FROM lms.program_skills s WHERE s.program_id = p.id AND s.status = 'active'
                ), '[]'::jsonb)
            ) ORDER BY p.title)
            FROM lms.programs p
            WHERE p.status <> 'archived' AND lms.can_read_skills(p.id)
              AND EXISTS (SELECT 1 FROM lms.program_skills s WHERE s.program_id = p.id AND s.status = 'active')
        ), '[]'::jsonb)
    );
END;
$$;

-- Replace the tags of one block ('' = the whole activity) within one program's framework.
CREATE OR REPLACE FUNCTION lms.set_activity_skill_tags(
    p_activity_id uuid, p_block_id text, p_program_id uuid, p_skill_ids uuid[]
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_block text := COALESCE(p_block_id, '');
BEGIN
    IF NOT lms.can_tag_activity(p_activity_id) THEN
        RAISE EXCEPTION 'Activity not found.' USING ERRCODE = 'P0002';
    END IF;
    IF NOT (lms.is_program_teacher(p_program_id) OR lms.is_verified_administrator()) THEN
        RAISE EXCEPTION 'Unauthorized: a teacher of this program or an administrator is required.'
            USING ERRCODE = '42501';
    END IF;
    IF cardinality(COALESCE(p_skill_ids, '{}')) > 8 THEN
        RAISE EXCEPTION 'Tag at most 8 skills on one part of an activity.' USING ERRCODE = 'P0001';
    END IF;
    IF v_block <> '' AND NOT EXISTS (
        SELECT 1 FROM lms.activities a
        WHERE a.id = p_activity_id
          AND (EXISTS (SELECT 1 FROM jsonb_array_elements(a.draft_blocks) b WHERE b->>'id' = v_block)
               OR EXISTS (SELECT 1 FROM lms.activity_versions v, jsonb_array_elements(v.blocks) b
                          WHERE v.activity_id = a.id AND b->>'id' = v_block))
    ) THEN
        RAISE EXCEPTION 'That part of the activity does not exist.' USING ERRCODE = 'P0001';
    END IF;
    IF EXISTS (
        SELECT 1 FROM unnest(COALESCE(p_skill_ids, '{}')) k(id)
        WHERE NOT EXISTS (SELECT 1 FROM lms.program_skills s
                          WHERE s.id = k.id AND s.program_id = p_program_id AND s.status = 'active')
    ) THEN
        RAISE EXCEPTION 'Only active skills from this program can be tagged.' USING ERRCODE = 'P0001';
    END IF;

    DELETE FROM lms.activity_skill_tags t
    USING lms.program_skills s
    WHERE t.activity_id = p_activity_id AND t.block_id = v_block
      AND s.id = t.skill_id AND s.program_id = p_program_id
      AND NOT (t.skill_id = ANY(COALESCE(p_skill_ids, '{}')));

    INSERT INTO lms.activity_skill_tags (activity_id, block_id, skill_id, tagged_by_account_id)
    SELECT p_activity_id, v_block, k.id, lms.current_active_account_id()
    FROM (SELECT DISTINCT unnest(COALESCE(p_skill_ids, '{}')) AS id) k
    ON CONFLICT DO NOTHING;
END;
$$;

-- ─── admin meeting view ─────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.record_skill_meeting(p_program_id uuid, p_held_on date, p_notes text)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_id uuid;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: administrator authority is required.' USING ERRCODE = '42501';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM lms.programs WHERE id = p_program_id) THEN
        RAISE EXCEPTION 'Program not found.' USING ERRCODE = 'P0002';
    END IF;
    IF p_held_on IS NULL OR p_held_on > current_date + 1 THEN
        RAISE EXCEPTION 'Record a meeting on or before today.' USING ERRCODE = 'P0001';
    END IF;
    INSERT INTO lms.skill_meetings (program_id, held_on, notes, recorded_by_account_id)
    VALUES (p_program_id, p_held_on, NULLIF(btrim(p_notes), ''), lms.current_active_account_id())
    RETURNING id INTO v_id;
    RETURN v_id;
END;
$$;

-- Everything the administrator needs for a program meeting with its teachers.
-- "Stuck" counts learners with an active enrolment in the program who, on work tagged with the
-- skill, have a latest review asking for a better version, or have checked a tagged question
-- wrong at least twice in the last 60 days without a correct check since. Counts only.
CREATE OR REPLACE FUNCTION lms.admin_skill_meeting_view(p_program_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_title text;
    v_since timestamptz;
    v_last date;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: administrator authority is required.' USING ERRCODE = '42501';
    END IF;
    SELECT title INTO v_title FROM lms.programs WHERE id = p_program_id;
    IF v_title IS NULL THEN
        RAISE EXCEPTION 'Program not found.' USING ERRCODE = 'P0002';
    END IF;
    SELECT max(held_on) INTO v_last FROM lms.skill_meetings WHERE program_id = p_program_id;
    v_since := COALESCE(v_last::timestamptz, now() - interval '30 days');

    RETURN jsonb_build_object(
        'program_id', p_program_id,
        'title', v_title,
        'last_meeting_on', v_last,
        'since', v_since,
        'skills', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'skill_id', s.id, 'area', s.area, 'name', s.name,
                'activity_count', (SELECT count(DISTINCT t.activity_id) FROM lms.activity_skill_tags t WHERE t.skill_id = s.id)
            ) ORDER BY lms.skill_area_order(s.area), lower(s.name))
            FROM lms.program_skills s WHERE s.program_id = p_program_id AND s.status = 'active'
        ), '[]'::jsonb),
        'classes', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'class_id', pc.id,
                'name', pc.name,
                'lead_teacher', lms.skill_actor_name(pc.lead_teacher_account_id),
                'assignment_count', (SELECT count(*) FROM lms.assignments a WHERE a.class_id = pc.id),
                'covered', COALESCE((
                    SELECT jsonb_agg(jsonb_build_object('skill_id', cov.skill_id, 'assignments', cov.n))
                    FROM (
                        SELECT t.skill_id, count(DISTINCT a.id) AS n
                        FROM lms.assignments a
                        JOIN lms.activity_versions v ON v.id = a.activity_version_id
                        JOIN lms.activity_skill_tags t ON t.activity_id = v.activity_id
                        JOIN lms.program_skills s ON s.id = t.skill_id
                                                 AND s.program_id = p_program_id AND s.status = 'active'
                        WHERE a.class_id = pc.id
                        GROUP BY t.skill_id
                    ) cov
                ), '[]'::jsonb)
            ) ORDER BY pc.name)
            FROM lms.program_classes pc
            WHERE pc.program_id = p_program_id AND pc.status IN ('planned', 'active')
        ), '[]'::jsonb),
        'pending', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'change_id', c.id, 'kind', c.kind, 'skill_name', s.name, 'payload', c.payload,
                'into_skill_name', (SELECT i.name FROM lms.program_skills i
                                    WHERE i.id = NULLIF(c.payload->>'into_skill_id', '')::uuid),
                'reason', c.reason, 'proposed_by', lms.skill_actor_name(c.proposed_by_account_id),
                'proposed_at', c.proposed_at
            ) ORDER BY c.proposed_at)
            FROM lms.skill_changes c LEFT JOIN lms.program_skills s ON s.id = c.skill_id
            WHERE c.program_id = p_program_id AND c.status = 'pending'
        ), '[]'::jsonb),
        'stuck', COALESCE((
            WITH learners AS (
                SELECT DISTINCT e.id AS enrolment_id, e.learner_profile_id
                FROM lms.enrolments e
                WHERE e.program_id = p_program_id AND e.status = 'active'
            ),
            revision AS (
                -- The latest attempt on a tagged assignment is one the teacher asked to improve.
                SELECT DISTINCT t.skill_id, latest.learner_profile_id
                FROM (
                    SELECT DISTINCT ON (sub.enrolment_id, sub.assignment_id)
                           sub.assignment_id, sub.status, l.learner_profile_id
                    FROM lms.submissions sub
                    JOIN learners l ON l.enrolment_id = sub.enrolment_id
                    ORDER BY sub.enrolment_id, sub.assignment_id, sub.attempt DESC
                ) latest
                JOIN lms.assignments a ON a.id = latest.assignment_id
                JOIN lms.activity_versions v ON v.id = a.activity_version_id
                JOIN lms.activity_skill_tags t ON t.activity_id = v.activity_id AND t.block_id = ''
                WHERE latest.status = 'revision_requested'
            ),
            checks AS (
                SELECT t.skill_id, ev.learner_profile_id,
                       count(*) FILTER (WHERE ev.correct IS false) AS wrong,
                       max(ev.occurred_at) FILTER (WHERE ev.correct IS true) AS last_right,
                       max(ev.occurred_at) FILTER (WHERE ev.correct IS false) AS last_wrong
                FROM lms.learning_events ev
                JOIN learners l ON l.learner_profile_id = ev.learner_profile_id
                JOIN lms.assignments a ON a.id = ev.assignment_id
                JOIN lms.activity_versions v ON v.id = a.activity_version_id
                JOIN lms.activity_skill_tags t ON t.activity_id = v.activity_id AND t.block_id = ev.block_id
                WHERE ev.event_type = 'answer_checked' AND ev.occurred_at > now() - interval '60 days'
                GROUP BY t.skill_id, ev.learner_profile_id
            ),
            stuck AS (
                SELECT skill_id, learner_profile_id FROM revision
                UNION
                SELECT skill_id, learner_profile_id FROM checks
                WHERE wrong >= 2 AND (last_right IS NULL OR last_right < last_wrong)
            )
            SELECT jsonb_agg(jsonb_build_object('skill_id', s.id, 'name', s.name, 'area', s.area,
                                                'learners', n.cnt) ORDER BY n.cnt DESC, s.name)
            FROM (SELECT lms.resolve_skill(skill_id) AS skill_id, count(DISTINCT learner_profile_id) AS cnt
                  FROM stuck GROUP BY 1) n
            JOIN lms.program_skills s ON s.id = n.skill_id AND s.program_id = p_program_id AND s.status = 'active'
        ), '[]'::jsonb),
        'new_content', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'teacher', lms.skill_actor_name(x.account_id),
                'activities', x.items, 'count', x.n
            ) ORDER BY x.n DESC)
            FROM (
                SELECT v.published_by_account_id AS account_id,
                       count(*) AS n,
                       jsonb_agg(jsonb_build_object(
                           'activity_id', v.activity_id, 'title', v.title, 'version', v.version,
                           'published_at', v.published_at,
                           'tagged', EXISTS (SELECT 1 FROM lms.activity_skill_tags t
                                             JOIN lms.program_skills s ON s.id = t.skill_id
                                             WHERE t.activity_id = v.activity_id AND s.program_id = p_program_id)
                       ) ORDER BY v.published_at DESC) AS items
                FROM lms.activity_versions v
                WHERE v.published_at >= v_since
                  AND v.published_by_account_id IS NOT NULL
                  AND EXISTS (
                      SELECT 1 FROM lms.account_role_assignments ra
                      WHERE ra.account_id = v.published_by_account_id AND ra.role = 'teacher'
                        AND ra.status = 'active' AND (ra.program_id IS NULL OR ra.program_id = p_program_id))
                  AND (EXISTS (SELECT 1 FROM lms.program_classes pc
                               WHERE pc.program_id = p_program_id
                                 AND pc.lead_teacher_account_id = v.published_by_account_id)
                       OR EXISTS (SELECT 1 FROM lms.account_role_assignments ra
                                  WHERE ra.account_id = v.published_by_account_id AND ra.role = 'teacher'
                                    AND ra.status = 'active' AND ra.program_id = p_program_id))
                GROUP BY v.published_by_account_id
            ) x
        ), '[]'::jsonb),
        'meetings', COALESCE((
            SELECT jsonb_agg(jsonb_build_object('meeting_id', m.id, 'held_on', m.held_on, 'notes', m.notes,
                                                'recorded_by', lms.skill_actor_name(m.recorded_by_account_id))
                             ORDER BY m.held_on DESC, m.created_at DESC)
            FROM (SELECT * FROM lms.skill_meetings WHERE program_id = p_program_id
                  ORDER BY held_on DESC, created_at DESC LIMIT 10) m
        ), '[]'::jsonb)
    );
END;
$$;

-- ─── grants ─────────────────────────────────────────────────────────────────

REVOKE ALL ON FUNCTION lms.skill_area_order(text), lms.is_program_teacher(uuid), lms.is_program_lead(uuid),
    lms.can_approve_skills(uuid), lms.can_read_skills(uuid), lms.resolve_skill(uuid),
    lms.skill_actor_name(uuid), lms.clean_skill_payload(uuid, uuid, jsonb, boolean),
    lms.apply_skill_change(uuid), lms.my_skill_programs(), lms.program_skill_framework(uuid),
    lms.propose_skill_change(uuid, text, uuid, jsonb, text), lms.decide_skill_change(uuid, text, text),
    lms.withdraw_skill_change(uuid), lms.can_tag_activity(uuid), lms.activity_skill_tags_view(uuid),
    lms.set_activity_skill_tags(uuid, text, uuid, uuid[]), lms.record_skill_meeting(uuid, date, text),
    lms.admin_skill_meeting_view(uuid)
    FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.my_skill_programs(), lms.program_skill_framework(uuid),
    lms.propose_skill_change(uuid, text, uuid, jsonb, text), lms.decide_skill_change(uuid, text, text),
    lms.withdraw_skill_change(uuid), lms.activity_skill_tags_view(uuid),
    lms.set_activity_skill_tags(uuid, text, uuid, uuid[]), lms.record_skill_meeting(uuid, date, text),
    lms.admin_skill_meeting_view(uuid), lms.resolve_skill(uuid)
    TO lms_portal;
