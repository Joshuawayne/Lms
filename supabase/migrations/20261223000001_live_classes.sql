-- Migration: live (online) class rooms for scheduled sessions
-- Created:  2026-12-23
--
-- LOCAL ONLY / PENDING. Depends on 20261222000001_activities_assignments_submissions.sql. Apply
-- only with the pending migrations before it, in order, after an explicit hosted-apply decision.
--
-- plan.md: BigBlueButton is the intended live-class service, but no server is configured yet.
-- This migration adds what a live class needs regardless of provider:
--   * A room per class session: the meeting link the lead teacher provides (Google Meet, Zoom or a
--     BigBlueButton room created by hand for now), optional notes, and status ready → open → ended
--     with an optional recording link.
--   * The register stays the source of truth for attendance; joining a room records nothing.
--   * A 'bigbluebutton' provider value is reserved for the future API adapter; the backend refuses
--     it until a server is configured.
--
-- Security: lms_api has no access. Only the class's lead teacher (or an administrator) can set,
-- open or end a room; links are https only.

BEGIN;

CREATE TYPE lms.live_room_provider AS ENUM ('external_link', 'bigbluebutton');
CREATE TYPE lms.live_room_status AS ENUM ('ready', 'open', 'ended');

CREATE TABLE lms.live_rooms (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id              UUID NOT NULL UNIQUE REFERENCES lms.class_sessions (id),
    provider                lms.live_room_provider NOT NULL DEFAULT 'external_link',
    join_url                TEXT NOT NULL CHECK (char_length(join_url) <= 500 AND join_url ~* '^https://'),
    notes                   TEXT CHECK (notes IS NULL OR char_length(notes) <= 500),
    status                  lms.live_room_status NOT NULL DEFAULT 'ready',
    opened_at               TIMESTAMPTZ,
    ended_at                TIMESTAMPTZ,
    recording_url           TEXT CHECK (recording_url IS NULL OR (char_length(recording_url) <= 500
                                        AND recording_url ~* '^https://')),
    created_by_account_id   UUID REFERENCES lms.accounts (id),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT live_rooms_status_consistency CHECK (
        (status = 'ready' AND opened_at IS NULL AND ended_at IS NULL)
        OR (status = 'open' AND opened_at IS NOT NULL AND ended_at IS NULL)
        OR (status = 'ended' AND ended_at IS NOT NULL)
    )
);

CREATE TRIGGER live_rooms_set_updated_at
    BEFORE UPDATE ON lms.live_rooms
    FOR EACH ROW EXECUTE FUNCTION lms.set_updated_at();

CREATE TABLE lms.live_room_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    room_id             UUID NOT NULL REFERENCES lms.live_rooms (id),
    event_type          TEXT NOT NULL CHECK (event_type IN ('set', 'opened', 'ended')),
    actor_account_id    UUID REFERENCES lms.accounts (id),
    detail              JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ─── workflows ──────────────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.assert_can_run_session(p_session_id uuid)
RETURNS lms.class_sessions
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_session lms.class_sessions%ROWTYPE;
BEGIN
    SELECT * INTO v_session FROM lms.class_sessions cs WHERE cs.id = p_session_id;
    IF NOT FOUND OR NOT lms.can_record_class_attendance(v_session.class_id) THEN
        RAISE EXCEPTION 'Unauthorized: only an administrator or this class''s lead teacher can do this.'
            USING ERRCODE = '42501';
    END IF;
    RETURN v_session;
END;
$$;

-- Create or replace the room link for a session (not once it has ended).
CREATE OR REPLACE FUNCTION lms.set_live_room(
    p_session_id uuid,
    p_provider lms.live_room_provider,
    p_join_url text,
    p_notes text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_session lms.class_sessions := lms.assert_can_run_session(p_session_id);
    v_room lms.live_rooms%ROWTYPE;
    v_id uuid;
BEGIN
    IF v_session.status = 'cancelled' THEN
        RAISE EXCEPTION 'The session was cancelled.' USING ERRCODE = '23514';
    END IF;
    SELECT * INTO v_room FROM lms.live_rooms r WHERE r.session_id = p_session_id FOR UPDATE;
    IF FOUND THEN
        IF v_room.status = 'ended' THEN
            RAISE EXCEPTION 'Live room conflict: this live class has already ended.' USING ERRCODE = 'P0001';
        END IF;
        UPDATE lms.live_rooms r
        SET provider = p_provider, join_url = btrim(p_join_url), notes = NULLIF(btrim(p_notes), '')
        WHERE r.id = v_room.id;
        v_id := v_room.id;
    ELSE
        INSERT INTO lms.live_rooms (session_id, provider, join_url, notes, created_by_account_id)
        VALUES (p_session_id, p_provider, btrim(p_join_url), NULLIF(btrim(p_notes), ''),
                lms.current_account_id())
        RETURNING id INTO v_id;
    END IF;
    INSERT INTO lms.live_room_events (room_id, event_type, actor_account_id, detail)
    VALUES (v_id, 'set', lms.current_account_id(), jsonb_build_object('provider', p_provider));
    RETURN v_id;
END;
$$;

CREATE OR REPLACE FUNCTION lms.open_live_room(p_session_id uuid)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_session lms.class_sessions := lms.assert_can_run_session(p_session_id);
    v_room lms.live_rooms%ROWTYPE;
BEGIN
    SELECT * INTO v_room FROM lms.live_rooms r WHERE r.session_id = p_session_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Add a meeting link before starting the live class.' USING ERRCODE = '23514';
    END IF;
    IF v_session.scheduled_on <> current_date THEN
        RAISE EXCEPTION 'A live class can only be started on the day of its session.' USING ERRCODE = '23514';
    END IF;
    IF v_room.status = 'open' THEN
        RETURN;
    END IF;
    IF v_room.status = 'ended' THEN
        RAISE EXCEPTION 'Live room conflict: this live class has already ended.' USING ERRCODE = 'P0001';
    END IF;
    UPDATE lms.live_rooms r SET status = 'open', opened_at = now() WHERE r.id = v_room.id;
    INSERT INTO lms.live_room_events (room_id, event_type, actor_account_id)
    VALUES (v_room.id, 'opened', lms.current_account_id());
END;
$$;

CREATE OR REPLACE FUNCTION lms.end_live_room(p_session_id uuid, p_recording_url text)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_session lms.class_sessions := lms.assert_can_run_session(p_session_id);
    v_room lms.live_rooms%ROWTYPE;
BEGIN
    SELECT * INTO v_room FROM lms.live_rooms r WHERE r.session_id = p_session_id FOR UPDATE;
    IF NOT FOUND OR v_room.status = 'ready' THEN
        RAISE EXCEPTION 'Start the live class before ending it.' USING ERRCODE = '23514';
    END IF;
    UPDATE lms.live_rooms r
    SET status = 'ended', ended_at = COALESCE(r.ended_at, now()),
        recording_url = COALESCE(NULLIF(btrim(p_recording_url), ''), r.recording_url)
    WHERE r.id = v_room.id;
    INSERT INTO lms.live_room_events (room_id, event_type, actor_account_id, detail)
    VALUES (v_room.id, 'ended', lms.current_account_id(),
            jsonb_build_object('recording', NULLIF(btrim(p_recording_url), '') IS NOT NULL));
    PERFORM v_session.id;
END;
$$;

-- Sessions in the caller's classes between two dates (or one session), with any live room.
CREATE OR REPLACE FUNCTION lms.teacher_live_classes(p_from date, p_to date, p_session_id uuid DEFAULT NULL)
RETURNS TABLE (
    session_id uuid,
    class_id uuid,
    class_name text,
    scheduled_on date,
    starts_at time,
    ends_at time,
    topic text,
    session_status lms.class_session_status,
    room_id uuid,
    provider lms.live_room_provider,
    join_url text,
    notes text,
    room_status lms.live_room_status,
    opened_at timestamptz,
    ended_at timestamptz,
    recording_url text
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT cs.id, pc.id, pc.name, cs.scheduled_on, cs.starts_at, cs.ends_at, cs.topic, cs.status,
           r.id, r.provider, r.join_url, r.notes, r.status, r.opened_at, r.ended_at, r.recording_url
    FROM lms.class_sessions cs
    JOIN lms.program_classes pc ON pc.id = cs.class_id
    LEFT JOIN lms.live_rooms r ON r.session_id = cs.id
    WHERE lms.is_class_lead_teacher(pc.id)
      AND cs.status <> 'cancelled'
      AND (
          (p_session_id IS NOT NULL AND cs.id = p_session_id)
          OR (p_session_id IS NULL AND cs.scheduled_on BETWEEN p_from AND p_to AND p_to - p_from <= 92)
      )
    ORDER BY cs.scheduled_on, cs.starts_at NULLS LAST, pc.name;
$$;

-- ─── grants ─────────────────────────────────────────────────────────────────

REVOKE ALL ON lms.live_rooms, lms.live_room_events FROM PUBLIC;
ALTER TABLE lms.live_rooms ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.live_room_events ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON FUNCTION lms.assert_can_run_session(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.set_live_room(uuid, lms.live_room_provider, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.open_live_room(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.end_live_room(uuid, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.teacher_live_classes(date, date, uuid) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.set_live_room(uuid, lms.live_room_provider, text, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.open_live_room(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.end_live_room(uuid, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.teacher_live_classes(date, date, uuid) TO lms_portal;

COMMIT;
