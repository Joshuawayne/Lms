-- Migration: family foundation, guardian authority, versioned documents, and consent
-- Created:  2026-11-06
--
-- Establishes the core family identity, guardian authority, and consent architecture:
--   * lms.guardian_profiles: Permanent guardian identity and authoritative contact details.
--   * lms.learner_profiles: Permanent learner identity records (7-18 admission, valid beyond 18),
--     with support needs notes and strictly protected 1:1 account mapping.
--   * lms.guardian_learner_links: Multi-child / multi-guardian relationships with individual
--     authority scope, verification status, and distinction between childhood vs adult authorization.
--   * lms.guardian_authority_checks: Immutable audit log of administrative relationship verification.
--   * Explicit admissions linking: Extends lms.enrolment_applications with nullable matched profile
--     foreign keys, preserving historical submission data.
--   * lms.legal_documents & lms.legal_document_versions: Versioned, immutable document content
--     with canonical SHA-256 verification and permanent publication immutability enforcement.
--   * lms.consent_purposes: Defined processing and participation purposes (all default_opt_in = false),
--     bound to corresponding legal documents and protected by semantic immutability.
--   * lms.document_acceptances: Records document acknowledgements with server-owned timestamps and
--     strict request-key scoping for anonymous application submissions.
--   * lms.guardian_consents & lms.consent_events: Child-specific consent decisions, withdrawals,
--     and atomic trigger-guaranteed audit history.
--   * Row-Level Security & Grants: Zero read access for lms_api; column-restricted updates for
--     lms_portal, strictly preventing modification of administrative fields.

BEGIN;

-- ─── enum types ─────────────────────────────────────────────────────────────

CREATE TYPE lms.guardian_authority_status AS ENUM (
    'pending_verification',
    'verified',
    'suspended',
    'revoked'
);

CREATE TYPE lms.guardian_authority_scope AS ENUM (
    'full_legal_guardian',
    'primary_caregiver',
    'emergency_only',
    'adult_learner_authorized'
);

CREATE TYPE lms.authority_check_decision AS ENUM (
    'verified',
    'rejected',
    'suspended',
    'revoked',
    'modified'
);

CREATE TYPE lms.legal_document_type AS ENUM (
    'terms_of_service',
    'privacy_notice',
    'learner_enrolment_declaration',
    'promotional_photography_consent',
    'medical_authorization'
);

CREATE TYPE lms.consent_category AS ENUM (
    'core_program_participation',
    'terms_and_conditions',
    'privacy_notice',
    'emergency_medical_treatment',
    'promotional_photography_and_media',
    'learning_analytics_and_feedback'
);

CREATE TYPE lms.consent_decision_status AS ENUM (
    'granted',
    'denied',
    'withdrawn'
);

CREATE TYPE lms.consent_event_type AS ENUM (
    'consent_granted',
    'consent_denied',
    'consent_withdrawn',
    'profile_linked'
);

-- ─── guardian profiles ───────────────────────────────────────────────────────
-- Holds authoritative, ongoing guardian identity and verified contact details.
-- Distinct from historical application snapshots (enrolment_applications.guardian_*).

CREATE TABLE lms.guardian_profiles (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id              UUID REFERENCES lms.accounts (id) ON DELETE SET NULL,
    first_name              TEXT NOT NULL
                                CHECK (char_length(btrim(first_name)) BETWEEN 1 AND 100),
    last_name               TEXT NOT NULL
                                CHECK (char_length(btrim(last_name)) BETWEEN 1 AND 100),
    email                   TEXT NOT NULL
                                CHECK (char_length(btrim(email)) BETWEEN 5 AND 254),
    phone                   TEXT
                                CHECK (phone IS NULL
                                       OR char_length(btrim(phone)) BETWEEN 5 AND 30),
    alternative_phone       TEXT
                                CHECK (alternative_phone IS NULL
                                       OR char_length(btrim(alternative_phone)) BETWEEN 5 AND 30),
    preferred_contact_channel TEXT NOT NULL DEFAULT 'email'
                                CHECK (preferred_contact_channel IN ('email', 'phone', 'whatsapp', 'sms')),
    identity_verified       BOOLEAN NOT NULL DEFAULT false,
    identity_verified_at    TIMESTAMPTZ,
    verified_by_account_id  UUID REFERENCES lms.accounts (id) ON DELETE SET NULL,
    notes                   TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT guardian_profiles_account_unique UNIQUE (account_id),
    CONSTRAINT guardian_profiles_identity_verification_consistency CHECK (
        (identity_verified = false AND identity_verified_at IS NULL AND verified_by_account_id IS NULL)
        OR (identity_verified = true AND identity_verified_at IS NOT NULL AND verified_by_account_id IS NOT NULL)
    )
);

CREATE INDEX guardian_profiles_account_idx ON lms.guardian_profiles (account_id) WHERE account_id IS NOT NULL;
CREATE INDEX guardian_profiles_email_idx ON lms.guardian_profiles (email);

CREATE TRIGGER guardian_profiles_set_updated_at
    BEFORE UPDATE ON lms.guardian_profiles
    FOR EACH ROW
    EXECUTE FUNCTION lms.set_updated_at();

-- ─── learner profiles ───────────────────────────────────────────────────────
-- Permanent learner identity records. Accommodates current 7-18 age admission policy,
-- while remaining fully valid beyond age 18. Decoupled from portal account logins.

CREATE TABLE lms.learner_profiles (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id              UUID REFERENCES lms.accounts (id) ON DELETE SET NULL,
    first_name              TEXT NOT NULL
                                CHECK (char_length(btrim(first_name)) BETWEEN 1 AND 100),
    last_name               TEXT NOT NULL
                                CHECK (char_length(btrim(last_name)) BETWEEN 1 AND 100),
    preferred_name          TEXT
                                CHECK (preferred_name IS NULL
                                       OR char_length(btrim(preferred_name)) BETWEEN 1 AND 100),
    date_of_birth           DATE
                                CHECK (date_of_birth IS NULL
                                       OR (date_of_birth > '1900-01-01' AND date_of_birth <= CURRENT_DATE)),
    gender                  TEXT
                                CHECK (gender IS NULL OR gender IN ('female', 'male', 'non_binary', 'prefer_not_to_say')),
    emergency_contact_notes TEXT,
    support_needs_notes     TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT learner_profiles_account_unique UNIQUE (account_id)
);

CREATE INDEX learner_profiles_account_idx ON lms.learner_profiles (account_id) WHERE account_id IS NOT NULL;

CREATE TRIGGER learner_profiles_set_updated_at
    BEFORE UPDATE ON lms.learner_profiles
    FOR EACH ROW
    EXECUTE FUNCTION lms.set_updated_at();

-- ─── guardian-learner links ────────────────────────────────────────────────
-- Multi-child / multi-guardian relationships with individual authority scope,
-- verification status, and distinction between childhood vs adult authorization.

CREATE TABLE lms.guardian_learner_links (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guardian_profile_id     UUID NOT NULL REFERENCES lms.guardian_profiles (id) ON DELETE RESTRICT,
    learner_profile_id      UUID NOT NULL REFERENCES lms.learner_profiles (id) ON DELETE RESTRICT,
    relationship            lms.guardian_relationship NOT NULL,
    authority_scope         lms.guardian_authority_scope NOT NULL DEFAULT 'full_legal_guardian',
    status                  lms.guardian_authority_status NOT NULL DEFAULT 'pending_verification',
    is_primary_contact      BOOLEAN NOT NULL DEFAULT false,
    can_pickup              BOOLEAN NOT NULL DEFAULT false,
    can_authorize_medical   BOOLEAN NOT NULL DEFAULT false,
    can_access_records      BOOLEAN NOT NULL DEFAULT false,
    verified_at             TIMESTAMPTZ,
    verified_by_account_id  UUID REFERENCES lms.accounts (id) ON DELETE SET NULL,
    revoked_at              TIMESTAMPTZ,
    revoked_by_account_id   UUID REFERENCES lms.accounts (id) ON DELETE SET NULL,
    expires_at              TIMESTAMPTZ,
    adult_authorization_recorded_at TIMESTAMPTZ,
    adult_authorization_evidence    TEXT,
    notes                   TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT guardian_learner_links_unique UNIQUE (guardian_profile_id, learner_profile_id),
    CONSTRAINT guardian_learner_links_verification_consistency CHECK (
        (status = 'verified' AND verified_at IS NOT NULL AND verified_by_account_id IS NOT NULL)
        OR (status = 'pending_verification' AND verified_at IS NULL AND verified_by_account_id IS NULL)
        OR (status IN ('suspended', 'revoked'))
    ),
    CONSTRAINT guardian_learner_links_revocation_consistency CHECK (
        (status = 'revoked' AND revoked_at IS NOT NULL AND revoked_by_account_id IS NOT NULL)
        OR (status != 'revoked' AND revoked_at IS NULL AND revoked_by_account_id IS NULL)
    ),
    CONSTRAINT guardian_learner_links_adult_auth_consistency CHECK (
        (authority_scope = 'adult_learner_authorized' AND adult_authorization_recorded_at IS NOT NULL AND adult_authorization_evidence IS NOT NULL)
        OR (authority_scope != 'adult_learner_authorized')
    ),
    CONSTRAINT guardian_learner_links_emergency_no_record_access CHECK (
        authority_scope != 'emergency_only' OR can_access_records = false
    ),
    CONSTRAINT guardian_learner_links_unverified_no_permissions CHECK (
        status = 'verified'
        OR (can_access_records = false AND can_pickup = false AND can_authorize_medical = false)
    )
);

CREATE INDEX guardian_learner_links_g_idx ON lms.guardian_learner_links (guardian_profile_id);
CREATE INDEX guardian_learner_links_l_idx ON lms.guardian_learner_links (learner_profile_id);
CREATE INDEX guardian_learner_links_scope_idx ON lms.guardian_learner_links (authority_scope, status);

CREATE TRIGGER guardian_learner_links_set_updated_at
    BEFORE UPDATE ON lms.guardian_learner_links
    FOR EACH ROW
    EXECUTE FUNCTION lms.set_updated_at();

-- ─── guardian authority checks ─────────────────────────────────────────────
-- Immutable audit log of administrative relationship verification.

CREATE TABLE lms.guardian_authority_checks (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    link_id                 UUID NOT NULL REFERENCES lms.guardian_learner_links (id) ON DELETE RESTRICT,
    decision                lms.authority_check_decision NOT NULL,
    verification_method     TEXT NOT NULL
                                CHECK (char_length(btrim(verification_method)) BETWEEN 3 AND 100),
    reviewer_account_id     UUID NOT NULL REFERENCES lms.accounts (id) ON DELETE RESTRICT,
    evidence_summary        TEXT NOT NULL
                                CHECK (char_length(btrim(evidence_summary)) BETWEEN 5 AND 1000),
    checked_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    metadata                JSONB
);

CREATE INDEX guardian_authority_checks_link_idx ON lms.guardian_authority_checks (link_id);
CREATE INDEX guardian_authority_checks_reviewer_idx ON lms.guardian_authority_checks (reviewer_account_id);

-- ─── admissions linking on enrolment applications ──────────────────────────
-- Extends lms.enrolment_applications with nullable matched profile references.
-- Submission snapshot columns remain strictly untouched.

ALTER TABLE lms.enrolment_applications
    ADD COLUMN matched_guardian_profile_id UUID REFERENCES lms.guardian_profiles (id) ON DELETE SET NULL,
    ADD COLUMN matched_learner_profile_id  UUID REFERENCES lms.learner_profiles (id) ON DELETE SET NULL,
    ADD COLUMN admitted_at                 TIMESTAMPTZ,
    ADD COLUMN admitted_by_account_id      UUID REFERENCES lms.accounts (id) ON DELETE SET NULL;

CREATE INDEX enrolment_applications_matched_g_idx ON lms.enrolment_applications (matched_guardian_profile_id) WHERE matched_guardian_profile_id IS NOT NULL;
CREATE INDEX enrolment_applications_matched_l_idx ON lms.enrolment_applications (matched_learner_profile_id) WHERE matched_learner_profile_id IS NOT NULL;

-- ─── legal documents & versioning ──────────────────────────────────────────

CREATE TABLE lms.legal_documents (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug                    TEXT NOT NULL
                                CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$' AND char_length(slug) <= 80),
    document_type           lms.legal_document_type NOT NULL,
    title                   TEXT NOT NULL
                                CHECK (char_length(btrim(title)) BETWEEN 1 AND 200),
    description             TEXT,
    is_required             BOOLEAN NOT NULL DEFAULT true,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT legal_documents_slug_unique UNIQUE (slug),
    CONSTRAINT legal_documents_type_unique UNIQUE (document_type)
);

CREATE TABLE lms.legal_document_versions (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id             UUID NOT NULL REFERENCES lms.legal_documents (id) ON DELETE RESTRICT,
    version_number          INTEGER NOT NULL
                                CHECK (version_number >= 1),
    content_text            TEXT NOT NULL,
    content_html            TEXT,
    content_sha256          TEXT NOT NULL
                                CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
    published_at            TIMESTAMPTZ,
    effective_from          TIMESTAMPTZ,
    effective_to            TIMESTAMPTZ,
    is_active               BOOLEAN NOT NULL DEFAULT false,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT legal_document_versions_doc_ver_unique UNIQUE (document_id, version_number),
    CONSTRAINT legal_document_versions_active_published CHECK (
        (is_active = true AND published_at IS NOT NULL) OR (is_active = false)
    ),
    CONSTRAINT legal_document_versions_effective_window CHECK (
        effective_from IS NULL OR effective_to IS NULL OR effective_to >= effective_from
    )
);

CREATE INDEX legal_document_versions_doc_idx ON lms.legal_document_versions (document_id, is_active);

-- Document version immutability and canonical SHA-256 verification trigger
CREATE OR REPLACE FUNCTION lms.verify_document_version_integrity()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF TG_TABLE_SCHEMA != 'lms' OR TG_TABLE_NAME != 'legal_document_versions' THEN
        RAISE EXCEPTION 'Trigger function % can only be executed on lms.legal_document_versions', TG_NAME
            USING ERRCODE = '42809';
    END IF;

    -- Verify content_sha256 matches the actual canonical UTF-8 digest of content_text
    IF NEW.content_sha256 != encode(sha256(convert_to(NEW.content_text, 'UTF8')), 'hex') THEN
        RAISE EXCEPTION 'content_sha256 does not match canonical SHA-256 digest of content_text.'
            USING ERRCODE = '23514';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        -- 1. Prevent two-step unpublish bypass: once published_at is set, it can NEVER be cleared or modified
        IF OLD.published_at IS NOT NULL THEN
            IF NEW.published_at IS DISTINCT FROM OLD.published_at THEN
                RAISE EXCEPTION 'published_at is permanent and cannot be modified or cleared once published.'
                    USING ERRCODE = '23514';
            END IF;
        END IF;

        -- 2. If the version was ever published, is active, or is referenced by existing acceptances/consents:
        -- wording, digests, version numbers, and document ownership are strictly immutable.
        IF OLD.published_at IS NOT NULL
           OR OLD.is_active = true
           OR EXISTS (SELECT 1 FROM lms.document_acceptances a WHERE a.document_version_id = OLD.id)
           OR EXISTS (SELECT 1 FROM lms.guardian_consents c WHERE c.document_version_id = OLD.id)
        THEN
            IF NEW.content_text != OLD.content_text
               OR NEW.content_html IS DISTINCT FROM OLD.content_html
               OR NEW.content_sha256 != OLD.content_sha256
               OR NEW.version_number != OLD.version_number
               OR NEW.document_id != OLD.document_id
            THEN
                RAISE EXCEPTION 'Document versions that are published or referenced by acceptances/consents are strictly immutable.'
                    USING ERRCODE = '23514';
            END IF;
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_verify_document_version_integrity
    BEFORE INSERT OR UPDATE ON lms.legal_document_versions
    FOR EACH ROW
    EXECUTE FUNCTION lms.verify_document_version_integrity();

-- ─── consent purposes ──────────────────────────────────────────────────────

CREATE TABLE lms.consent_purposes (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code                    TEXT NOT NULL
                                CHECK (code ~ '^[a-z0-9_]{1,50}$'),
    category                lms.consent_category NOT NULL,
    document_id             UUID NOT NULL REFERENCES lms.legal_documents (id) ON DELETE RESTRICT,
    title                   TEXT NOT NULL
                                CHECK (char_length(btrim(title)) BETWEEN 1 AND 200),
    description             TEXT NOT NULL,
    is_mandatory            BOOLEAN NOT NULL DEFAULT false,
    default_opt_in          BOOLEAN NOT NULL DEFAULT false,
    is_active               BOOLEAN NOT NULL DEFAULT true,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT consent_purposes_code_unique UNIQUE (code),
    CONSTRAINT consent_purposes_no_default_opt_in CHECK (default_opt_in = false)
);

CREATE INDEX consent_purposes_doc_idx ON lms.consent_purposes (document_id, is_active);

-- Purpose semantic immutability trigger
CREATE OR REPLACE FUNCTION lms.prevent_consent_purpose_semantic_change()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF TG_TABLE_SCHEMA != 'lms' OR TG_TABLE_NAME != 'consent_purposes' THEN
        RAISE EXCEPTION 'Trigger function % can only be executed on lms.consent_purposes', TG_NAME
            USING ERRCODE = '42809';
    END IF;

    IF NEW.code != OLD.code
       OR NEW.category != OLD.category
       OR NEW.document_id != OLD.document_id
       OR NEW.title != OLD.title
       OR NEW.description != OLD.description
       OR NEW.is_mandatory != OLD.is_mandatory
    THEN
        RAISE EXCEPTION 'Consent purposes are semantically immutable: code, category, document_id, title, description, and is_mandatory cannot be modified.'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_prevent_consent_purpose_semantic_change
    BEFORE UPDATE ON lms.consent_purposes
    FOR EACH ROW
    EXECUTE FUNCTION lms.prevent_consent_purpose_semantic_change();

-- ─── document acceptances ──────────────────────────────────────────────────
-- Records immutable document acceptances and acknowledgements with server-owned timestamps.
-- Supports anonymous applicant submission (via application_id and signer evidence)
-- before accounts exist, and later explicit linking without rewriting original history.

CREATE TABLE lms.document_acceptances (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_version_id         UUID NOT NULL REFERENCES lms.legal_document_versions (id) ON DELETE RESTRICT,
    application_id              UUID REFERENCES lms.enrolment_applications (id) ON DELETE RESTRICT,
    account_id                  UUID REFERENCES lms.accounts (id) ON DELETE SET NULL,
    guardian_profile_id         UUID REFERENCES lms.guardian_profiles (id) ON DELETE SET NULL,
    accepted_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),
    signer_name                 TEXT NOT NULL
                                    CHECK (char_length(btrim(signer_name)) BETWEEN 1 AND 150),
    signer_email                TEXT NOT NULL
                                    CHECK (char_length(btrim(signer_email)) BETWEEN 5 AND 254),
    signer_ip_hash              TEXT
                                    CHECK (signer_ip_hash IS NULL OR char_length(signer_ip_hash) <= 128),
    signer_user_agent_summary   TEXT
                                    CHECK (signer_user_agent_summary IS NULL OR char_length(signer_user_agent_summary) <= 300),
    acceptance_context          JSONB,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT document_acceptances_subject_not_empty CHECK (
        application_id IS NOT NULL OR account_id IS NOT NULL OR guardian_profile_id IS NOT NULL
    ),
    CONSTRAINT document_acceptances_app_version_unique UNIQUE (application_id, document_version_id)
);

CREATE INDEX document_acceptances_version_idx ON lms.document_acceptances (document_version_id);
CREATE INDEX document_acceptances_app_idx ON lms.document_acceptances (application_id) WHERE application_id IS NOT NULL;
CREATE INDEX document_acceptances_account_idx ON lms.document_acceptances (account_id) WHERE account_id IS NOT NULL;
CREATE INDEX document_acceptances_guardian_idx ON lms.document_acceptances (guardian_profile_id) WHERE guardian_profile_id IS NOT NULL;

-- Trigger: document acceptance version eligibility and evidence immutability
CREATE OR REPLACE FUNCTION lms.verify_document_acceptance_consistency()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_version lms.legal_document_versions%ROWTYPE;
    v_guardian lms.guardian_profiles%ROWTYPE;
BEGIN
    IF TG_TABLE_SCHEMA != 'lms' OR TG_TABLE_NAME != 'document_acceptances' THEN
        RAISE EXCEPTION 'Trigger function % can only be executed on lms.document_acceptances', TG_NAME
            USING ERRCODE = '42809';
    END IF;

    IF NEW.document_version_id IS NULL THEN
        RETURN NEW;
    END IF;

    IF TG_OP = 'INSERT' THEN
        SELECT * INTO v_version FROM lms.legal_document_versions WHERE id = NEW.document_version_id;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Document version % does not exist.', NEW.document_version_id
                USING ERRCODE = '23503';
        END IF;

        IF v_version.published_at IS NULL OR v_version.is_active = false THEN
            RAISE EXCEPTION 'Document version % is not published and active.', NEW.document_version_id
                USING ERRCODE = '23514';
        END IF;

        IF (v_version.effective_from IS NOT NULL AND now() < v_version.effective_from)
           OR (v_version.effective_to IS NOT NULL AND now() >= v_version.effective_to) THEN
            RAISE EXCEPTION 'Document version % is not currently effective.', NEW.document_version_id
                USING ERRCODE = '23514';
        END IF;

        IF NEW.guardian_profile_id IS NOT NULL AND NEW.account_id IS NOT NULL THEN
            SELECT * INTO v_guardian FROM lms.guardian_profiles WHERE id = NEW.guardian_profile_id;
            IF FOUND AND v_guardian.account_id IS NOT NULL AND v_guardian.account_id != NEW.account_id THEN
                RAISE EXCEPTION 'Document acceptance account_id % does not match guardian_profile_id % owner.',
                    NEW.account_id, NEW.guardian_profile_id
                    USING ERRCODE = '23514';
            END IF;
        END IF;
    ELSIF TG_OP = 'UPDATE' THEN
        IF NEW.document_version_id != OLD.document_version_id
           OR NEW.application_id IS DISTINCT FROM OLD.application_id
           OR NEW.accepted_at != OLD.accepted_at
           OR NEW.created_at != OLD.created_at
           OR NEW.signer_name != OLD.signer_name
           OR NEW.signer_email != OLD.signer_email
           OR NEW.signer_ip_hash IS DISTINCT FROM OLD.signer_ip_hash
           OR NEW.signer_user_agent_summary IS DISTINCT FROM OLD.signer_user_agent_summary
           OR NEW.acceptance_context IS DISTINCT FROM OLD.acceptance_context
        THEN
            RAISE EXCEPTION 'Document acceptance evidence fields are immutable.'
                USING ERRCODE = '23514';
        END IF;

        IF (OLD.account_id IS NOT NULL AND NEW.account_id IS DISTINCT FROM OLD.account_id)
           OR (OLD.guardian_profile_id IS NOT NULL AND NEW.guardian_profile_id IS DISTINCT FROM OLD.guardian_profile_id)
        THEN
            RAISE EXCEPTION 'Document acceptance profile/account associations cannot be reassigned once linked.'
                USING ERRCODE = '23514';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_verify_document_acceptance_consistency
    BEFORE INSERT OR UPDATE ON lms.document_acceptances
    FOR EACH ROW
    EXECUTE FUNCTION lms.verify_document_acceptance_consistency();

-- ─── guardian consents ─────────────────────────────────────────────────────
-- Child-specific, purpose-bound consent decisions. Holds current status and
-- references the immutable event trail in lms.consent_events.

CREATE TABLE lms.guardian_consents (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    purpose_id                  UUID NOT NULL REFERENCES lms.consent_purposes (id) ON DELETE RESTRICT,
    document_version_id         UUID NOT NULL REFERENCES lms.legal_document_versions (id) ON DELETE RESTRICT,
    application_id              UUID REFERENCES lms.enrolment_applications (id) ON DELETE RESTRICT,
    guardian_profile_id         UUID REFERENCES lms.guardian_profiles (id) ON DELETE SET NULL,
    learner_profile_id          UUID REFERENCES lms.learner_profiles (id) ON DELETE SET NULL,
    status                      lms.consent_decision_status NOT NULL,
    decided_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
    withdrawn_at                TIMESTAMPTZ,
    withdrawal_reason           TEXT,
    signer_name                 TEXT NOT NULL
                                    CHECK (char_length(btrim(signer_name)) BETWEEN 1 AND 150),
    signer_email                TEXT NOT NULL
                                    CHECK (char_length(btrim(signer_email)) BETWEEN 5 AND 254),
    signer_ip_hash              TEXT
                                    CHECK (signer_ip_hash IS NULL OR char_length(signer_ip_hash) <= 128),
    signer_user_agent_summary   TEXT
                                    CHECK (signer_user_agent_summary IS NULL OR char_length(signer_user_agent_summary) <= 300),
    audit_metadata              JSONB,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT guardian_consents_subject_not_empty CHECK (
        application_id IS NOT NULL OR guardian_profile_id IS NOT NULL
    ),
    -- A withdrawal always carries its server-owned timestamp. An explanation is optional:
    -- guardians may withdraw permission without giving a reason.
    CONSTRAINT guardian_consents_withdrawn_consistency CHECK (
        (status = 'withdrawn' AND withdrawn_at IS NOT NULL)
        OR (status != 'withdrawn' AND withdrawn_at IS NULL AND withdrawal_reason IS NULL)
    ),
    CONSTRAINT guardian_consents_withdrawal_reason_length CHECK (
        withdrawal_reason IS NULL OR char_length(btrim(withdrawal_reason)) BETWEEN 1 AND 1000
    )
);

CREATE INDEX guardian_consents_purpose_idx ON lms.guardian_consents (purpose_id);
CREATE INDEX guardian_consents_doc_ver_idx ON lms.guardian_consents (document_version_id);
CREATE INDEX guardian_consents_app_idx ON lms.guardian_consents (application_id) WHERE application_id IS NOT NULL;
CREATE INDEX guardian_consents_g_l_idx ON lms.guardian_consents (guardian_profile_id, learner_profile_id);
-- Prevent duplicate non-withdrawn application consents while allowing new explicit decisions after withdrawal
CREATE UNIQUE INDEX guardian_consents_active_app_purpose_uidx
    ON lms.guardian_consents (application_id, purpose_id)
    WHERE application_id IS NOT NULL AND status != 'withdrawn';
-- Prevent duplicate concurrent active grants per guardian/learner/purpose while allowing renewed permission after withdrawal
CREATE UNIQUE INDEX guardian_consents_active_family_purpose_uidx
    ON lms.guardian_consents (guardian_profile_id, learner_profile_id, purpose_id)
    WHERE guardian_profile_id IS NOT NULL
      AND learner_profile_id IS NOT NULL
      AND status = 'granted';

-- ─── consent events (audit trail) ──────────────────────────────────────────
-- Strictly append-only audit trail capturing every consent grant, denial, and withdrawal.

CREATE TABLE lms.consent_events (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    consent_id              UUID NOT NULL REFERENCES lms.guardian_consents (id) ON DELETE RESTRICT,
    event_type              lms.consent_event_type NOT NULL,
    previous_status         lms.consent_decision_status,
    new_status              lms.consent_decision_status NOT NULL,
    reason                  TEXT,
    actor_account_id        UUID REFERENCES lms.accounts (id) ON DELETE SET NULL,
    metadata                JSONB,
    occurred_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX consent_events_consent_idx ON lms.consent_events (consent_id);
CREATE INDEX consent_events_occurred_idx ON lms.consent_events (occurred_at);

-- ─── portal mutation receipts (idempotent command receipts) ─────────────────
-- Retry keys are account-scoped, not globally unique. The RLS policy already
-- filters by account_id; the primary key must match that scope so two
-- administrators can safely reuse the same client idempotency UUID without
-- colliding. Do not add UNIQUE (idempotency_key) alone.
CREATE TABLE lms.portal_mutation_receipts (
    idempotency_key         UUID NOT NULL,
    account_id              UUID NOT NULL REFERENCES lms.accounts (id),
    action                  TEXT NOT NULL,
    request_fingerprint     TEXT NOT NULL CHECK (request_fingerprint ~ '^[0-9a-f]{64}$'),
    resource_id             UUID NOT NULL,
    response_payload        JSONB NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (account_id, idempotency_key)
);

CREATE INDEX portal_mutation_receipts_account_idx
    ON lms.portal_mutation_receipts (account_id, action);

-- Trigger: purpose and wording binding on guardian consents
CREATE OR REPLACE FUNCTION lms.verify_guardian_consent_consistency()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_purpose lms.consent_purposes%ROWTYPE;
    v_version lms.legal_document_versions%ROWTYPE;
BEGIN
    IF TG_TABLE_SCHEMA != 'lms' OR TG_TABLE_NAME != 'guardian_consents' THEN
        RAISE EXCEPTION 'Trigger function % can only be executed on lms.guardian_consents', TG_NAME
            USING ERRCODE = '42809';
    END IF;

    IF NEW.purpose_id IS NULL OR NEW.document_version_id IS NULL THEN
        RETURN NEW;
    END IF;

    SELECT * INTO v_purpose FROM lms.consent_purposes WHERE id = NEW.purpose_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Consent purpose % does not exist.', NEW.purpose_id
            USING ERRCODE = '23503';
    END IF;

    SELECT * INTO v_version FROM lms.legal_document_versions WHERE id = NEW.document_version_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Document version % does not exist.', NEW.document_version_id
            USING ERRCODE = '23503';
    END IF;

    -- Purpose-binding: version must belong to the legal document covering this purpose
    IF v_version.document_id != v_purpose.document_id THEN
        RAISE EXCEPTION 'Document version % does not match document % covering purpose %.',
            NEW.document_version_id, v_purpose.document_id, NEW.purpose_id
            USING ERRCODE = '23514';
    END IF;

    -- Eligibility and effective dates: on grant or initial decision, purpose and version must be active, published, and effective
    IF TG_OP = 'INSERT' THEN
        IF v_purpose.is_active = false THEN
            RAISE EXCEPTION 'Consent purpose % is not active.', NEW.purpose_id
                USING ERRCODE = '23514';
        END IF;
        IF NEW.status IS NULL THEN
            RAISE EXCEPTION 'Consent decision status is required and must be explicitly granted or denied.'
                USING ERRCODE = '23502';
        END IF;
        IF NEW.status NOT IN ('granted', 'denied') THEN
            RAISE EXCEPTION 'Initial consent decision must be granted or denied.'
                USING ERRCODE = '23514';
        END IF;
        IF v_version.published_at IS NULL OR v_version.is_active = false THEN
            RAISE EXCEPTION 'Document version % is not published and active.', NEW.document_version_id
                USING ERRCODE = '23514';
        END IF;
        IF (v_version.effective_from IS NOT NULL AND now() < v_version.effective_from)
           OR (v_version.effective_to IS NOT NULL AND now() >= v_version.effective_to) THEN
            RAISE EXCEPTION 'Document version % is not currently effective.', NEW.document_version_id
                USING ERRCODE = '23514';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_verify_guardian_consent_consistency
    BEFORE INSERT OR UPDATE OF purpose_id, document_version_id ON lms.guardian_consents
    FOR EACH ROW
    EXECUTE FUNCTION lms.verify_guardian_consent_consistency();

-- Trigger: atomic consent audit events and withdrawal enforcement
CREATE OR REPLACE FUNCTION lms.on_guardian_consent_status_change()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_actor_id uuid;
BEGIN
    IF TG_TABLE_SCHEMA != 'lms' OR TG_TABLE_NAME != 'guardian_consents' THEN
        RAISE EXCEPTION 'Trigger function % can only be executed on lms.guardian_consents', TG_NAME
            USING ERRCODE = '42809';
    END IF;

    -- Immutable decision and original consent evidence fields on UPDATE
    IF NEW.purpose_id != OLD.purpose_id
       OR NEW.document_version_id != OLD.document_version_id
       OR NEW.application_id IS DISTINCT FROM OLD.application_id
       OR NEW.decided_at != OLD.decided_at
       OR NEW.created_at != OLD.created_at
       OR NEW.signer_name != OLD.signer_name
       OR NEW.signer_email != OLD.signer_email
       OR NEW.signer_ip_hash IS DISTINCT FROM OLD.signer_ip_hash
       OR NEW.signer_user_agent_summary IS DISTINCT FROM OLD.signer_user_agent_summary
       OR NEW.audit_metadata IS DISTINCT FROM OLD.audit_metadata
    THEN
        RAISE EXCEPTION 'Core consent grant fields and original signer evidence (purpose, document version, application, timestamps, signer details) are immutable.'
            USING ERRCODE = '23514';
    END IF;

    -- Prevent reassigning already-linked guardian or learner profile references
    IF (OLD.guardian_profile_id IS NOT NULL AND NEW.guardian_profile_id IS DISTINCT FROM OLD.guardian_profile_id)
       OR (OLD.learner_profile_id IS NOT NULL AND NEW.learner_profile_id IS DISTINCT FROM OLD.learner_profile_id)
    THEN
        RAISE EXCEPTION 'Consent profile associations cannot be reassigned once linked.'
            USING ERRCODE = '23514';
    END IF;

    -- Withdrawn consents are terminal: cannot be un-withdrawn or rewritten
    IF OLD.status = 'withdrawn' THEN
        RAISE EXCEPTION 'Withdrawn consent cannot be altered or un-withdrawn.'
            USING ERRCODE = '23514';
    END IF;

    v_actor_id := COALESCE(lms.current_active_account_id(), lms.current_account_id());

    IF NEW.status = 'withdrawn' THEN
        IF OLD.status != 'granted' THEN
            RAISE EXCEPTION 'Only granted consent can be transitioned to withdrawn.'
                USING ERRCODE = '23514';
        END IF;
        IF NEW.guardian_profile_id IS DISTINCT FROM OLD.guardian_profile_id
           OR NEW.learner_profile_id IS DISTINCT FROM OLD.learner_profile_id
        THEN
            RAISE EXCEPTION 'Cannot alter profile links during consent withdrawal.'
                USING ERRCODE = '23514';
        END IF;

        -- Normalize blank strings to NULL; explanation is optional
        NEW.withdrawal_reason := NULLIF(btrim(NEW.withdrawal_reason), '');

        -- Authoritative PostgreSQL timestamp
        NEW.withdrawn_at := now();
        NEW.updated_at := now();

        INSERT INTO lms.consent_events (
            consent_id,
            event_type,
            previous_status,
            new_status,
            reason,
            actor_account_id,
            occurred_at
        ) VALUES (
            NEW.id,
            'consent_withdrawn',
            OLD.status,
            NEW.status,
            NEW.withdrawal_reason,
            v_actor_id,
            now()
        );
    ELSIF NEW.status != OLD.status THEN
        RAISE EXCEPTION 'Existing consent decisions cannot be rewritten in place (% -> %); record a new explicit consent decision instead.',
            OLD.status, NEW.status
            USING ERRCODE = '23514';
    ELSIF (OLD.guardian_profile_id IS NULL AND NEW.guardian_profile_id IS NOT NULL)
       OR (OLD.learner_profile_id IS NULL AND NEW.learner_profile_id IS NOT NULL)
    THEN
        IF NEW.withdrawn_at IS DISTINCT FROM OLD.withdrawn_at
           OR NEW.withdrawal_reason IS DISTINCT FROM OLD.withdrawal_reason
        THEN
            RAISE EXCEPTION 'Cannot alter withdrawal fields during profile linking.'
                USING ERRCODE = '23514';
        END IF;
        NEW.updated_at := now();
        INSERT INTO lms.consent_events (
            consent_id,
            event_type,
            previous_status,
            new_status,
            reason,
            actor_account_id,
            occurred_at
        ) VALUES (
            NEW.id,
            'profile_linked',
            OLD.status,
            NEW.status,
            NULL,
            v_actor_id,
            now()
        );
    ELSE
        RAISE EXCEPTION 'Consent records are immutable except for status transition from granted to withdrawn or initial profile linking.'
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_guardian_consent_status_change
    BEFORE UPDATE ON lms.guardian_consents
    FOR EACH ROW
    EXECUTE FUNCTION lms.on_guardian_consent_status_change();

-- Trigger: initial consent creation event
CREATE OR REPLACE FUNCTION lms.on_guardian_consent_insert()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF TG_TABLE_SCHEMA != 'lms' OR TG_TABLE_NAME != 'guardian_consents' THEN
        RAISE EXCEPTION 'Trigger function % can only be executed on lms.guardian_consents', TG_NAME
            USING ERRCODE = '42809';
    END IF;

    INSERT INTO lms.consent_events (
        consent_id,
        event_type,
        previous_status,
        new_status,
        reason,
        actor_account_id,
        occurred_at
    ) VALUES (
        NEW.id,
        CASE WHEN NEW.status = 'granted' THEN 'consent_granted'::lms.consent_event_type ELSE 'consent_denied'::lms.consent_event_type END,
        NULL,
        NEW.status,
        NULL,
        lms.current_active_account_id(),
        now()
    );
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_guardian_consent_insert
    AFTER INSERT ON lms.guardian_consents
    FOR EACH ROW
    EXECUTE FUNCTION lms.on_guardian_consent_insert();

-- Trigger: enforce audited verification path on guardian learner links
CREATE OR REPLACE FUNCTION lms.enforce_guardian_link_audit_path()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = lms, pg_temp
AS $$
BEGIN
    IF TG_TABLE_SCHEMA != 'lms' OR TG_TABLE_NAME != 'guardian_learner_links' THEN
        RAISE EXCEPTION 'Trigger function % can only be executed on lms.guardian_learner_links', TG_NAME
            USING ERRCODE = '42809';
    END IF;

    -- If caller is a restricted runtime role, strictly reject direct insertion of verified status or permissions
    IF CURRENT_USER IN ('lms_portal', 'lms_api') OR SESSION_USER IN ('lms_portal', 'lms_api') THEN
        IF NEW.status != 'pending_verification'
           OR NEW.verified_at IS NOT NULL
           OR NEW.verified_by_account_id IS NOT NULL
           OR NEW.revoked_at IS NOT NULL
           OR NEW.revoked_by_account_id IS NOT NULL
           OR NEW.adult_authorization_recorded_at IS NOT NULL
           OR NEW.adult_authorization_evidence IS NOT NULL
           OR NEW.can_access_records = true
           OR NEW.can_pickup = true
           OR NEW.can_authorize_medical = true
        THEN
            RAISE EXCEPTION 'Restricted roles cannot directly insert verified guardian links. Verification requires record_guardian_authority_decision.'
                USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_enforce_guardian_link_audit_path
    BEFORE INSERT ON lms.guardian_learner_links
    FOR EACH ROW
    EXECUTE FUNCTION lms.enforce_guardian_link_audit_path();

-- ─── RLS helper functions ──────────────────────────────────────────────────

-- Returns the active, non-expired account UUID for the current session (fail closed when inactive)
CREATE OR REPLACE FUNCTION lms.current_active_account_id()
RETURNS uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT acc.id
    FROM lms.accounts acc
    JOIN lms.application_sessions s
      ON s.account_id = acc.id
     AND s.token_hash = lms.current_session_token_hash()
     AND s.status = 'active'
     AND now() < s.idle_expires_at
     AND now() < s.absolute_expires_at
    WHERE acc.id = lms.current_account_id()
      AND acc.status = 'active'
    LIMIT 1;
$$;

COMMENT ON FUNCTION lms.current_active_account_id() IS
    'Returns current account UUID only when caller has an active, non-expired session and account is active.';

CREATE OR REPLACE FUNCTION lms.is_verified_administrator()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT CASE
        WHEN lms.current_account_id() IS NULL OR lms.current_session_token_hash() IS NULL THEN false
        ELSE EXISTS (
            SELECT 1
            FROM lms.account_role_assignments a
            JOIN lms.accounts acc
              ON acc.id = a.account_id
             AND acc.status = 'active'
            JOIN lms.application_sessions s
              ON s.account_id = a.account_id
             AND s.token_hash = lms.current_session_token_hash()
             AND s.status = 'active'
             AND s.aal = 'aal2'
             AND now() < s.idle_expires_at
             AND now() < s.absolute_expires_at
            WHERE a.account_id = lms.current_account_id()
              AND a.role = 'administrator'
              AND a.status = 'active'
              AND a.program_id IS NULL -- Global administrator authority required for family data
        )
    END;
$$;

COMMENT ON FUNCTION lms.is_verified_administrator() IS
    'Returns true only when the current session holds verified aal2 assurance, an active account, and an active global administrator role.';

CREATE OR REPLACE FUNCTION lms.current_guardian_profile_id()
RETURNS uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT g.id
    FROM lms.guardian_profiles g
    JOIN lms.accounts acc
      ON acc.id = g.account_id
     AND acc.status = 'active'
    JOIN lms.application_sessions s
      ON s.account_id = acc.id
     AND s.token_hash = lms.current_session_token_hash()
     AND s.status = 'active'
     AND now() < s.idle_expires_at
     AND now() < s.absolute_expires_at
    WHERE g.account_id = lms.current_account_id()
    LIMIT 1;
$$;

COMMENT ON FUNCTION lms.current_guardian_profile_id() IS
    'Returns the guardian profile UUID linked to the currently scoped active portal account with a valid session.';

CREATE OR REPLACE FUNCTION lms.current_learner_profile_id()
RETURNS uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT l.id
    FROM lms.learner_profiles l
    JOIN lms.accounts acc
      ON acc.id = l.account_id
     AND acc.status = 'active'
    JOIN lms.application_sessions s
      ON s.account_id = acc.id
     AND s.token_hash = lms.current_session_token_hash()
     AND s.status = 'active'
     AND now() < s.idle_expires_at
     AND now() < s.absolute_expires_at
    WHERE l.account_id = lms.current_account_id()
    LIMIT 1;
$$;

COMMENT ON FUNCTION lms.current_learner_profile_id() IS
    'Returns the learner profile UUID linked to the currently scoped active portal account with a valid session.';

CREATE OR REPLACE FUNCTION lms.has_verified_guardian_authority(p_learner_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM lms.guardian_learner_links l
        JOIN lms.guardian_profiles g
          ON g.id = l.guardian_profile_id
        JOIN lms.learner_profiles lp
          ON lp.id = l.learner_profile_id
        JOIN lms.accounts acc
          ON acc.id = g.account_id
         AND acc.status = 'active'
        JOIN lms.application_sessions s
          ON s.account_id = acc.id
         AND s.token_hash = lms.current_session_token_hash()
         AND s.status = 'active'
         AND now() < s.idle_expires_at
         AND now() < s.absolute_expires_at
        WHERE g.account_id = lms.current_account_id()
          AND l.learner_profile_id = p_learner_id
          AND l.status = 'verified'
          AND l.can_access_records = true
          AND l.authority_scope != 'emergency_only'
          AND (l.expires_at IS NULL OR now() < l.expires_at)
          AND (
              CASE
                  -- Known minor (< 18): childhood authority scopes permitted until 18th birthday
                  WHEN lp.date_of_birth IS NOT NULL AND (lp.date_of_birth + interval '18 years') > CURRENT_DATE THEN
                      l.authority_scope IN ('full_legal_guardian', 'primary_caregiver')
                  -- Known adult (>= 18) OR unknown age (date_of_birth IS NULL):
                  -- An arbitrary expiry date does not establish minor age or adult authorization.
                  -- Requires explicit adult_learner_authorized scope with recorded authorization evidence.
                  ELSE
                      l.authority_scope = 'adult_learner_authorized'
                      AND l.adult_authorization_recorded_at IS NOT NULL
                      AND l.adult_authorization_evidence IS NOT NULL
              END
          )
    );
$$;

COMMENT ON FUNCTION lms.has_verified_guardian_authority(uuid) IS
    'Returns true if the current account is an active verified guardian with record access to the learner, enforcing the 18th-birthday boundary and explicit age/adult-authorization evidence.';

-- ─── atomic administrative operations ──────────────────────────────────────

-- 1. Atomic authority decision recording
CREATE OR REPLACE FUNCTION lms.record_guardian_authority_decision(
    p_link_id uuid,
    p_decision lms.authority_check_decision,
    p_verification_method text,
    p_evidence_summary text,
    p_authority_scope lms.guardian_authority_scope DEFAULT NULL,
    p_can_access_records boolean DEFAULT NULL,
    p_can_pickup boolean DEFAULT NULL,
    p_can_authorize_medical boolean DEFAULT NULL,
    p_expires_at timestamptz DEFAULT NULL,
    p_adult_authorization_evidence text DEFAULT NULL,
    p_metadata jsonb DEFAULT NULL,
    p_learner_date_of_birth date DEFAULT NULL
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_link lms.guardian_learner_links%ROWTYPE;
    v_learner lms.learner_profiles%ROWTYPE;
    v_new_status lms.guardian_authority_status;
    v_target_scope lms.guardian_authority_scope;
    v_target_expires_at timestamptz;
    v_check_id uuid;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;

    SELECT * INTO v_link
    FROM lms.guardian_learner_links
    WHERE id = p_link_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Guardian-learner link % not found.', p_link_id
            USING ERRCODE = 'P0002';
    END IF;

    SELECT * INTO v_learner
    FROM lms.learner_profiles
    WHERE id = v_link.learner_profile_id
    FOR UPDATE;

    IF p_learner_date_of_birth IS NOT NULL THEN
        IF v_learner.date_of_birth IS NOT NULL AND v_learner.date_of_birth != p_learner_date_of_birth THEN
            RAISE EXCEPTION 'Learner % already has a recorded date_of_birth (%) that cannot be overwritten during authority verification.',
                v_learner.id, v_learner.date_of_birth
                USING ERRCODE = '23514';
        END IF;

        IF v_learner.date_of_birth IS NULL THEN
            UPDATE lms.learner_profiles
            SET date_of_birth = p_learner_date_of_birth,
                updated_at = now()
            WHERE id = v_learner.id
            RETURNING * INTO v_learner;
        END IF;
    END IF;

    v_target_scope := COALESCE(p_authority_scope, v_link.authority_scope);
    v_target_expires_at := COALESCE(p_expires_at, v_link.expires_at);

    CASE p_decision
        WHEN 'verified' THEN v_new_status := 'verified';
        WHEN 'rejected' THEN v_new_status := 'revoked';
        WHEN 'suspended' THEN v_new_status := 'suspended';
        WHEN 'revoked' THEN v_new_status := 'revoked';
        WHEN 'modified' THEN v_new_status := v_link.status;
    END CASE;

    IF v_target_scope = 'emergency_only' AND COALESCE(p_can_access_records, false) = true THEN
        RAISE EXCEPTION 'Emergency-only authority scope cannot grant learner record access.'
            USING ERRCODE = '23514';
    END IF;

    -- First-time verification (and any transition into verified) must receive
    -- explicit permission choices. Omitting can_access_records must never
    -- default to granting learner-record access.
    IF v_new_status = 'verified' AND v_link.status IS DISTINCT FROM 'verified' AND (
        p_can_access_records IS NULL
        OR p_can_pickup IS NULL
        OR p_can_authorize_medical IS NULL
    ) THEN
        RAISE EXCEPTION 'Decisions granting guardian authority require explicit choices for can_access_records, can_pickup, and can_authorize_medical.'
            USING ERRCODE = '23514';
    END IF;

    IF v_new_status != 'verified' AND (
        COALESCE(p_can_access_records, false) = true
        OR COALESCE(p_can_pickup, false) = true
        OR COALESCE(p_can_authorize_medical, false) = true
    ) THEN
        RAISE EXCEPTION 'Unverified, suspended, or revoked guardian links cannot grant active permissions.'
            USING ERRCODE = '23514';
    END IF;

    -- Adult authorization & age-boundary validation
    IF v_new_status = 'verified' THEN
        -- Childhood authority scopes require established minor age (< 18); an arbitrary expiry date is insufficient
        IF v_target_scope IN ('full_legal_guardian', 'primary_caregiver') THEN
            IF v_learner.date_of_birth IS NULL THEN
                RAISE EXCEPTION 'Cannot verify childhood authority scope (%) when learner date_of_birth is unknown; establish learner date_of_birth or record adult_learner_authorized evidence.',
                    v_target_scope
                    USING ERRCODE = '23514';
            END IF;

            IF (v_learner.date_of_birth + interval '18 years') <= CURRENT_DATE THEN
                RAISE EXCEPTION 'Adult learner requires adult_learner_authorized scope with explicit adult authorization evidence.'
                    USING ERRCODE = '23514';
            END IF;
        END IF;

        IF v_target_scope = 'adult_learner_authorized' THEN
            IF v_learner.date_of_birth IS NOT NULL AND (v_learner.date_of_birth + interval '18 years') > CURRENT_DATE THEN
                RAISE EXCEPTION 'Known minor learner cannot be verified with adult_learner_authorized scope.'
                    USING ERRCODE = '23514';
            END IF;

            IF COALESCE(p_adult_authorization_evidence, v_link.adult_authorization_evidence) IS NULL
               OR char_length(btrim(COALESCE(p_adult_authorization_evidence, v_link.adult_authorization_evidence))) < 5 THEN
                RAISE EXCEPTION 'Transition to adult_learner_authorized requires explicit recorded adult_authorization_evidence.'
                    USING ERRCODE = '23514';
            END IF;
        END IF;
    END IF;

    UPDATE lms.guardian_learner_links
    SET status = v_new_status,
        authority_scope = v_target_scope,
        can_access_records = CASE
            WHEN v_new_status != 'verified' OR v_target_scope = 'emergency_only' THEN false
            WHEN p_can_access_records IS NOT NULL THEN p_can_access_records
            -- Already-verified links may keep their prior choice on later decisions
            -- (e.g. modified). First-time verify never reaches here with NULL because
            -- the explicit-choice guard above fails closed; default remains deny.
            WHEN v_link.status = 'verified' THEN can_access_records
            ELSE false
        END,
        can_pickup = CASE
            WHEN v_new_status != 'verified' THEN false
            WHEN p_can_pickup IS NOT NULL THEN p_can_pickup
            WHEN v_link.status = 'verified' THEN can_pickup
            ELSE false
        END,
        can_authorize_medical = CASE
            WHEN v_new_status != 'verified' THEN false
            WHEN p_can_authorize_medical IS NOT NULL THEN p_can_authorize_medical
            WHEN v_link.status = 'verified' THEN can_authorize_medical
            ELSE false
        END,
        verified_at = CASE WHEN v_new_status = 'verified' THEN now() ELSE verified_at END,
        verified_by_account_id = CASE WHEN v_new_status = 'verified' THEN lms.current_account_id() ELSE verified_by_account_id END,
        revoked_at = CASE WHEN v_new_status = 'revoked' THEN now() ELSE NULL END,
        revoked_by_account_id = CASE WHEN v_new_status = 'revoked' THEN lms.current_account_id() ELSE NULL END,
        expires_at = v_target_expires_at,
        adult_authorization_recorded_at = CASE
            WHEN v_new_status = 'verified' AND v_target_scope = 'adult_learner_authorized' THEN COALESCE(adult_authorization_recorded_at, now())
            ELSE adult_authorization_recorded_at
        END,
        adult_authorization_evidence = CASE
            WHEN v_new_status = 'verified' AND v_target_scope = 'adult_learner_authorized' THEN COALESCE(p_adult_authorization_evidence, adult_authorization_evidence)
            ELSE adult_authorization_evidence
        END,
        updated_at = now()
    WHERE id = p_link_id;

    INSERT INTO lms.guardian_authority_checks (
        link_id,
        decision,
        verification_method,
        reviewer_account_id,
        evidence_summary,
        checked_at,
        metadata
    ) VALUES (
        p_link_id,
        p_decision,
        p_verification_method,
        lms.current_account_id(),
        p_evidence_summary,
        now(),
        p_metadata
    ) RETURNING id INTO v_check_id;

    RETURN v_check_id;
END;
$$;

-- 2. Atomic admissions profile linking (keeps identity matching separate from admission)
DROP FUNCTION IF EXISTS lms.link_application_to_profiles(uuid, uuid, uuid, text);
CREATE OR REPLACE FUNCTION lms.link_application_to_profiles(
    p_application_id uuid,
    p_guardian_profile_id uuid,
    p_learner_profile_id uuid,
    p_matching_notes text
)
RETURNS TABLE (
    application_id uuid,
    guardian_profile_id uuid,
    learner_profile_id uuid,
    admitted_at timestamptz
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_app lms.enrolment_applications%ROWTYPE;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;

    IF p_matching_notes IS NULL OR char_length(btrim(p_matching_notes)) < 5 THEN
        RAISE EXCEPTION 'Matching notes and attributable evidence required to link application to profiles.'
            USING ERRCODE = '23514';
    END IF;

    SELECT * INTO v_app
    FROM lms.enrolment_applications
    WHERE id = p_application_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Application % not found.', p_application_id
            USING ERRCODE = 'P0002';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM lms.guardian_profiles WHERE id = p_guardian_profile_id) THEN
        RAISE EXCEPTION 'Guardian profile % does not exist.', p_guardian_profile_id
            USING ERRCODE = 'P0002';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM lms.learner_profiles WHERE id = p_learner_profile_id) THEN
        RAISE EXCEPTION 'Learner profile % does not exist.', p_learner_profile_id
            USING ERRCODE = 'P0002';
    END IF;

    -- Validate guardian-learner link relationship (must exist and not be revoked or suspended)
    IF NOT EXISTS (
        SELECT 1 FROM lms.guardian_learner_links gll
        WHERE gll.guardian_profile_id = p_guardian_profile_id
          AND gll.learner_profile_id = p_learner_profile_id
          AND gll.status IN ('pending_verification', 'verified')
    ) THEN
        RAISE EXCEPTION 'Guardian % and learner % are not associated in guardian_learner_links with an active or pending relationship.',
            p_guardian_profile_id, p_learner_profile_id
            USING ERRCODE = '23514';
    END IF;

    -- Conflicting relinking rejection & safe retry
    IF v_app.matched_guardian_profile_id IS NOT NULL OR v_app.matched_learner_profile_id IS NOT NULL THEN
        IF v_app.matched_guardian_profile_id = p_guardian_profile_id
           AND v_app.matched_learner_profile_id = p_learner_profile_id
        THEN
            IF EXISTS (
                SELECT 1 FROM lms.document_acceptances da
                WHERE da.application_id = p_application_id
                  AND da.guardian_profile_id IS NOT NULL
                  AND da.guardian_profile_id != p_guardian_profile_id
            ) OR EXISTS (
                SELECT 1 FROM lms.guardian_consents gc
                WHERE gc.application_id = p_application_id
                  AND (
                      (gc.guardian_profile_id IS NOT NULL AND gc.guardian_profile_id != p_guardian_profile_id)
                      OR (gc.learner_profile_id IS NOT NULL AND gc.learner_profile_id != p_learner_profile_id)
                  )
            ) THEN
                RAISE EXCEPTION 'Application % has acceptances or consents already linked to a different guardian or learner profile.',
                    p_application_id
                    USING ERRCODE = '23514';
            END IF;

            -- Idempotent retry: ensure any remaining unlinked pre-account records are linked, then return safely
            UPDATE lms.document_acceptances da
            SET guardian_profile_id = p_guardian_profile_id
            WHERE da.application_id = p_application_id
              AND da.guardian_profile_id IS NULL;

            UPDATE lms.guardian_consents gc
            SET guardian_profile_id = p_guardian_profile_id,
                learner_profile_id = p_learner_profile_id
            WHERE gc.application_id = p_application_id
              AND gc.status != 'withdrawn'
              AND (gc.guardian_profile_id IS NULL OR gc.learner_profile_id IS NULL);

            RETURN QUERY
            SELECT p_application_id, p_guardian_profile_id, p_learner_profile_id, v_app.admitted_at;
            RETURN;
        ELSE
            RAISE EXCEPTION 'Application % is already matched to different profiles (guardian %, learner %). Relinking to different profiles is rejected to protect existing family evidence.',
                p_application_id, v_app.matched_guardian_profile_id, v_app.matched_learner_profile_id
                USING ERRCODE = '23514';
        END IF;
    END IF;

    -- Reject conflicting pre-account acceptance or consent profile assignments
    IF EXISTS (
        SELECT 1 FROM lms.document_acceptances da
        WHERE da.application_id = p_application_id
          AND da.guardian_profile_id IS NOT NULL
          AND da.guardian_profile_id != p_guardian_profile_id
    ) OR EXISTS (
        SELECT 1 FROM lms.guardian_consents gc
        WHERE gc.application_id = p_application_id
          AND (
              (gc.guardian_profile_id IS NOT NULL AND gc.guardian_profile_id != p_guardian_profile_id)
              OR (gc.learner_profile_id IS NOT NULL AND gc.learner_profile_id != p_learner_profile_id)
          )
    ) THEN
        RAISE EXCEPTION 'Application % has acceptances or consents already linked to a different guardian or learner profile.',
            p_application_id
            USING ERRCODE = '23514';
    END IF;

    -- Update admissions linking on the application WITHOUT stamping admitted_at (matching != admission)
    UPDATE lms.enrolment_applications ea
    SET matched_guardian_profile_id = p_guardian_profile_id,
        matched_learner_profile_id = p_learner_profile_id
    WHERE ea.id = p_application_id;

    -- Link pre-account document acceptances
    UPDATE lms.document_acceptances da
    SET guardian_profile_id = p_guardian_profile_id
    WHERE da.application_id = p_application_id
      AND da.guardian_profile_id IS NULL;

    -- Link pre-account guardian consents
    UPDATE lms.guardian_consents gc
    SET guardian_profile_id = p_guardian_profile_id,
        learner_profile_id = p_learner_profile_id
    WHERE gc.application_id = p_application_id
      AND (gc.guardian_profile_id IS NULL OR gc.learner_profile_id IS NULL);

    -- Record admissions audit event
    INSERT INTO lms.application_audit_events (
        application_id,
        event_type,
        actor_id,
        detail,
        occurred_at
    ) VALUES (
        p_application_id,
        'reviewed'::lms.application_audit_event_type,
        lms.current_account_id(),
        jsonb_build_object(
            'action', 'profiles_matched',
            'guardian_profile_id', p_guardian_profile_id,
            'learner_profile_id', p_learner_profile_id,
            'notes', p_matching_notes
        ),
        now()
    );

    RETURN QUERY
    SELECT p_application_id, p_guardian_profile_id, p_learner_profile_id, v_app.admitted_at;
    RETURN;
END;
$$;

-- Human admissions decision. Matching profiles does not approve placement, and
-- approval does not insert a class enrolment. admitted_at is stamped only here.
CREATE OR REPLACE FUNCTION lms.record_application_review_decision(
    p_application_id uuid,
    p_decision lms.application_status,
    p_expected_status lms.application_status,
    p_decision_notes text
)
RETURNS TABLE (
    application_id uuid,
    status lms.application_status,
    admitted_at timestamptz
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_app lms.enrolment_applications%ROWTYPE;
    v_admitted_at timestamptz;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;

    IF p_decision_notes IS NULL OR char_length(btrim(p_decision_notes)) < 5 THEN
        RAISE EXCEPTION 'Decision notes are required to record an application review.'
            USING ERRCODE = '23514';
    END IF;

    IF p_decision NOT IN ('under_review', 'approved', 'rejected', 'withdrawn') THEN
        RAISE EXCEPTION 'Review decisions must be under_review, approved, rejected, or withdrawn.'
            USING ERRCODE = '23514';
    END IF;

    SELECT * INTO v_app
    FROM lms.enrolment_applications
    WHERE id = p_application_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Application % not found.', p_application_id
            USING ERRCODE = 'P0002';
    END IF;

    IF v_app.status IS DISTINCT FROM p_expected_status THEN
        RAISE EXCEPTION 'Application status conflict: expected %, found %.',
            p_expected_status, v_app.status
            USING ERRCODE = 'P0001';
    END IF;

    -- Safe replay of the same decision does not write another audit event.
    IF v_app.status = p_decision THEN
        RETURN QUERY
        SELECT p_application_id, v_app.status, v_app.admitted_at;
        RETURN;
    END IF;

    -- A withdrawn application is closed; a family that returns submits a new application.
    IF v_app.status = 'withdrawn' THEN
        RAISE EXCEPTION 'Withdrawn applications are closed and cannot receive further review decisions.'
            USING ERRCODE = '23514';
    END IF;

    IF p_decision = 'approved' AND (
        v_app.matched_guardian_profile_id IS NULL
        OR v_app.matched_learner_profile_id IS NULL
    ) THEN
        RAISE EXCEPTION 'Approval requires matched guardian and learner profiles. Matching does not itself approve placement.'
            USING ERRCODE = '23514';
    END IF;

    -- Qualify through the alias: admitted_at and status are also OUT columns of this function.
    UPDATE lms.enrolment_applications AS ea
    SET status = p_decision,
        reviewed_at = now(),
        admitted_at = CASE
            WHEN p_decision = 'approved' THEN COALESCE(ea.admitted_at, now())
            ELSE NULL
        END,
        admitted_by_account_id = CASE
            WHEN p_decision = 'approved' THEN COALESCE(ea.admitted_by_account_id, lms.current_account_id())
            ELSE NULL
        END
    WHERE ea.id = p_application_id
    RETURNING ea.admitted_at INTO v_admitted_at;

    INSERT INTO lms.application_audit_events (
        application_id,
        event_type,
        actor_id,
        detail,
        occurred_at
    ) VALUES (
        p_application_id,
        'status_changed'::lms.application_audit_event_type,
        lms.current_account_id(),
        jsonb_build_object(
            'action', 'review_decision',
            'from_status', p_expected_status,
            'to_status', p_decision,
            'notes', btrim(p_decision_notes),
            'creates_enrolment', false
        ),
        now()
    );

    RETURN QUERY
    SELECT p_application_id, p_decision, v_admitted_at;
    RETURN;
END;
$$;

-- 3. Controlled account association to guardian profile
CREATE OR REPLACE FUNCTION lms.attach_account_to_guardian_profile(
    p_guardian_profile_id uuid,
    p_account_id uuid,
    p_assignment_notes text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_profile lms.guardian_profiles%ROWTYPE;
    v_acc lms.accounts%ROWTYPE;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;

    IF p_assignment_notes IS NULL OR char_length(btrim(p_assignment_notes)) < 5 THEN
        RAISE EXCEPTION 'Assignment notes required to attach account to guardian profile.'
            USING ERRCODE = '23514';
    END IF;

    SELECT * INTO v_profile
    FROM lms.guardian_profiles
    WHERE id = p_guardian_profile_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Guardian profile % not found.', p_guardian_profile_id
            USING ERRCODE = 'P0002';
    END IF;

    -- Prevent conflicting or unauthorized reassignment
    IF v_profile.account_id IS NOT NULL THEN
        IF v_profile.account_id = p_account_id THEN
            IF v_profile.identity_verified THEN
                UPDATE lms.accounts
                SET guardian_verified = true,
                    updated_at = now()
                WHERE id = p_account_id AND guardian_verified = false;
            END IF;
            RETURN; -- Idempotent retry
        ELSE
            RAISE EXCEPTION 'Guardian profile % is already attached to account %. Reassignment is rejected.',
                p_guardian_profile_id, v_profile.account_id
                USING ERRCODE = '23514';
        END IF;
    END IF;

    SELECT * INTO v_acc
    FROM lms.accounts
    WHERE id = p_account_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Account % not found.', p_account_id
            USING ERRCODE = 'P0002';
    END IF;

    IF v_acc.status != 'active' THEN
        RAISE EXCEPTION 'Cannot attach inactive or pending account % to guardian profile.', p_account_id
            USING ERRCODE = '23514';
    END IF;

    -- Check account is not already attached to another guardian profile
    IF EXISTS (SELECT 1 FROM lms.guardian_profiles WHERE account_id = p_account_id AND id != p_guardian_profile_id) THEN
        RAISE EXCEPTION 'Account % is already attached to another guardian profile.', p_account_id
            USING ERRCODE = '23514';
    END IF;

    -- Never treat a guardian and their linked child/learner as the same account holder
    IF EXISTS (
        SELECT 1
        FROM lms.guardian_learner_links gll
        JOIN lms.learner_profiles lp ON lp.id = gll.learner_profile_id
        WHERE gll.guardian_profile_id = p_guardian_profile_id
          AND lp.account_id = p_account_id
    ) THEN
        RAISE EXCEPTION 'Account % belongs to a learner linked to guardian profile %; a parent/guardian and child cannot share the same account.',
            p_account_id, p_guardian_profile_id
            USING ERRCODE = '23514';
    END IF;

    UPDATE lms.guardian_profiles
    SET account_id = p_account_id,
        updated_at = now()
    WHERE id = p_guardian_profile_id;

    IF v_profile.identity_verified THEN
        UPDATE lms.accounts
        SET guardian_verified = true,
            updated_at = now()
        WHERE id = p_account_id;
    END IF;

    -- Attach existing pre-account document acceptances
    UPDATE lms.document_acceptances
    SET account_id = p_account_id
    WHERE guardian_profile_id = p_guardian_profile_id
      AND account_id IS NULL;

    INSERT INTO lms.identity_audit_events (
        event_type,
        actor_account_id,
        target_account_id,
        detail
    ) VALUES (
        'account_status_changed'::lms.identity_audit_event_type,
        lms.current_account_id(),
        p_account_id,
        jsonb_build_object(
            'action', 'account_attached_to_guardian_profile',
            'guardian_profile_id', p_guardian_profile_id,
            'notes', p_assignment_notes
        )
    );
END;
$$;

-- 4. Controlled account association to learner profile
CREATE OR REPLACE FUNCTION lms.attach_account_to_learner_profile(
    p_learner_profile_id uuid,
    p_account_id uuid,
    p_assignment_notes text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_profile lms.learner_profiles%ROWTYPE;
    v_acc lms.accounts%ROWTYPE;
BEGIN
    IF NOT lms.is_verified_administrator() THEN
        RAISE EXCEPTION 'Unauthorized: global administrator with AAL2 assurance required.'
            USING ERRCODE = '42501';
    END IF;

    IF p_assignment_notes IS NULL OR char_length(btrim(p_assignment_notes)) < 5 THEN
        RAISE EXCEPTION 'Assignment notes required to attach account to learner profile.'
            USING ERRCODE = '23514';
    END IF;

    SELECT * INTO v_profile
    FROM lms.learner_profiles
    WHERE id = p_learner_profile_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Learner profile % not found.', p_learner_profile_id
            USING ERRCODE = 'P0002';
    END IF;

    -- Prevent conflicting or unauthorized reassignment
    IF v_profile.account_id IS NOT NULL THEN
        IF v_profile.account_id = p_account_id THEN
            RETURN; -- Idempotent retry
        ELSE
            RAISE EXCEPTION 'Learner profile % is already attached to account %. Reassignment is rejected.',
                p_learner_profile_id, v_profile.account_id
                USING ERRCODE = '23514';
        END IF;
    END IF;

    SELECT * INTO v_acc
    FROM lms.accounts
    WHERE id = p_account_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Account % not found.', p_account_id
            USING ERRCODE = 'P0002';
    END IF;

    IF v_acc.status != 'active' THEN
        RAISE EXCEPTION 'Cannot attach inactive or pending account % to learner profile.', p_account_id
            USING ERRCODE = '23514';
    END IF;

    IF EXISTS (SELECT 1 FROM lms.learner_profiles WHERE account_id = p_account_id AND id != p_learner_profile_id) THEN
        RAISE EXCEPTION 'Account % is already attached to another learner profile.', p_account_id
            USING ERRCODE = '23514';
    END IF;

    -- Never treat a guardian and their linked child/learner as the same account holder
    IF EXISTS (
        SELECT 1
        FROM lms.guardian_learner_links gll
        JOIN lms.guardian_profiles gp ON gp.id = gll.guardian_profile_id
        WHERE gll.learner_profile_id = p_learner_profile_id
          AND gp.account_id = p_account_id
    ) THEN
        RAISE EXCEPTION 'Account % belongs to a guardian linked to learner profile %; a parent/guardian and child cannot share the same account.',
            p_account_id, p_learner_profile_id
            USING ERRCODE = '23514';
    END IF;

    UPDATE lms.learner_profiles
    SET account_id = p_account_id,
        updated_at = now()
    WHERE id = p_learner_profile_id;

    INSERT INTO lms.identity_audit_events (
        event_type,
        actor_account_id,
        target_account_id,
        detail
    ) VALUES (
        'account_status_changed'::lms.identity_audit_event_type,
        lms.current_account_id(),
        p_account_id,
        jsonb_build_object(
            'action', 'account_attached_to_learner_profile',
            'learner_profile_id', p_learner_profile_id,
            'notes', p_assignment_notes
        )
    );
END;
$$;

-- 5. Programmatic consent withdrawal
CREATE OR REPLACE FUNCTION lms.withdraw_guardian_consent(
    p_consent_id uuid,
    p_withdrawal_reason text DEFAULT NULL
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = lms, pg_temp
AS $$
DECLARE
    v_consent lms.guardian_consents%ROWTYPE;
    v_clean_reason text;
BEGIN
    v_clean_reason := NULLIF(btrim(p_withdrawal_reason), '');

    SELECT * INTO v_consent
    FROM lms.guardian_consents
    WHERE id = p_consent_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Consent record % not found.', p_consent_id
            USING ERRCODE = 'P0002';
    END IF;

    -- Caller authorization: must be either the verified guardian of this learner or verified administrator
    IF (
        lms.is_verified_administrator()
        OR (
            v_consent.guardian_profile_id = lms.current_guardian_profile_id()
            AND lms.has_verified_guardian_authority(v_consent.learner_profile_id)
        )
    ) IS NOT TRUE THEN
        RAISE EXCEPTION 'Unauthorized: only verified guardian with active record authority or administrator may withdraw consent.'
            USING ERRCODE = '42501';
    END IF;

    IF v_consent.status = 'withdrawn' THEN
        -- Idempotent repeated withdrawal: already withdrawn, return safely without duplicating events
        RETURN;
    END IF;

    IF v_consent.status != 'granted' THEN
        RAISE EXCEPTION 'Only granted consent can be withdrawn (current status: %).', v_consent.status
            USING ERRCODE = '23514';
    END IF;

    UPDATE lms.guardian_consents
    SET status = 'withdrawn',
        withdrawn_at = now(),
        withdrawal_reason = v_clean_reason
    WHERE id = p_consent_id;
END;
$$;

-- Revoke execute from public
REVOKE ALL ON FUNCTION lms.current_active_account_id() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.is_verified_administrator() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.current_guardian_profile_id() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.current_learner_profile_id() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.has_verified_guardian_authority(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.record_guardian_authority_decision(uuid, lms.authority_check_decision, text, text, lms.guardian_authority_scope, boolean, boolean, boolean, timestamptz, text, jsonb, date) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.link_application_to_profiles(uuid, uuid, uuid, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.record_application_review_decision(uuid, lms.application_status, lms.application_status, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.attach_account_to_guardian_profile(uuid, uuid, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.attach_account_to_learner_profile(uuid, uuid, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.withdraw_guardian_consent(uuid, text) FROM PUBLIC;

-- Explicitly revoke public and runtime role execution from trigger helpers
REVOKE ALL ON FUNCTION lms.verify_document_version_integrity() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.prevent_consent_purpose_semantic_change() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.verify_document_acceptance_consistency() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.on_guardian_consent_status_change() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.on_guardian_consent_insert() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.enforce_guardian_link_audit_path() FROM PUBLIC;
REVOKE ALL ON FUNCTION lms.verify_guardian_consent_consistency() FROM PUBLIC;

-- Grant execute to portal role
GRANT EXECUTE ON FUNCTION lms.current_active_account_id() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.is_verified_administrator() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.current_guardian_profile_id() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.current_learner_profile_id() TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.has_verified_guardian_authority(uuid) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.record_guardian_authority_decision(uuid, lms.authority_check_decision, text, text, lms.guardian_authority_scope, boolean, boolean, boolean, timestamptz, text, jsonb, date) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.link_application_to_profiles(uuid, uuid, uuid, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.record_application_review_decision(uuid, lms.application_status, lms.application_status, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.attach_account_to_guardian_profile(uuid, uuid, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.attach_account_to_learner_profile(uuid, uuid, text) TO lms_portal;
GRANT EXECUTE ON FUNCTION lms.withdraw_guardian_consent(uuid, text) TO lms_portal;

-- ─── role grants ───────────────────────────────────────────────────────────
-- Least privilege enforcement:
--   • lms_api: Zero read access to family profiles, learner profiles, relationships, checks, acceptances or consents.
--     Has SELECT on published legal documents and active consent purposes.
--     Has scoped INSERT on document_acceptances and guardian_consents strictly bound to current request key.
--   • lms_portal: Column-level UPDATE grants protect administrative fields and identity facts.

GRANT SELECT ON lms.legal_documents TO lms_api;
GRANT SELECT ON lms.legal_document_versions TO lms_api;
GRANT SELECT ON lms.consent_purposes TO lms_api;

GRANT INSERT (
    document_version_id,
    application_id,
    signer_name,
    signer_email,
    signer_ip_hash,
    signer_user_agent_summary,
    acceptance_context
) ON lms.document_acceptances TO lms_api;

GRANT INSERT (
    purpose_id,
    document_version_id,
    application_id,
    status,
    signer_name,
    signer_email,
    signer_ip_hash,
    signer_user_agent_summary,
    audit_metadata
) ON lms.guardian_consents TO lms_api;

-- lms_portal grants
GRANT SELECT, INSERT ON lms.guardian_profiles TO lms_portal;
GRANT UPDATE (
    first_name,
    last_name,
    email,
    phone,
    alternative_phone,
    preferred_contact_channel,
    notes
) ON lms.guardian_profiles TO lms_portal;

GRANT SELECT, INSERT ON lms.learner_profiles TO lms_portal;
GRANT UPDATE (
    first_name,
    last_name,
    preferred_name,
    gender,
    emergency_contact_notes,
    support_needs_notes
) ON lms.learner_profiles TO lms_portal;

GRANT SELECT, INSERT ON lms.guardian_learner_links TO lms_portal;
GRANT UPDATE (
    relationship,
    is_primary_contact,
    notes
) ON lms.guardian_learner_links TO lms_portal;

GRANT SELECT ON lms.guardian_authority_checks TO lms_portal;

GRANT SELECT, INSERT, UPDATE ON lms.legal_documents TO lms_portal;
GRANT SELECT, INSERT, UPDATE ON lms.legal_document_versions TO lms_portal;
GRANT SELECT, INSERT, UPDATE ON lms.consent_purposes TO lms_portal;

GRANT SELECT, INSERT (
    document_version_id,
    application_id,
    account_id,
    guardian_profile_id,
    signer_name,
    signer_email,
    signer_ip_hash,
    signer_user_agent_summary,
    acceptance_context
) ON lms.document_acceptances TO lms_portal;

GRANT SELECT, INSERT (
    purpose_id,
    document_version_id,
    application_id,
    guardian_profile_id,
    learner_profile_id,
    status,
    signer_name,
    signer_email,
    signer_ip_hash,
    signer_user_agent_summary,
    audit_metadata
) ON lms.guardian_consents TO lms_portal;

GRANT UPDATE (
    status,
    withdrawal_reason
) ON lms.guardian_consents TO lms_portal;

GRANT SELECT ON lms.consent_events TO lms_portal;
GRANT SELECT, INSERT, UPDATE ON lms.portal_mutation_receipts TO lms_portal;
GRANT SELECT ON lms.enrolment_applications TO lms_portal;
GRANT SELECT ON lms.application_audit_events TO lms_portal;
GRANT SELECT ON lms.accounts TO lms_portal;
GRANT SELECT ON lms.account_role_assignments TO lms_portal;
GRANT SELECT ON lms.programs TO lms_portal;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA lms TO lms_portal;

-- ─── row-level security ────────────────────────────────────────────────────

ALTER TABLE lms.guardian_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.learner_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.guardian_learner_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.guardian_authority_checks ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.legal_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.legal_document_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.consent_purposes ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.document_acceptances ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.guardian_consents ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.consent_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE lms.portal_mutation_receipts ENABLE ROW LEVEL SECURITY;

-- 1. legal_documents policies
CREATE POLICY legal_documents_api_select ON lms.legal_documents
    FOR SELECT TO lms_api
    USING (true);

CREATE POLICY legal_documents_portal_select ON lms.legal_documents
    FOR SELECT TO lms_portal
    USING (true);

CREATE POLICY legal_documents_admin_all ON lms.legal_documents
    FOR ALL TO lms_portal
    USING (lms.is_verified_administrator())
    WITH CHECK (lms.is_verified_administrator());

-- 2. legal_document_versions policies
CREATE POLICY legal_document_versions_api_select ON lms.legal_document_versions
    FOR SELECT TO lms_api
    USING (is_active = true AND published_at IS NOT NULL AND (effective_from IS NULL OR now() >= effective_from) AND (effective_to IS NULL OR now() < effective_to));

CREATE POLICY legal_document_versions_portal_select ON lms.legal_document_versions
    FOR SELECT TO lms_portal
    USING (
        (is_active = true AND published_at IS NOT NULL)
        OR lms.is_verified_administrator()
        -- Preserves authorized access to historical versions referenced by existing acceptances
        OR EXISTS (
            SELECT 1 FROM lms.document_acceptances a
            WHERE a.document_version_id = lms.legal_document_versions.id
              AND (
                  a.account_id = lms.current_active_account_id()
                  OR a.guardian_profile_id = lms.current_guardian_profile_id()
              )
        )
        -- Preserves authorized access to historical versions referenced by existing consents
        OR EXISTS (
            SELECT 1 FROM lms.guardian_consents c
            WHERE c.document_version_id = lms.legal_document_versions.id
              AND (
                  c.guardian_profile_id = lms.current_guardian_profile_id()
                  OR (c.learner_profile_id IS NOT NULL AND c.learner_profile_id = lms.current_learner_profile_id())
              )
        )
    );

CREATE POLICY legal_document_versions_admin_all ON lms.legal_document_versions
    FOR ALL TO lms_portal
    USING (lms.is_verified_administrator())
    WITH CHECK (lms.is_verified_administrator());

-- 3. consent_purposes policies
CREATE POLICY consent_purposes_api_select ON lms.consent_purposes
    FOR SELECT TO lms_api
    USING (is_active = true);

CREATE POLICY consent_purposes_portal_select ON lms.consent_purposes
    FOR SELECT TO lms_portal
    USING (true);

CREATE POLICY consent_purposes_admin_all ON lms.consent_purposes
    FOR ALL TO lms_portal
    USING (lms.is_verified_administrator())
    WITH CHECK (lms.is_verified_administrator());

-- 4. guardian_profiles policies
CREATE POLICY guardian_profiles_portal_select ON lms.guardian_profiles
    FOR SELECT TO lms_portal
    USING (
        account_id = lms.current_active_account_id()
        OR lms.is_verified_administrator()
    );

CREATE POLICY guardian_profiles_portal_insert ON lms.guardian_profiles
    FOR INSERT TO lms_portal
    WITH CHECK (
        (
            account_id = lms.current_active_account_id()
            AND identity_verified = false
            AND identity_verified_at IS NULL
            AND verified_by_account_id IS NULL
        )
        OR lms.is_verified_administrator()
    );

CREATE POLICY guardian_profiles_portal_update ON lms.guardian_profiles
    FOR UPDATE TO lms_portal
    USING (
        account_id = lms.current_active_account_id()
        OR lms.is_verified_administrator()
    )
    WITH CHECK (
        account_id = lms.current_active_account_id()
        OR lms.is_verified_administrator()
    );

-- 5. learner_profiles policies
CREATE POLICY learner_profiles_portal_select ON lms.learner_profiles
    FOR SELECT TO lms_portal
    USING (
        account_id = lms.current_active_account_id()
        OR lms.has_verified_guardian_authority(id)
        OR lms.is_verified_administrator()
    );

CREATE POLICY learner_profiles_portal_insert ON lms.learner_profiles
    FOR INSERT TO lms_portal
    WITH CHECK (lms.is_verified_administrator());

CREATE POLICY learner_profiles_portal_update ON lms.learner_profiles
    FOR UPDATE TO lms_portal
    USING (
        lms.has_verified_guardian_authority(id)
        OR lms.is_verified_administrator()
    )
    WITH CHECK (
        lms.has_verified_guardian_authority(id)
        OR lms.is_verified_administrator()
    );

-- 6. guardian_learner_links policies
CREATE POLICY guardian_learner_links_portal_select ON lms.guardian_learner_links
    FOR SELECT TO lms_portal
    USING (
        guardian_profile_id = lms.current_guardian_profile_id()
        OR (learner_profile_id IS NOT NULL AND learner_profile_id = lms.current_learner_profile_id())
        OR lms.is_verified_administrator()
    );

-- Strict enforcement: all links created via portal must start as pending_verification
CREATE POLICY guardian_learner_links_portal_insert ON lms.guardian_learner_links
    FOR INSERT TO lms_portal
    WITH CHECK (
        status = 'pending_verification'
        AND verified_at IS NULL
        AND verified_by_account_id IS NULL
        AND revoked_at IS NULL
        AND revoked_by_account_id IS NULL
        AND adult_authorization_recorded_at IS NULL
        AND adult_authorization_evidence IS NULL
        AND can_access_records = false
        AND can_pickup = false
        AND can_authorize_medical = false
        AND (
            guardian_profile_id = lms.current_guardian_profile_id()
            OR lms.is_verified_administrator()
        )
    );

CREATE POLICY guardian_learner_links_portal_update ON lms.guardian_learner_links
    FOR UPDATE TO lms_portal
    USING (
        guardian_profile_id = lms.current_guardian_profile_id()
        OR lms.is_verified_administrator()
    )
    WITH CHECK (
        guardian_profile_id = lms.current_guardian_profile_id()
        OR lms.is_verified_administrator()
    );

-- 7. guardian_authority_checks policies
CREATE POLICY guardian_authority_checks_portal_select ON lms.guardian_authority_checks
    FOR SELECT TO lms_portal
    USING (lms.is_verified_administrator());

-- 8. document_acceptances policies
CREATE POLICY document_acceptances_api_insert ON lms.document_acceptances
    FOR INSERT TO lms_api
    WITH CHECK (
        application_id IS NOT NULL
        AND account_id IS NULL
        AND guardian_profile_id IS NULL
        -- Strictly bound to current request key scope
        AND EXISTS (
            SELECT 1 FROM lms.enrolment_applications a
            WHERE a.id = application_id
              AND a.idempotency_key = lms.current_request_key()
        )
        -- Strictly eligible, published document version
        AND EXISTS (
            SELECT 1 FROM lms.legal_document_versions v
            WHERE v.id = document_version_id
              AND v.is_active = true
              AND v.published_at IS NOT NULL
              AND (v.effective_from IS NULL OR now() >= v.effective_from)
              AND (v.effective_to IS NULL OR now() < v.effective_to)
        )
    );

CREATE POLICY document_acceptances_portal_select ON lms.document_acceptances
    FOR SELECT TO lms_portal
    USING (
        account_id = lms.current_active_account_id()
        OR guardian_profile_id = lms.current_guardian_profile_id()
        OR lms.is_verified_administrator()
    );

CREATE POLICY document_acceptances_portal_insert ON lms.document_acceptances
    FOR INSERT TO lms_portal
    WITH CHECK (
        (
            EXISTS (
                SELECT 1 FROM lms.legal_document_versions v
                WHERE v.id = document_version_id
                  AND v.is_active = true
                  AND v.published_at IS NOT NULL
                  AND (v.effective_from IS NULL OR now() >= v.effective_from)
                  AND (v.effective_to IS NULL OR now() < v.effective_to)
            )
            AND application_id IS NULL
            AND (account_id IS NOT NULL OR guardian_profile_id IS NOT NULL)
            AND (account_id IS NULL OR account_id = lms.current_active_account_id())
            AND (guardian_profile_id IS NULL OR guardian_profile_id = lms.current_guardian_profile_id())
        )
        OR lms.is_verified_administrator()
    );

-- 9. guardian_consents policies
CREATE POLICY guardian_consents_api_insert ON lms.guardian_consents
    FOR INSERT TO lms_api
    WITH CHECK (
        application_id IS NOT NULL
        AND guardian_profile_id IS NULL
        AND learner_profile_id IS NULL
        AND status IN ('granted', 'denied')
        -- Strictly bound to current request key scope
        AND EXISTS (
            SELECT 1 FROM lms.enrolment_applications a
            WHERE a.id = application_id
              AND a.idempotency_key = lms.current_request_key()
        )
        -- Document version must be active, published, and bind to the purpose
        AND EXISTS (
            SELECT 1 FROM lms.consent_purposes p
            JOIN lms.legal_document_versions v
              ON v.id = document_version_id
             AND v.document_id = p.document_id
            WHERE p.id = purpose_id
              AND p.is_active = true
              AND v.is_active = true
              AND v.published_at IS NOT NULL
              AND (v.effective_from IS NULL OR now() >= v.effective_from)
              AND (v.effective_to IS NULL OR now() < v.effective_to)
        )
    );

CREATE POLICY guardian_consents_portal_select ON lms.guardian_consents
    FOR SELECT TO lms_portal
    USING (
        guardian_profile_id = lms.current_guardian_profile_id()
        OR (learner_profile_id IS NOT NULL AND learner_profile_id = lms.current_learner_profile_id())
        OR lms.is_verified_administrator()
    );

CREATE POLICY guardian_consents_portal_insert ON lms.guardian_consents
    FOR INSERT TO lms_portal
    WITH CHECK (
        (
            status IN ('granted', 'denied')
            AND EXISTS (
                SELECT 1 FROM lms.consent_purposes p
                JOIN lms.legal_document_versions v
                  ON v.id = document_version_id
                 AND v.document_id = p.document_id
                WHERE p.id = purpose_id
                  AND p.is_active = true
                  AND v.is_active = true
                  AND v.published_at IS NOT NULL
                  AND (v.effective_from IS NULL OR now() >= v.effective_from)
                  AND (v.effective_to IS NULL OR now() < v.effective_to)
            )
            AND application_id IS NULL
            AND guardian_profile_id = lms.current_guardian_profile_id()
            AND learner_profile_id IS NOT NULL
            AND lms.has_verified_guardian_authority(learner_profile_id)
        )
        OR lms.is_verified_administrator()
    );

CREATE POLICY guardian_consents_portal_update ON lms.guardian_consents
    FOR UPDATE TO lms_portal
    USING (
        (
            guardian_profile_id = lms.current_guardian_profile_id()
            AND lms.has_verified_guardian_authority(learner_profile_id)
        )
        OR lms.is_verified_administrator()
    )
    WITH CHECK (
        (
            guardian_profile_id = lms.current_guardian_profile_id()
            AND lms.has_verified_guardian_authority(learner_profile_id)
        )
        OR lms.is_verified_administrator()
    );

-- 10. consent_events policies
CREATE POLICY consent_events_portal_select ON lms.consent_events
    FOR SELECT TO lms_portal
    USING (
        lms.is_verified_administrator()
        OR EXISTS (
            SELECT 1 FROM lms.guardian_consents c
            WHERE c.id = consent_id
              AND (
                  c.guardian_profile_id = lms.current_guardian_profile_id()
                  OR (c.learner_profile_id IS NOT NULL AND c.learner_profile_id = lms.current_learner_profile_id())
              )
        )
    );

-- 11. identity_audit_events administrator policy for family profile & attachment auditing
CREATE POLICY identity_audit_admin_all ON lms.identity_audit_events
    FOR ALL TO lms_portal
    USING (lms.is_verified_administrator())
    WITH CHECK (
        lms.is_verified_administrator()
        AND actor_account_id = lms.current_account_id()
        AND event_type != 'account_bootstrapped_admin'
    );

-- 12. portal_mutation_receipts policy (account-scoped command receipt idempotency)
CREATE POLICY portal_mutation_receipts_portal_all ON lms.portal_mutation_receipts
    FOR ALL TO lms_portal
    USING (account_id = lms.current_account_id())
    WITH CHECK (account_id = lms.current_account_id());

-- 13. administrator portal read policies for core LMS objects
CREATE POLICY programs_portal_select ON lms.programs
    FOR SELECT TO lms_portal
    USING (status = 'published' OR lms.is_verified_administrator());

CREATE POLICY applications_portal_select ON lms.enrolment_applications
    FOR SELECT TO lms_portal
    USING (lms.is_verified_administrator());

CREATE POLICY application_audit_portal_select ON lms.application_audit_events
    FOR SELECT TO lms_portal
    USING (lms.is_verified_administrator());

CREATE POLICY accounts_portal_admin_select ON lms.accounts
    FOR SELECT TO lms_portal
    USING (lms.is_verified_administrator());

CREATE POLICY account_roles_portal_admin_select ON lms.account_role_assignments
    FOR SELECT TO lms_portal
    USING (lms.is_verified_administrator());

-- ─── seed institutional legal documents & consent purposes ─────────────────

-- Seed institutional legal document definitions
INSERT INTO lms.legal_documents (
    slug,
    document_type,
    title,
    description,
    is_required
) VALUES
(
    'terms-of-service',
    'terms_of_service',
    'Institutional Terms of Service',
    'Governs program enrolment, fee schedules, code of conduct, and academic attendance policies.',
    true
),
(
    'privacy-notice',
    'privacy_notice',
    'Learner & Guardian Privacy Notice',
    'Data protection compliance notice detailing collection, use, retention, and Kenya DPA (2019) rights.',
    true
),
(
    'learner-enrolment-declaration',
    'learner_enrolment_declaration',
    'Applicant Enrolment Declaration',
    'Accuracy declaration and program placement acknowledgement agreed at application submission.',
    true
),
(
    'promotional-photography-consent',
    'promotional_photography_consent',
    'Promotional Photography & Media Consent',
    'Optional guardian permission for student showcase, website media and class robotics photography.',
    false
),
(
    'medical-authorization',
    'medical_authorization',
    'Emergency Medical Treatment Authorization',
    'Parental authorization for immediate first aid and emergency medical transport during in-person camps.',
    false
);

-- Seed Version 1 of the established Applicant Declaration (Published & Active with current server timestamp)
INSERT INTO lms.legal_document_versions (
    document_id,
    version_number,
    content_text,
    content_sha256,
    published_at,
    effective_from,
    is_active
) VALUES (
    (SELECT id FROM lms.legal_documents WHERE slug = 'learner-enrolment-declaration'),
    1,
    'I confirm that the information provided is accurate and I consent to Jjenga Code processing this application. I understand my child''s participation is subject to review and placement availability.',
    '7af1f5a52f2573ba1271e32a4a13ec1e5202d2b6827d37b5769d225f54e15c33',
    now(),
    now(),
    true
);

-- Seed Unpublished Draft Placeholders for remaining documents (Operator input required)
INSERT INTO lms.legal_document_versions (
    document_id,
    version_number,
    content_text,
    content_sha256,
    published_at,
    effective_from,
    is_active
) VALUES
(
    (SELECT id FROM lms.legal_documents WHERE slug = 'terms-of-service'),
    1,
    '[UNPUBLISHED DRAFT: Pending operator legal review. Standard institutional terms covering code of conduct, course schedules, and payment terms must be provided and approved by counsel before publication.]',
    '5e6479e89b8931c8b446da1efde1b2fc12d40f3a22ae043443184cab84455343',
    NULL,
    NULL,
    false
),
(
    (SELECT id FROM lms.legal_documents WHERE slug = 'privacy-notice'),
    1,
    '[UNPUBLISHED DRAFT: Pending operator legal review. Statutory data processing principles under the Data Protection Act (2019) must be supplied and confirmed by legal counsel before publication.]',
    'e0da2ca834fa75148347b2d7abfd5c9e0fdef169da17983007d5e599aa257876',
    NULL,
    NULL,
    false
),
(
    (SELECT id FROM lms.legal_documents WHERE slug = 'promotional-photography-consent'),
    1,
    '[UNPUBLISHED DRAFT: Pending operator input. Specific media and likeness consent language must be approved before publishing optional promotional photography agreements.]',
    '50cbc388a584065753f19b775ca2c28071c606ed006635ee07d3222d8dbf6942',
    NULL,
    NULL,
    false
),
(
    (SELECT id FROM lms.legal_documents WHERE slug = 'medical-authorization'),
    1,
    '[UNPUBLISHED DRAFT: Pending operator medical & emergency protocol review. Emergency medical authorization wording for camp venues must be approved before publication.]',
    '5dba76fe6799dde65df2589a06b1f131412634424641c7d21eeeb23ce604aa13',
    NULL,
    NULL,
    false
);

-- Seed defined processing and consent purposes bound to covering legal documents
INSERT INTO lms.consent_purposes (
    code,
    category,
    document_id,
    title,
    description,
    is_mandatory,
    default_opt_in
) VALUES
(
    'app_processing',
    'core_program_participation',
    (SELECT id FROM lms.legal_documents WHERE slug = 'learner-enrolment-declaration'),
    'Application Processing & Placement',
    'Processing applicant details, assessing eligibility, managing waitlists, and allocating classroom seats.',
    true,
    false
),
(
    'terms_compliance',
    'terms_and_conditions',
    (SELECT id FROM lms.legal_documents WHERE slug = 'terms-of-service'),
    'Terms of Service Compliance',
    'Agreement to academic, attendance, payment, safety, and operational standards of Jjenga Code.',
    true,
    false
),
(
    'privacy_acknowledgement',
    'privacy_notice',
    (SELECT id FROM lms.legal_documents WHERE slug = 'privacy-notice'),
    'Privacy Notice Acknowledgement',
    'Acknowledgement of privacy practices, rights of access/rectification, and data handling under Kenya law.',
    true,
    false
),
(
    'medical_treatment',
    'emergency_medical_treatment',
    (SELECT id FROM lms.legal_documents WHERE slug = 'medical-authorization'),
    'Emergency Medical Care & First Aid',
    'Authorization for staff to administer basic first aid and arrange emergency care if parent is unreachable.',
    false,
    false
),
(
    'photo_publication',
    'promotional_photography_and_media',
    (SELECT id FROM lms.legal_documents WHERE slug = 'promotional-photography-consent'),
    'Promotional Media & Showcase Photography',
    'Optional permission to capture and publish student projects, coding showcases, and class photography.',
    false,
    false
),
(
    'learning_feedback',
    'learning_analytics_and_feedback',
    (SELECT id FROM lms.legal_documents WHERE slug = 'learner-enrolment-declaration'),
    'Educational Progress & Formative Feedback',
    'Recording teacher qualitative observations, project submissions, and code revision progress.',
    true,
    false
);

COMMIT;
