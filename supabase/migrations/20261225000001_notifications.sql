-- Migration: notifications — outbox, in-app inbox, email delivery webhooks
-- Created:  2026-12-25
--
-- LOCAL ONLY / PENDING. Depends on 20261224000001_parent_portal.sql. Apply only with the pending
-- migrations before it, in order, after an explicit hosted-apply decision.
--
-- Decisions (2026-12-17):
--   * Channels: email and an in-app inbox. One row in lms.notifications is one message to one
--     person; it shows in the inbox when it has an account, and is emailed when it has an address.
--   * Outbox: rows are written in the same transaction as the event (by triggers, or by the
--     invitation call), so a message is never lost or sent for something that rolled back. A
--     backend worker claims due rows (FOR UPDATE SKIP LOCKED), sends them and records the result,
--     retrying with backoff.
--   * Events: parent invitation link; application received / offered / not offered; records open
--     (relationship verified with record access); live class started (teacher opened the room).
--   * Secrets (the invitation link) are encrypted by the backend before they reach the database,
--     and wiped as soon as the email is sent, fails for good, or the invitation is replaced/used.
--   * Webhooks: signed delivery reports from the email provider (delivered / bounced /
--     complained). A bounce or complaint suppresses further email to that address. Each provider
--     event is recorded once (idempotent on its id).
--   * Preferences: each account may switch email off per category (applications, live classes).
--     Account messages (invitations) always send. The inbox always receives.
--   * Worker and webhook functions are executed by the backend over the lms_portal connection
--     without a user session; they are not reachable from the browser.

BEGIN;

CREATE TABLE lms.notifications (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type              TEXT NOT NULL CHECK (event_type IN (
                                'guardian_invitation', 'application_received', 'application_offered',
                                'application_not_offered', 'records_open', 'live_class_started')),
    category                TEXT NOT NULL CHECK (category IN ('account', 'applications', 'live_classes')),
    dedupe_key              TEXT NOT NULL UNIQUE CHECK (char_length(dedupe_key) <= 200),
    recipient_account_id    UUID REFERENCES lms.accounts (id) ON DELETE CASCADE,
    recipient_email         TEXT CHECK (recipient_email IS NULL OR char_length(recipient_email) <= 254),
    recipient_name          TEXT CHECK (recipient_name IS NULL OR char_length(recipient_name) <= 200),
    params                  JSONB NOT NULL DEFAULT '{}'::jsonb,
    secret_params           BYTEA,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    read_at                 TIMESTAMPTZ,
    email_status            TEXT CHECK (email_status IN (
                                'pending', 'sending', 'sent', 'delivered', 'bounced', 'complained',
                                'failed', 'suppressed', 'skipped', 'cancelled')),
    email_attempts          INTEGER NOT NULL DEFAULT 0 CHECK (email_attempts >= 0),
    next_attempt_at         TIMESTAMPTZ,
    locked_until            TIMESTAMPTZ,
    provider_message_id     TEXT UNIQUE,
    last_error              TEXT CHECK (last_error IS NULL OR char_length(last_error) <= 500),
    sent_at                 TIMESTAMPTZ,
    delivered_at            TIMESTAMPTZ,
    CONSTRAINT notifications_has_recipient CHECK (
        recipient_account_id IS NOT NULL OR recipient_email IS NOT NULL),
    CONSTRAINT notifications_email_status_needs_address CHECK (
        (email_status IS NULL) = (recipient_email IS NULL))
);

CREATE INDEX notifications_inbox_idx ON lms.notifications (recipient_account_id, created_at DESC)
    WHERE recipient_account_id IS NOT NULL;
CREATE INDEX notifications_due_idx ON lms.notifications (next_attempt_at)
    WHERE email_status IN ('pending', 'sending');

CREATE TABLE lms.email_suppressions (
    email           TEXT PRIMARY KEY CHECK (email = lower(btrim(email))),
    reason          TEXT NOT NULL CHECK (reason IN ('bounced', 'complained', 'manual')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE lms.notification_preferences (
    account_id      UUID NOT NULL REFERENCES lms.accounts (id) ON DELETE CASCADE,
    category        TEXT NOT NULL CHECK (category IN ('applications', 'live_classes')),
    email_enabled   BOOLEAN NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (account_id, category)
);

CREATE TABLE lms.email_delivery_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    provider            TEXT NOT NULL CHECK (provider IN ('resend')),
    provider_event_id   TEXT NOT NULL CHECK (char_length(provider_event_id) <= 200),
    provider_message_id TEXT CHECK (provider_message_id IS NULL OR char_length(provider_message_id) <= 200),
    event_type          TEXT NOT NULL CHECK (char_length(event_type) <= 60),
    occurred_at         TIMESTAMPTZ,
    received_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    notification_id     UUID REFERENCES lms.notifications (id) ON DELETE SET NULL,
    UNIQUE (provider, provider_event_id)
);

REVOKE ALL ON lms.notifications, lms.email_suppressions, lms.notification_preferences,
    lms.email_delivery_events FROM PUBLIC;
ALTER TABLE lms.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.email_suppressions ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.notification_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.email_delivery_events ENABLE ROW LEVEL SECURITY;

-- ─── enqueue (internal) ─────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.enqueue_notification(
    p_event_type text,
    p_category text,
    p_dedupe_key text,
    p_account_id uuid,
    p_email text,
    p_name text,
    p_params jsonb,
    p_secret bytea DEFAULT NULL
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_email text := NULLIF(lower(btrim(p_email)), '');
    v_id uuid;
BEGIN
    IF p_account_id IS NULL AND v_email IS NULL THEN
        RETURN NULL;
    END IF;
    INSERT INTO lms.notifications (event_type, category, dedupe_key, recipient_account_id,
                                   recipient_email, recipient_name, params, secret_params,
                                   email_status, next_attempt_at)
    VALUES (p_event_type, p_category, p_dedupe_key, p_account_id, v_email,
            NULLIF(btrim(p_name), ''), COALESCE(p_params, '{}'::jsonb), p_secret,
            CASE WHEN v_email IS NULL THEN NULL ELSE 'pending' END,
            CASE WHEN v_email IS NULL THEN NULL ELSE now() END)
    ON CONFLICT (dedupe_key) DO NOTHING
    RETURNING id INTO v_id;
    RETURN v_id;
END;
$$;

-- ─── event: parent invitation (called by the backend with the encrypted link) ─

CREATE OR REPLACE FUNCTION lms.queue_guardian_invitation_email(
    p_invitation_id uuid,
    p_encrypted_link bytea
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_inv lms.guardian_invitations%ROWTYPE;
    v_g lms.guardian_profiles%ROWTYPE;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;
    SELECT * INTO v_inv FROM lms.guardian_invitations gi WHERE gi.id = p_invitation_id;
    IF NOT FOUND OR v_inv.accepted_at IS NOT NULL OR v_inv.revoked_at IS NOT NULL THEN
        RAISE EXCEPTION 'Invitation not found.' USING ERRCODE = 'P0002';
    END IF;
    IF p_encrypted_link IS NULL OR octet_length(p_encrypted_link) < 16 THEN
        RAISE EXCEPTION 'An encrypted invitation link is required.' USING ERRCODE = '23514';
    END IF;
    SELECT * INTO v_g FROM lms.guardian_profiles g WHERE g.id = v_inv.guardian_profile_id;
    RETURN lms.enqueue_notification(
        'guardian_invitation', 'account', 'invite:' || v_inv.id, NULL, v_inv.email,
        v_g.first_name,
        jsonb_build_object(
            'guardian_first_name', v_g.first_name,
            'expires_at', v_inv.expires_at,
            'children', ARRAY(
                SELECT COALESCE(lp.preferred_name, lp.first_name)
                FROM lms.guardian_learner_links l
                JOIN lms.learner_profiles lp ON lp.id = l.learner_profile_id
                WHERE l.guardian_profile_id = v_g.id AND l.status = 'verified' AND l.can_access_records
                ORDER BY lp.first_name)),
        p_encrypted_link);
END;
$$;

-- A replaced or used invitation must never be emailed later; wipe its link either way.
CREATE OR REPLACE FUNCTION lms.trg_invitation_closed()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF (NEW.revoked_at IS NOT NULL AND OLD.revoked_at IS NULL)
       OR (NEW.accepted_at IS NOT NULL AND OLD.accepted_at IS NULL) THEN
        UPDATE lms.notifications n
        SET secret_params = NULL,
            -- Not yet sent: replaced, or the parent already used the link (shared another way).
            email_status = CASE WHEN n.email_status IN ('pending', 'sending')
                                THEN 'cancelled' ELSE n.email_status END,
            next_attempt_at = NULL
        WHERE n.dedupe_key = 'invite:' || NEW.id;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER guardian_invitations_closed
    AFTER UPDATE OF revoked_at, accepted_at ON lms.guardian_invitations
    FOR EACH ROW EXECUTE FUNCTION lms.trg_invitation_closed();

-- When a guardian's portal account is attached, earlier email-only messages to that address
-- (their application journey) join the new inbox. Invitations stay out of the inbox.
CREATE OR REPLACE FUNCTION lms.trg_guardian_account_attached()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF NEW.account_id IS NOT NULL AND OLD.account_id IS NULL THEN
        UPDATE lms.notifications n
        SET recipient_account_id = NEW.account_id, read_at = COALESCE(n.read_at, now())
        WHERE n.recipient_account_id IS NULL
          AND n.recipient_email = lower(btrim(NEW.email))
          AND n.event_type <> 'guardian_invitation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER guardian_profiles_account_attached
    AFTER UPDATE OF account_id ON lms.guardian_profiles
    FOR EACH ROW EXECUTE FUNCTION lms.trg_guardian_account_attached();

-- ─── events: application received / offered / not offered ───────────────────

CREATE OR REPLACE FUNCTION lms.trg_application_notifications()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_event text;
    v_program text;
    v_account uuid;
    v_first text := split_part(btrim(NEW.guardian_name), ' ', 1);
BEGIN
    IF TG_OP = 'INSERT' THEN
        v_event := 'application_received';
    ELSIF NEW.status IS DISTINCT FROM OLD.status AND NEW.status = 'approved' THEN
        v_event := 'application_offered';
    ELSIF NEW.status IS DISTINCT FROM OLD.status AND NEW.status = 'rejected' THEN
        v_event := 'application_not_offered';
    ELSE
        RETURN NEW;
    END IF;

    SELECT p.title INTO v_program FROM lms.programs p WHERE p.id = NEW.program_id;
    SELECT g.account_id INTO v_account
    FROM lms.guardian_profiles g
    WHERE g.account_id IS NOT NULL
      AND (g.id = NEW.matched_guardian_profile_id
           OR (NEW.matched_guardian_profile_id IS NULL
               AND lower(btrim(g.email)) = lower(btrim(NEW.guardian_email))))
    LIMIT 1;

    PERFORM lms.enqueue_notification(
        v_event, 'applications', 'app:' || NEW.id || ':' || v_event, v_account,
        NEW.guardian_email, NEW.guardian_name,
        jsonb_build_object('guardian_first_name', v_first,
                           'learner_first_name', split_part(btrim(NEW.learner_name), ' ', 1),
                           'program_title', v_program,
                           'reference', NEW.reference));
    RETURN NEW;
END;
$$;

CREATE TRIGGER enrolment_applications_notify_insert
    AFTER INSERT ON lms.enrolment_applications
    FOR EACH ROW EXECUTE FUNCTION lms.trg_application_notifications();
CREATE TRIGGER enrolment_applications_notify_status
    AFTER UPDATE OF status ON lms.enrolment_applications
    FOR EACH ROW EXECUTE FUNCTION lms.trg_application_notifications();

-- ─── event: records open (relationship verified with record access) ─────────

CREATE OR REPLACE FUNCTION lms.trg_link_records_open()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_g lms.guardian_profiles%ROWTYPE;
    v_child text;
BEGIN
    IF NOT (NEW.status = 'verified' AND NEW.can_access_records) THEN
        RETURN NEW;
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.status = 'verified' AND OLD.can_access_records THEN
        RETURN NEW;
    END IF;
    SELECT * INTO v_g FROM lms.guardian_profiles g WHERE g.id = NEW.guardian_profile_id;
    SELECT COALESCE(lp.preferred_name, lp.first_name) INTO v_child
    FROM lms.learner_profiles lp WHERE lp.id = NEW.learner_profile_id;
    PERFORM lms.enqueue_notification(
        'records_open', 'applications', 'link:' || NEW.id || ':records_open:' || COALESCE(NEW.verified_at::text, ''),
        v_g.account_id, v_g.email, v_g.first_name,
        jsonb_build_object('guardian_first_name', v_g.first_name,
                           'learner_first_name', v_child,
                           'learner_id', NEW.learner_profile_id,
                           'has_account', v_g.account_id IS NOT NULL));
    RETURN NEW;
END;
$$;

CREATE TRIGGER guardian_learner_links_records_open
    AFTER INSERT OR UPDATE OF status, can_access_records ON lms.guardian_learner_links
    FOR EACH ROW EXECUTE FUNCTION lms.trg_link_records_open();

-- ─── event: live class started ──────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.trg_live_room_opened()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_session lms.class_sessions%ROWTYPE;
    v_class text;
    r record;
BEGIN
    IF NOT (NEW.status = 'open' AND OLD.status IS DISTINCT FROM 'open') THEN
        RETURN NEW;
    END IF;
    SELECT * INTO v_session FROM lms.class_sessions cs WHERE cs.id = NEW.session_id;
    SELECT pc.name INTO v_class FROM lms.program_classes pc WHERE pc.id = v_session.class_id;

    -- Verified guardians with record access and a portal account, plus learners with their own.
    FOR r IN
        SELECT DISTINCT a.id AS account_id, a.email, COALESCE(a.display_name, g.first_name) AS name,
               COALESCE(lp.preferred_name, lp.first_name) AS child, lp.id AS learner_id, false AS is_learner
        FROM lms.enrolments e
        JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
        JOIN lms.guardian_learner_links l ON l.learner_profile_id = lp.id
             AND l.status = 'verified' AND l.can_access_records
        JOIN lms.guardian_profiles g ON g.id = l.guardian_profile_id
        JOIN lms.accounts a ON a.id = g.account_id AND a.status = 'active'
        WHERE e.class_id = v_session.class_id AND e.status = 'active'
        UNION
        SELECT a.id, a.email, COALESCE(a.display_name, lp.first_name),
               COALESCE(lp.preferred_name, lp.first_name), lp.id, true
        FROM lms.enrolments e
        JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
        JOIN lms.accounts a ON a.id = lp.account_id AND a.status = 'active'
        WHERE e.class_id = v_session.class_id AND e.status = 'active'
    LOOP
        PERFORM lms.enqueue_notification(
            'live_class_started', 'live_classes',
            'live:' || NEW.id || ':' || NEW.opened_at::text || ':' || r.account_id || ':' || r.learner_id,
            r.account_id, r.email, r.name,
            jsonb_build_object('class_name', v_class,
                               'topic', v_session.topic,
                               'learner_first_name', r.child,
                               'learner_id', r.learner_id,
                               'for_learner', r.is_learner,
                               'join_url', NEW.join_url,
                               'starts_at', v_session.starts_at,
                               'ends_at', v_session.ends_at));
    END LOOP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER live_rooms_opened_notify
    AFTER UPDATE OF status ON lms.live_rooms
    FOR EACH ROW EXECUTE FUNCTION lms.trg_live_room_opened();

-- ─── worker (backend, no session) ───────────────────────────────────────────

-- Claim due emails. Suppressed addresses and switched-off categories are settled here and not
-- returned. Rows stuck in 'sending' past their lease (a crashed worker) are claimed again.
CREATE OR REPLACE FUNCTION lms.claim_notification_emails(p_limit integer, p_lease_seconds integer)
RETURNS TABLE (
    id uuid,
    event_type text,
    recipient_email text,
    recipient_name text,
    params jsonb,
    secret_params bytea,
    attempts integer
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    UPDATE lms.notifications n
    SET email_status = 'suppressed', next_attempt_at = NULL, secret_params = NULL
    WHERE n.email_status = 'pending'
      AND EXISTS (SELECT 1 FROM lms.email_suppressions s WHERE s.email = n.recipient_email);

    UPDATE lms.notifications n
    SET email_status = 'skipped', next_attempt_at = NULL, secret_params = NULL
    WHERE n.email_status = 'pending' AND n.category <> 'account'
      AND EXISTS (SELECT 1 FROM lms.notification_preferences p
                  WHERE p.account_id = n.recipient_account_id
                    AND p.category = n.category AND NOT p.email_enabled);

    RETURN QUERY
    WITH due AS (
        SELECT n.id FROM lms.notifications n
        WHERE (n.email_status = 'pending' AND n.next_attempt_at <= now())
           OR (n.email_status = 'sending' AND n.locked_until < now())
        ORDER BY n.next_attempt_at NULLS FIRST
        LIMIT GREATEST(1, LEAST(COALESCE(p_limit, 20), 100))
        FOR UPDATE SKIP LOCKED
    )
    UPDATE lms.notifications n
    SET email_status = 'sending',
        email_attempts = n.email_attempts + 1,
        locked_until = now() + make_interval(secs => GREATEST(30, COALESCE(p_lease_seconds, 120)))
    FROM due
    WHERE n.id = due.id
    RETURNING n.id, n.event_type, n.recipient_email, n.recipient_name, n.params, n.secret_params,
              n.email_attempts;
END;
$$;

CREATE OR REPLACE FUNCTION lms.mark_notification_sent(p_id uuid, p_provider_message_id text)
RETURNS void
LANGUAGE sql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    UPDATE lms.notifications
    SET email_status = 'sent', sent_at = now(), provider_message_id = NULLIF(p_provider_message_id, ''),
        secret_params = NULL, locked_until = NULL, next_attempt_at = NULL, last_error = NULL
    WHERE id = p_id AND email_status = 'sending';
$$;

-- p_retry_at NULL means give up.
CREATE OR REPLACE FUNCTION lms.mark_notification_failed(p_id uuid, p_error text, p_retry_at timestamptz)
RETURNS void
LANGUAGE sql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    UPDATE lms.notifications
    SET email_status = CASE WHEN p_retry_at IS NULL THEN 'failed' ELSE 'pending' END,
        next_attempt_at = p_retry_at,
        locked_until = NULL,
        last_error = left(p_error, 500),
        secret_params = CASE WHEN p_retry_at IS NULL THEN NULL ELSE secret_params END
    WHERE id = p_id AND email_status = 'sending';
$$;

-- ─── webhook (backend, no session) ──────────────────────────────────────────

-- Returns false when the provider event was already recorded (a retried webhook).
CREATE OR REPLACE FUNCTION lms.record_email_delivery_event(
    p_provider text,
    p_provider_event_id text,
    p_provider_message_id text,
    p_event_type text,
    p_occurred_at timestamptz
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_n lms.notifications%ROWTYPE;
    v_event uuid;
BEGIN
    SELECT * INTO v_n FROM lms.notifications n
    WHERE n.provider_message_id = p_provider_message_id FOR UPDATE;

    INSERT INTO lms.email_delivery_events (provider, provider_event_id, provider_message_id,
                                           event_type, occurred_at, notification_id)
    VALUES (p_provider, p_provider_event_id, p_provider_message_id, p_event_type, p_occurred_at, v_n.id)
    ON CONFLICT (provider, provider_event_id) DO NOTHING
    RETURNING id INTO v_event;
    IF v_event IS NULL THEN
        RETURN false;
    END IF;
    IF v_n.id IS NULL THEN
        RETURN true;
    END IF;

    IF p_event_type = 'delivered' AND v_n.email_status = 'sent' THEN
        UPDATE lms.notifications SET email_status = 'delivered', delivered_at = COALESCE(p_occurred_at, now())
        WHERE id = v_n.id;
    ELSIF p_event_type IN ('bounced', 'complained') THEN
        UPDATE lms.notifications SET email_status = p_event_type WHERE id = v_n.id;
        INSERT INTO lms.email_suppressions (email, reason)
        VALUES (v_n.recipient_email, p_event_type)
        ON CONFLICT (email) DO NOTHING;
    END IF;
    RETURN true;
END;
$$;

-- ─── inbox and preferences (signed-in user) ─────────────────────────────────

CREATE OR REPLACE FUNCTION lms.my_notifications(p_limit integer, p_before timestamptz)
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT jsonb_build_object(
        'unread', (SELECT count(*) FROM lms.notifications n
                   WHERE n.recipient_account_id = lms.current_active_account_id() AND n.read_at IS NULL),
        'items', COALESCE((
            SELECT jsonb_agg(jsonb_build_object(
                'id', x.id, 'event_type', x.event_type, 'category', x.category,
                'params', x.params, 'created_at', x.created_at, 'read_at', x.read_at)
                ORDER BY x.created_at DESC)
            FROM (
                SELECT * FROM lms.notifications n
                WHERE n.recipient_account_id = lms.current_active_account_id()
                  AND (p_before IS NULL OR n.created_at < p_before)
                ORDER BY n.created_at DESC
                LIMIT GREATEST(1, LEAST(COALESCE(p_limit, 20), 100))
            ) x
        ), '[]'::jsonb));
$$;

CREATE OR REPLACE FUNCTION lms.mark_my_notifications_read(p_ids uuid[])
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_count integer;
BEGIN
    IF lms.current_active_account_id() IS NULL THEN
        RAISE EXCEPTION 'Unauthorized.' USING ERRCODE = '42501';
    END IF;
    UPDATE lms.notifications n SET read_at = now()
    WHERE n.recipient_account_id = lms.current_active_account_id()
      AND n.read_at IS NULL
      AND (p_ids IS NULL OR n.id = ANY (p_ids));
    GET DIAGNOSTICS v_count = ROW_COUNT;
    RETURN v_count;
END;
$$;

CREATE OR REPLACE FUNCTION lms.my_notification_preferences()
RETURNS TABLE (category text, email_enabled boolean)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT c.category, COALESCE(p.email_enabled, true)
    FROM (VALUES ('applications'), ('live_classes')) AS c(category)
    LEFT JOIN lms.notification_preferences p
           ON p.account_id = lms.current_active_account_id() AND p.category = c.category
    WHERE lms.current_active_account_id() IS NOT NULL
    ORDER BY c.category;
$$;

CREATE OR REPLACE FUNCTION lms.set_my_notification_preference(p_category text, p_email_enabled boolean)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF lms.current_active_account_id() IS NULL THEN
        RAISE EXCEPTION 'Unauthorized.' USING ERRCODE = '42501';
    END IF;
    IF p_category NOT IN ('applications', 'live_classes') THEN
        RAISE EXCEPTION 'Unknown notification category.' USING ERRCODE = '23514';
    END IF;
    INSERT INTO lms.notification_preferences (account_id, category, email_enabled)
    VALUES (lms.current_active_account_id(), p_category, p_email_enabled)
    ON CONFLICT (account_id, category)
    DO UPDATE SET email_enabled = EXCLUDED.email_enabled, updated_at = now();
END;
$$;

-- ─── administrator: delivery log ────────────────────────────────────────────

CREATE OR REPLACE FUNCTION lms.admin_email_deliveries(p_status text, p_limit integer)
RETURNS TABLE (
    id uuid,
    event_type text,
    recipient_email text,
    email_status text,
    email_attempts integer,
    last_error text,
    created_at timestamptz,
    sent_at timestamptz,
    delivered_at timestamptz,
    suppressed boolean
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;
    RETURN QUERY
    SELECT n.id, n.event_type, n.recipient_email, n.email_status, n.email_attempts, n.last_error,
           n.created_at, n.sent_at, n.delivered_at,
           EXISTS (SELECT 1 FROM lms.email_suppressions s WHERE s.email = n.recipient_email)
    FROM lms.notifications n
    WHERE n.recipient_email IS NOT NULL
      AND (p_status IS NULL OR n.email_status = p_status)
    ORDER BY n.created_at DESC
    LIMIT GREATEST(1, LEAST(COALESCE(p_limit, 50), 200));
END;
$$;

-- Send a failed email again (not for invitations, whose link has been wiped).
CREATE OR REPLACE FUNCTION lms.admin_retry_email(p_id uuid)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_n lms.notifications%ROWTYPE;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;
    SELECT * INTO v_n FROM lms.notifications n WHERE n.id = p_id FOR UPDATE;
    IF NOT FOUND OR v_n.recipient_email IS NULL THEN
        RAISE EXCEPTION 'Email not found.' USING ERRCODE = 'P0002';
    END IF;
    IF v_n.email_status <> 'failed' THEN
        RAISE EXCEPTION 'Email conflict: only failed emails can be sent again.' USING ERRCODE = 'P0001';
    END IF;
    IF v_n.event_type = 'guardian_invitation' THEN
        RAISE EXCEPTION 'Create a new invitation link instead; the old link is no longer stored.'
            USING ERRCODE = '23514';
    END IF;
    UPDATE lms.notifications
    SET email_status = 'pending', next_attempt_at = now(), email_attempts = 0, last_error = NULL
    WHERE id = p_id;
END;
$$;

-- ─── grants ─────────────────────────────────────────────────────────────────

REVOKE ALL ON FUNCTION lms.enqueue_notification(text, text, text, uuid, text, text, jsonb, bytea) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.queue_guardian_invitation_email(uuid, bytea) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.trg_invitation_closed() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.trg_guardian_account_attached() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.trg_application_notifications() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.trg_link_records_open() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.trg_live_room_opened() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.claim_notification_emails(integer, integer) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.mark_notification_sent(uuid, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.mark_notification_failed(uuid, text, timestamptz) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.record_email_delivery_event(text, text, text, text, timestamptz) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.my_notifications(integer, timestamptz) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.mark_my_notifications_read(uuid[]) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.my_notification_preferences() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.set_my_notification_preference(text, boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.admin_email_deliveries(text, integer) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.admin_retry_email(uuid) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lms.queue_guardian_invitation_email(uuid, bytea) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.claim_notification_emails(integer, integer) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.mark_notification_sent(uuid, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.mark_notification_failed(uuid, text, timestamptz) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.record_email_delivery_event(text, text, text, text, timestamptz) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.my_notifications(integer, timestamptz) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.mark_my_notifications_read(uuid[]) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.my_notification_preferences() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.set_my_notification_preference(text, boolean) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.admin_email_deliveries(text, integer) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.admin_retry_email(uuid) TO lms_portal;

COMMIT;
