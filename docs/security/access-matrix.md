# Access matrix

All portal entries require an authenticated session, an approved LMS account (`status = 'active'`),
assigned roles in `lms.account_role_assignments`, and record-level checks.

| Actor | Required assurance | Intended scope |
| --- | --- | --- |
| Unauthenticated visitor | None (`lms_api` database role) | Published program catalogue (`GET /api/v1/programs`), published legal documents (`GET /api/v1/documents*`), and transactional idempotent enrolment application submission (`POST /api/v1/programs/{slug}/applications`) |
| Pending / unapproved identity | Authenticated session (`aal1`) | Limited status context only (`GET /api/v1/me` with `access_state = "pending_approval"` and `allowed_capabilities = []`) and sign-out |
| Administrator (pre-MFA) | Authenticated session (`aal1`) + active `administrator` role | Limited MFA prompt context (`GET /api/v1/me` with `access_state = "mfa_required"`), TOTP enrolment/verification (`POST /api/v1/auth/mfa/totp/*`), and sign-out |
| Administrator (MFA-verified) | Authenticated session (`aal2`) + active `administrator` role | Protected administrator portal entry (`GET /api/v1/admin/entry`), family/learner profile & authority management (`/api/v1/admin/guardians*`, `/api/v1/admin/learners*`, `/api/v1/admin/guardian-learner-links*`), application profile matching (`/api/v1/admin/applications/{id}/profile-match`), and consent/acceptance inspection (`/api/v1/admin/consents`, `/api/v1/admin/document-acceptances`) |
| Teacher | Authenticated session + active `teacher` role | Assigned classes/learners and authorized content/assessment workflows (future milestone) |
| Learner | Authenticated session + active `learner` role | Own learner profile and consent history (`GET /api/v1/me/family`, `GET /api/v1/me/learners/{id}`, `GET /api/v1/me/consents`, `GET /api/v1/me/document-versions/{id}`, `POST /api/v1/me/document-acceptances`); cannot invoke guardian consent grant/withdrawal mutations |
| Parent/guardian | Authenticated session + active `parent` role (`guardian_verified = true` for `parent:portal:access`) | Own guardian profile, relationships, learner profiles strictly within current verified authority (`/api/v1/me/family`, `/api/v1/me/learners/{id}`), and explicit document acceptance, consent grant/denial, and withdrawal workflows (`/api/v1/me/document-acceptances`, `/api/v1/me/consents*`) |

## Enforcement rules

1. **Identity is not approval:** Validating a Supabase Auth user never grants portal capabilities automatically. Unmapped users default to `pending_approval`. Suspended or revoked accounts are denied access immediately.
2. **Separate verification flags:** `email_verified` (from the identity provider) and `guardian_verified` (from LMS administrative verification) are distinct columns on `lms.accounts`.
3. **Server-verified MFA:** Administrator access requires `aal2` verified server-side from the provider session and stored on `lms.application_sessions`. Client-supplied flags are never trusted.
4. **Database role separation & transaction-local RLS:**
   - Public endpoints connect as `lms_fastapi` and execute `SET ROLE lms_api`.
   - Portal/identity endpoints connect as `lms_portal_fastapi` and execute `SET ROLE lms_portal`.
   - Both roles are `NOSUPERUSER NOBYPASSRLS`. Every portal transaction sets transaction-local scope variables (`lms.session_token_hash`, `lms.account_id`, `lms.supabase_user_id`, `lms.rate_limit_key`) with `is_local = true`, which PostgreSQL clears automatically at `COMMIT` or `ROLLBACK`.
   - `lms_portal` has no `INSERT` grant on `lms.account_role_assignments` and cannot update `lms.accounts.status` or `approved_at`.
5. **Family foundation & guardian authority:**
   - **Authoritative vs snapshot data:** `lms.guardian_profiles` and `lms.learner_profiles` are authoritative ongoing records. `lms.enrolment_applications` preserves submitted snapshot data.
   - **Link-level authority:** `accounts.guardian_verified` indicates general verified guardian standing but does NOT grant access to all learners. Access to learner records requires an explicit verified record in `lms.guardian_learner_links` with `status = 'verified'` and `can_access_records = true`.
   - **No automated linking:** Relationships are never automatically established based solely on matching emails, names, or surnames.
   - **Minor-to-adult transition:** At 18, childhood authority does not automatically grant unrestricted adult access; authority scope distinguishes `full_legal_guardian` from `adult_learner_authorized`.
   - **Learner account decoupling:** Learner profiles can exist without an authentication account. When provisioned, a 1:1 unique constraint ensures one login cannot be assigned to multiple learners.
6. **Document versioning & consent evidence:**
   - Legal documents have immutable versioned text (`lms.legal_document_versions`) with SHA-256 integrity hashes.
   - Anonymous applicant submissions record traceable consent evidence linked to `application_id`. Later account linking preserves original acceptance history.
   - Child-specific consent decisions and withdrawals (`lms.guardian_consents`) are recorded with reasons, timestamps, and an append-only audit trail (`lms.consent_events`).
   - Public runtime role `lms_api` has zero read access to personal family and consent records, but can read published legal documents and insert anonymous application consent records.
