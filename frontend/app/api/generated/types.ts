// Generated from contracts/api/v1/openapi.json. Run npm run contracts:generate.
export interface paths {
    "/api/v1/admin/accounts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List active accounts eligible for profile attachment
         * @description Return active accounts that can be associated with a verified guardian or learner profile.
         */
        get: operations["listAdminAccounts"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/applications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List enrolment applications for administrative review
         * @description Return a paginated list of enrolment applications for administrative review.
         */
        get: operations["listAdminApplications"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/applications/{application_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get complete enrolment application details for review
         * @description Return detailed application submission data, matched profiles, and legal records.
         */
        get: operations["getAdminApplicationDetail"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/applications/{application_id}/enrolment": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Enrol the learner from an approved application into a class */
        post: operations["enrolAdminApplicationInClass"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/applications/{application_id}/profile-match": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Match an enrolment application to permanent guardian and learner profiles
         * @description Link an enrolment application and its pre-account evidence to permanent profiles.
         */
        post: operations["matchAdminApplicationToProfiles"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/applications/{application_id}/review-decision": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Record a human admissions decision without creating an enrolment
         * @description Move an application through review.
         *
         *     Approval stamps admitted_at and does not enrol the learner.
         */
        post: operations["recordAdminApplicationReviewDecision"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/classes/{class_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get a class with its roster */
        get: operations["getAdminProgramClass"];
        /** Replace a class's details and status (optimistic locking) */
        put: operations["updateAdminProgramClass"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/classes/{class_id}/sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List a class's sessions with attendance counts */
        get: operations["listAdminClassSessions"];
        put?: never;
        /** Schedule one session or a weekly series (existing slots are skipped) */
        post: operations["scheduleAdminClassSessions"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/consents": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List guardian consent decisions and event history (administrator aal2)
         * @description Return a paginated list of consent records and their audit event trails.
         */
        get: operations["listAdminConsents"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/document-acceptances": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List legal document acceptances (administrator aal2)
         * @description Return a paginated list of legal document acceptances.
         */
        get: operations["listAdminDocumentAcceptances"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/email-deliveries": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Email delivery log */
        get: operations["listAdminEmailDeliveries"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/email-deliveries/{notification_id}/retry": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Send a failed email again */
        post: operations["retryAdminEmailDelivery"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/enrolments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List enrolments for an application, learner or class */
        get: operations["listAdminEnrolments"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/enrolments/{enrolment_id}/withdraw": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Withdraw a learner from a class, keeping the record and its history */
        post: operations["withdrawAdminEnrolment"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/entry": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Protected administrator portal entry resource
         * @description Verify active administrator standing and aal2 MFA assurance before entry.
         */
        get: operations["getAdminPortalEntry"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/guardian-learner-links": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Create a guardian-learner relationship in pending_verification status
         * @description Create a pending guardian-learner relationship link.
         */
        post: operations["createAdminGuardianLearnerLink"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/guardian-learner-links/{link_id}/decisions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Record verification, modification, suspension, rejection, or revocation decision
         * @description Record an administrative authority verification decision and audit check.
         */
        post: operations["recordAdminGuardianAuthorityDecision"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/guardians": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List and filter guardian profiles (administrator aal2)
         * @description Return a paginated list of guardian profiles for an authenticated administrator.
         */
        get: operations["listAdminGuardians"];
        put?: never;
        /**
         * Create a guardian profile without requiring a login account (administrator aal2)
         * @description Create a permanent guardian identity record.
         */
        post: operations["createAdminGuardian"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/guardians/{guardian_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Fetch complete guardian profile, relationships, and consent evidence
         * @description Return a guardian profile with its relationship links, acceptances, and consents.
         */
        get: operations["getAdminGuardianDetail"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update allowlisted guardian profile fields with audit evidence
         * @description Update allowlisted contact and identity fields on a guardian profile.
         */
        patch: operations["updateAdminGuardian"];
        trace?: never;
    };
    "/api/v1/admin/guardians/{guardian_id}/account-attachment": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Attach an existing approved active account to a guardian profile
         * @description Attach an active portal account to a guardian profile and link pre-account acceptances.
         */
        post: operations["attachAccountToGuardian"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/guardians/{guardian_id}/invitation": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Portal invitation state for a guardian */
        get: operations["getAdminGuardianInvitation"];
        put?: never;
        /** Create a single-use portal invitation for a verified guardian */
        post: operations["createAdminGuardianInvitation"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/learners": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List and filter learner profiles (administrator aal2)
         * @description Return a paginated list of learner profiles for an authenticated administrator.
         */
        get: operations["listAdminLearners"];
        put?: never;
        /**
         * Create a learner profile without requiring a login account (administrator aal2)
         * @description Create a permanent learner identity record.
         */
        post: operations["createAdminLearner"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/learners/{learner_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Fetch complete learner profile, guardian links, and consent records
         * @description Return a learner profile with its guardian relationships and consent history.
         */
        get: operations["getAdminLearnerDetail"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update allowlisted learner profile fields with audit evidence
         * @description Update allowlisted fields on a learner profile.
         */
        patch: operations["updateAdminLearner"];
        trace?: never;
    };
    "/api/v1/admin/learners/{learner_id}/account-attachment": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Attach an existing approved active account to a learner profile
         * @description Attach an active portal account to a learner profile.
         */
        post: operations["attachAccountToLearner"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/overview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get authoritative metrics for administrator dashboard
         * @description Return dashboard metrics: applications, learner profiles, enrolments, guardians.
         */
        get: operations["getAdminOverviewMetrics"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/programs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List program catalogue for administrator view
         * @description Return all programs, scoped to assigned programs for program-scoped administrators.
         */
        get: operations["listAdminPrograms"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/programs/{program_id}/classes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List a program's classes with class and program capacity */
        get: operations["listAdminProgramClasses"];
        put?: never;
        /** Create a class under a program */
        post: operations["createAdminProgramClass"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/programs/{program_id}/skill-meeting": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Program meeting view: coverage, proposals, where learners are stuck, new content */
        get: operations["getSkillMeetingView"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/programs/{program_id}/skill-meetings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Record that a meeting was held (sets 'since last meeting') */
        post: operations["recordSkillMeeting"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/reports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Reports by status (default: waiting for review) */
        get: operations["listAdminReports"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/reports/{report_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One report for review */
        get: operations["getAdminReport"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/reports/{report_id}/review": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Release a submitted report, or return it to the teacher with a note */
        post: operations["reviewAdminReport"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/sessions/{session_id}/attendance": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get a session's attendance register */
        get: operations["getAdminSessionRegister"];
        /** Save a session register in one transaction */
        put: operations["recordAdminSessionAttendance"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/sessions/{session_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Cancel a session that has no attendance recorded */
        post: operations["cancelAdminClassSession"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/admin/teachers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List active teacher accounts that can lead a class */
        get: operations["listAdminEligibleTeachers"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/csrf": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Issue a CSRF token for sign-in
         * @description Issue a pre-session CSRF token and set its SHA-256 digest cookie.
         */
        get: operations["issueCsrfToken"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/mfa/totp/enrol": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Enrol a TOTP authenticator factor
         * @description Start TOTP authenticator enrolment for the signed-in user.
         */
        post: operations["enrolMfaTotp"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/mfa/totp/verify": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Verify a TOTP code and elevate session assurance to aal2
         * @description Verify a 6-digit TOTP code, elevate session to aal2, and rotate session identifiers.
         */
        post: operations["verifyMfaTotp"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/sign-in": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Sign in with email and password
         * @description Authenticate with Supabase Auth and establish a revocable server session.
         */
        post: operations["signInWithPassword"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/sign-out": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Revoke the active session (or all account sessions) and clear cookies
         * @description Revoke local LMS session(s), sign out of Supabase Auth, and clear browser cookies.
         */
        post: operations["signOut"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/documents": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List published legal documents and active consent purposes
         * @description Return all legal documents that currently have an eligible published version.
         */
        get: operations["listPublishedLegalDocuments"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/documents/{slug}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Fetch a published legal document and its active version by slug
         * @description Return the active published version and applicable consent purposes for a document.
         */
        get: operations["getPublishedLegalDocument"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/health/live": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Liveness */
        get: operations["getLiveness"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/health/ready": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Readiness */
        get: operations["getReadiness"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/invitations/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Set a password and create the parent account from an invitation */
        post: operations["acceptInvitation"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/invitations/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** What an invitation link is for (first names and a masked email only) */
        post: operations["previewInvitation"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/learner/assignments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** My lessons and activities */
        get: operations["listLearnerAssignments"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/learner/assignments/{assignment_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One assignment to work on (no answer keys) */
        get: operations["getLearnerAssignment"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/learner/assignments/{assignment_id}/check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Check my choice answers (for learning; never a score) */
        post: operations["checkLearnerAnswers"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/learner/assignments/{assignment_id}/draft": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Autosave my work in progress */
        put: operations["saveLearnerDraft"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/learner/assignments/{assignment_id}/submissions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Hand in my work */
        post: operations["submitLearnerWork"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/learner/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Record learning events from my session */
        post: operations["logLearnerEvents"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/learner/feedback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Everything my teachers said */
        get: operations["listLearnerFeedback"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/learner/goals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** My goals and next steps */
        get: operations["getLearnerGoals"];
        put?: never;
        /** Set myself a goal */
        post: operations["addLearnerGoal"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/learner/goals/{goal_id}/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Finish or remove a goal */
        post: operations["setLearnerGoalStatus"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/learner/home": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The learner's home page */
        get: operations["getLearnerHome"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/learner/portfolio": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** My finished work and its story */
        get: operations["getLearnerPortfolio"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/learner/portfolio/{submission_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Tell the story of a finished piece */
        put: operations["saveLearnerPortfolioStory"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get current authenticated user and session context
         * @description Return the authenticated user's account status, roles, MFA state, and session summary.
         */
        get: operations["getCurrentUserContext"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/consents": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Retrieve the authenticated user's document acceptances and consent history
         * @description Return authorized legal document acceptances and child-specific consent records.
         */
        get: operations["getMyConsentHistory"];
        put?: never;
        /**
         * Record an explicit child-specific consent decision (granted or denied)
         * @description Record an explicit granted or denied consent decision for an authorized learner.
         */
        post: operations["recordMyConsentDecision"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/consents/{consent_id}/withdraw": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Withdraw an eligible granted consent decision
         * @description Withdraw a granted consent decision; explanation is optional.
         */
        post: operations["withdrawMyConsent"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/document-acceptances": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Record an explicit legal document version acceptance
         * @description Record a terms acceptance or privacy acknowledgement for the authenticated portal user.
         */
        post: operations["recordMyDocumentAcceptance"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/document-versions/{version_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Retrieve an active published or previously accepted legal document version
         * @description Return the exact wording and SHA-256 digest of a published or previously accepted version.
         */
        get: operations["getMyAuthorizedDocumentVersion"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/family": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Retrieve the authenticated guardian or learner's family context
         * @description Return the caller's own guardian/learner profile, links, and authorized learners.
         */
        get: operations["getMyFamilyContext"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/learners/{learner_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Retrieve a learner profile within the caller's verified authority
         * @description Return a learner profile and its consent decisions only when authorized.
         */
        get: operations["getMyAuthorizedLearner"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/notification-preferences": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Which categories I receive by email */
        get: operations["getMyNotificationPreferences"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/notification-preferences/{category}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Switch email on or off for one category */
        put: operations["setMyNotificationPreference"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/notifications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** My notification inbox */
        get: operations["listMyNotifications"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/notifications/read": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark as read */
        post: operations["markMyNotificationsRead"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/parent/children/{learner_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One child's attendance, upcoming sessions, reviewed work, goals and reports */
        get: operations["getParentChild"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/parent/children/{learner_id}/sign-in": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Switch on a child's own sign-in (ages 6–17) */
        post: operations["createChildSignIn"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/parent/children/{learner_id}/sign-in/secret": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Set a new picture PIN or password for a child (signs them out everywhere) */
        put: operations["resetChildSignInSecret"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/parent/children/{learner_id}/sign-in/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Pause or resume a child's sign-in (pausing signs them out; work is kept) */
        post: operations["setChildSignInStatus"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/parent/family": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** My children and my applications */
        get: operations["getParentFamily"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/parent/learner-logins": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Each child's sign-in: whether it can be set up, and its state */
        get: operations["listParentLearnerLogins"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/parent/username-available": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Is this username free for a child's sign-in? */
        get: operations["checkLearnerUsername"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/programs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Programs
         * @description Browse the catalogue of published learning programs.
         */
        get: operations["list_programs_api_v1_programs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/programs/{slug}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Program
         * @description Fetch complete details of a published program by its unique URL slug.
         */
        get: operations["get_program_api_v1_programs__slug__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/programs/{slug}/applications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Submit Application
         * @description Submit an unverified enrolment application for a published program.
         */
        post: operations["submit_application_api_v1_programs__slug__applications_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/skills/activities/{activity_id}/tags": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Skills an activity and its parts build */
        get: operations["getActivitySkillTags"];
        /** Replace one part's tags within one program's framework */
        put: operations["setActivitySkillTags"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/skills/changes/{change_id}/decision": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Approve or reject a proposed change */
        post: operations["decideSkillChange"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/skills/changes/{change_id}/withdraw": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Withdraw my pending proposal */
        post: operations["withdrawSkillChange"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/skills/programs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Frameworks I can see */
        get: operations["listSkillPrograms"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/skills/programs/{program_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** A program's skill framework */
        get: operations["getSkillFramework"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/skills/programs/{program_id}/changes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Propose (or, as lead or admin, make) a change */
        post: operations["proposeSkillChange"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/activities": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Templates, shared activities and my drafts */
        get: operations["getActivityLibrary"];
        put?: never;
        /** Start a new activity draft */
        post: operations["createActivity"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/activities/{activity_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One activity with its versions */
        get: operations["getActivity"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/activities/{activity_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Remove my activity from the library (assignments keep their version) */
        post: operations["archiveActivity"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/activities/{activity_id}/draft": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Autosave my draft */
        put: operations["saveActivityDraft"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/activities/{activity_id}/duplicate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Copy a published version into a new draft of my own */
        post: operations["duplicateActivity"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/activities/{activity_id}/publish": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Publish my draft as the next immutable version */
        post: operations["publishActivity"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/assessments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Recent project assessments across the teacher's classes */
        get: operations["listTeacherRecentAssessments"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/assessments/{assessment_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One project assessment with every criterion of its rubric version */
        get: operations["getTeacherAssessment"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/assessments/{assessment_id}/next-step": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark an assessment's next step done or dropped, with an optional note */
        post: operations["closeTeacherAssessmentNextStep"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/assignments/{assignment_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** An assignment, its activity version and every learner's attempts */
        get: operations["getAssignmentBoard"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/assignments/{assignment_id}/close": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Close an assignment to new submissions */
        post: operations["closeAssignment"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/assignments/{assignment_id}/learners/{enrolment_id}/submissions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Record a learner's work for an assignment (teacher on the learner's behalf) */
        post: operations["recordSubmission"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/classes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Classes the signed-in teacher leads, with registers still to take */
        get: operations["listTeacherClasses"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/classes/{class_id}/assignments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Assignments of one of my classes with progress counts */
        get: operations["listClassAssignments"];
        put?: never;
        /** Assign a published activity version to one of my classes */
        post: operations["createAssignment"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/classes/{class_id}/guidance": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Who to observe next, and explainable suggestions for each learner */
        get: operations["getTeacherClassGuidance"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/classes/{class_id}/reports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Report status for each learner in one of my classes */
        get: operations["getTeacherClassReports"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/classes/{class_id}/sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Sessions of a class the teacher leads, with attendance counts */
        get: operations["listTeacherClassSessions"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/learners/{enrolment_id}/assessments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Assess a learner's project against a rubric version */
        post: operations["recordTeacherAssessment"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/learners/{enrolment_id}/growth": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** A learner's attendance context, observations, coverage and suggestions */
        get: operations["getTeacherLearnerGrowth"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/learners/{enrolment_id}/observations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Record an observation (and optional next step) for a learner */
        post: operations["recordTeacherObservation"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/learners/{enrolment_id}/reports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Assemble a report draft from the learner's records */
        post: operations["createTeacherReportDraft"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/live-classes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Sessions of my classes with their live rooms */
        get: operations["listTeacherLiveClasses"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/live-classes/{session_id}/end": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** End the live class, optionally with a recording link */
        post: operations["endTeacherLiveRoom"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/live-classes/{session_id}/open": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Start the live class (today) */
        post: operations["openTeacherLiveRoom"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/live-classes/{session_id}/room": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Add or change the meeting link for a session */
        put: operations["setTeacherLiveRoom"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/next-steps": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Open next steps across the teacher's classes, oldest first */
        get: operations["listTeacherOpenNextSteps"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/observation-framework": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The seven competencies, eight values and what to look for in each */
        get: operations["getObservationFramework"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/observations/{observation_id}/next-step": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark an open next step done or dropped, with an optional note */
        post: operations["closeTeacherNextStep"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/reflections": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** My private reflections, prompts, and recent sessions not yet reflected on */
        get: operations["listMyReflections"];
        put?: never;
        /** Write a private reflection */
        post: operations["createReflection"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/reflections/{reflection_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Edit the text of one of my reflections */
        put: operations["updateReflection"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/reflections/{reflection_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Archive one of my reflections (kept, hidden from the default list) */
        post: operations["archiveReflection"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/reports/{report_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One report, with its sections and how many records it was built from */
        get: operations["getTeacherReport"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/reports/{report_id}/refresh": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Re-assemble a draft from current records (keeps your comment) */
        post: operations["refreshTeacherReport"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/reports/{report_id}/sections": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Save edited report sections */
        put: operations["saveTeacherReportSections"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/reports/{report_id}/submit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Submit a report for administrator review */
        post: operations["submitTeacherReport"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/rubrics": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Rubrics to assess with: the latest version of each, or every version */
        get: operations["listTeacherRubrics"];
        put?: never;
        /** Publish a rubric, or the next version of an existing one */
        post: operations["publishTeacherRubric"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/rubrics/{rubric_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One rubric version with its criteria */
        get: operations["getTeacherRubric"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/sessions/{session_id}/attendance": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Register for a session of a class the teacher leads */
        get: operations["getTeacherSessionRegister"];
        /** Save the register for a session of a class the teacher leads */
        put: operations["recordTeacherSessionAttendance"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teacher/submissions/{submission_id}/review": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Give feedback and a next step, or request a revision */
        post: operations["reviewSubmission"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/webhooks/email/resend": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Email delivery reports from Resend (signed) */
        post: operations["receiveResendWebhook"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AcceptInvitationRequest */
        AcceptInvitationRequest: {
            /** Display Name */
            display_name: string;
            /** Email */
            email: string;
            /** Password */
            password: string;
            /** Token */
            token: string;
        };
        /** AcceptInvitationResponse */
        AcceptInvitationResponse: {
            /** Email */
            email: string;
        };
        /**
         * AccountAccessState
         * @description Effective access posture for the current session and account.
         * @enum {string}
         */
        AccountAccessState: "unverified_email" | "pending_approval" | "mfa_required" | "active" | "suspended" | "revoked";
        /**
         * AccountStatus
         * @description Authoritative LMS approval and standing status for an account.
         * @enum {string}
         */
        AccountStatus: "pending_approval" | "active" | "suspended" | "revoked";
        /** ActivityDraftResponse */
        ActivityDraftResponse: {
            /** Blocks */
            blocks: components["schemas"]["BlockModel"][];
            /**
             * Category
             * @enum {string}
             */
            category: "lesson" | "worksheet" | "quiz" | "interactive_video" | "branching" | "coding" | "project" | "reflection";
            /** Summary */
            summary?: string | null;
            /** Title */
            title: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** ActivityResponse */
        ActivityResponse: {
            /** Based On Version Id */
            based_on_version_id?: string | null;
            /** Can Edit */
            can_edit: boolean;
            /** @description Only for the owner */
            draft?: components["schemas"]["ActivityDraftResponse"] | null;
            /** Has Unpublished Changes */
            has_unpublished_changes: boolean;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Is Template */
            is_template: boolean;
            /**
             * Versions
             * @description Published versions, newest first
             */
            versions: components["schemas"]["ActivityVersionResponse"][];
        };
        /** ActivitySkillTagsResponse */
        ActivitySkillTagsResponse: {
            /** Activity Id */
            activity_id: string;
            /** Frameworks */
            frameworks: components["schemas"]["TaggableFramework"][];
            /** Tags */
            tags: components["schemas"]["SkillTagResponse"][];
        };
        /** ActivityVersionResponse */
        ActivityVersionResponse: {
            /** Blocks */
            blocks: components["schemas"]["BlockModel"][];
            /**
             * Category
             * @enum {string}
             */
            category: "lesson" | "worksheet" | "quiz" | "interactive_video" | "branching" | "coding" | "project" | "reflection";
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Published At
             * Format: date-time
             */
            published_at: string;
            /** Summary */
            summary?: string | null;
            /** Title */
            title: string;
            /** Version */
            version: number;
        };
        /** AddGoalRequest */
        AddGoalRequest: {
            /** Text */
            text: string;
        };
        /**
         * AdminAccountSummaryResponse
         * @description Active LMS account eligible for profile attachment.
         */
        AdminAccountSummaryResponse: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Email */
            email: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Status */
            status: string;
        };
        /**
         * AdminApplicationDetailResponse
         * @description Detailed view of an enrolment application for administrative review.
         */
        AdminApplicationDetailResponse: {
            /** Admitted At */
            admitted_at?: string | null;
            /**
             * Consents
             * @default []
             */
            consents: components["schemas"]["GuardianConsentResponse"][];
            /**
             * Declaration Accepted At
             * Format: date-time
             */
            declaration_accepted_at: string;
            /** Declaration Version */
            declaration_version: number;
            /**
             * Document Acceptances
             * @default []
             */
            document_acceptances: components["schemas"]["DocumentAcceptanceResponse"][];
            /** Guardian Email */
            guardian_email: string;
            /** Guardian Name */
            guardian_name: string;
            /** Guardian Phone */
            guardian_phone?: string | null;
            /** Guardian Relationship */
            guardian_relationship: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Learner Age Years */
            learner_age_years: number;
            /** Learner Name */
            learner_name: string;
            matched_guardian?: components["schemas"]["GuardianProfileResponse"] | null;
            /** Matched Guardian Profile Id */
            matched_guardian_profile_id?: string | null;
            matched_learner?: components["schemas"]["LearnerProfileResponse"] | null;
            /** Matched Learner Profile Id */
            matched_learner_profile_id?: string | null;
            /** Notes */
            notes?: string | null;
            /**
             * Program Id
             * Format: uuid
             */
            program_id: string;
            /** Program Title */
            program_title: string;
            /** Reference */
            reference: string;
            /**
             * Review History
             * @default []
             */
            review_history: components["schemas"]["ApplicationReviewEventResponse"][];
            /** Reviewed At */
            reviewed_at?: string | null;
            /** Status */
            status: string;
            /**
             * Submitted At
             * Format: date-time
             */
            submitted_at: string;
        };
        /**
         * AdminApplicationSummaryResponse
         * @description Authoritative summary of an enrolment application for admin inboxes.
         */
        AdminApplicationSummaryResponse: {
            /** Guardian Email */
            guardian_email: string;
            /** Guardian Name */
            guardian_name: string;
            /** Guardian Phone */
            guardian_phone?: string | null;
            /** Guardian Relationship */
            guardian_relationship: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Learner Age Years */
            learner_age_years: number;
            /** Learner Name */
            learner_name: string;
            /** Matched Guardian Profile Id */
            matched_guardian_profile_id?: string | null;
            /** Matched Learner Profile Id */
            matched_learner_profile_id?: string | null;
            /**
             * Program Id
             * Format: uuid
             */
            program_id: string;
            /** Program Title */
            program_title: string;
            /** Reference */
            reference: string;
            /** Status */
            status: string;
            /**
             * Submitted At
             * Format: date-time
             */
            submitted_at: string;
        };
        /**
         * AdminOverviewMetricsResponse
         * @description Authoritative top-level dashboard metrics for the administrator portal.
         */
        AdminOverviewMetricsResponse: {
            /** Applications Count */
            applications_count: number;
            /** Enrolments Count */
            enrolments_count: number;
            /** Guardian Profiles Count */
            guardian_profiles_count: number;
            /** Learner Profiles Count */
            learner_profiles_count: number;
            /** Pending Verifications Count */
            pending_verifications_count: number;
            /** Recent Applications */
            recent_applications: components["schemas"]["AdminApplicationSummaryResponse"][];
            /** Submitted Applications Count */
            submitted_applications_count: number;
        };
        /**
         * AdminPortalEntryResponse
         * @description Protected administrator portal entry context requiring active admin role and aal2 MFA.
         */
        AdminPortalEntryResponse: {
            /**
             * Absolute Expires At
             * Format: date-time
             */
            absolute_expires_at: string;
            /**
             * Account Id
             * Format: uuid
             */
            account_id: string;
            /** Display Name */
            display_name: string | null;
            /** Email */
            email: string;
            /** Granted Permissions */
            granted_permissions: string[];
            /**
             * Idle Expires At
             * Format: date-time
             */
            idle_expires_at: string;
            mfa_assurance: components["schemas"]["MfaAssuranceLevel"];
            /**
             * Mfa Verified At
             * Format: date-time
             */
            mfa_verified_at: string;
            /** Notice */
            notice: string;
            /**
             * Portal Status
             * @default ready
             * @constant
             */
            portal_status: "ready";
            /** Roles */
            roles: components["schemas"]["RoleAssignmentResponse"][];
            /**
             * Session Id
             * Format: uuid
             */
            session_id: string;
        };
        /**
         * AdminProgramSummaryResponse
         * @description Summary of a learning program for the administrator catalogue.
         */
        AdminProgramSummaryResponse: {
            /** Applications Close At */
            applications_close_at?: string | null;
            /** Applications Count */
            applications_count: number;
            /** Applications Enabled */
            applications_enabled: boolean;
            /** Applications Open At */
            applications_open_at?: string | null;
            /** Capacity */
            capacity?: number | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Enrolments Count */
            enrolments_count: number;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Max Age Years */
            max_age_years?: number | null;
            /** Min Age Years */
            min_age_years?: number | null;
            /** Pathway */
            pathway: string;
            /** Slug */
            slug: string;
            /** Status */
            status: string;
            /** Title */
            title: string;
        };
        /** AnswerCheckResponse */
        AnswerCheckResponse: {
            /**
             * Correct
             * @description null when the question has no fixed answer
             */
            correct: boolean | null;
            /** Given */
            given: unknown;
        };
        /**
         * ApplicationConsentDecisionInput
         * @description Explicit purpose-specific consent decision supplied with an application.
         */
        ApplicationConsentDecisionInput: {
            /**
             * Audit Metadata
             * @description Optional structured consent decision metadata.
             */
            audit_metadata?: {
                [key: string]: string | number | boolean | null;
            } | null;
            /**
             * Document Version Id
             * Format: uuid
             * @description Published legal document version UUID covering the consent purpose.
             */
            document_version_id: string;
            /**
             * Purpose Code
             * @description Active consent purpose code (e.g. 'photo_publication').
             */
            purpose_code: string;
            /** @description Explicit consent decision ('granted' or 'denied'). */
            status: components["schemas"]["ApplicationConsentDecisionStatus"];
        };
        /**
         * ApplicationConsentDecisionStatus
         * @description Explicit initial consent decision status supplied with an application.
         * @enum {string}
         */
        ApplicationConsentDecisionStatus: "granted" | "denied";
        /**
         * ApplicationDocumentAcceptanceInput
         * @description Explicit legal document version acceptance supplied with an application.
         */
        ApplicationDocumentAcceptanceInput: {
            /**
             * Acceptance Context
             * @description Optional structured acceptance context metadata.
             */
            acceptance_context?: {
                [key: string]: string | number | boolean | null;
            } | null;
            /**
             * Document Slug
             * @description Optional legal document slug for server-side binding validation.
             */
            document_slug?: string | null;
            /**
             * Document Version Id
             * @description UUID of the published legal document version accepted by the applicant.
             */
            document_version_id?: string | null;
        };
        /**
         * ApplicationProfileMatchResponse
         * @description Outcome of matching an enrolment application to permanent profiles.
         */
        ApplicationProfileMatchResponse: {
            /** Admitted At */
            admitted_at?: string | null;
            /**
             * Application Id
             * Format: uuid
             */
            application_id: string;
            /**
             * Guardian Profile Id
             * Format: uuid
             */
            guardian_profile_id: string;
            /**
             * Learner Profile Id
             * Format: uuid
             */
            learner_profile_id: string;
            /**
             * Status
             * @default profiles_matched
             */
            status: string;
        };
        /**
         * ApplicationReceiptResponse
         * @description Minimal receipt returned to the guardian after submission.
         *
         *     Excludes personal data from replay-query output in accordance with
         *     least-privilege database permissions.
         */
        ApplicationReceiptResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Is Retry
             * @description True if this response was returned from an earlier identical submission.
             */
            is_retry: boolean;
            /**
             * Program Id
             * Format: uuid
             */
            program_id: string;
            /**
             * Reference
             * @description Unique, human-friendly application tracking reference.
             */
            reference: string;
            status: components["schemas"]["ApplicationStatus"];
            /**
             * Submitted At
             * Format: date-time
             */
            submitted_at: string;
        };
        /**
         * ApplicationReviewDecisionResponse
         * @description Recorded admissions decision.
         *
         *     creates_enrolment stays false until a later enrolment workflow exists.
         */
        ApplicationReviewDecisionResponse: {
            /** Admitted At */
            admitted_at?: string | null;
            /**
             * Application Id
             * Format: uuid
             */
            application_id: string;
            /**
             * Creates Enrolment
             * @default false
             * @constant
             */
            creates_enrolment: false;
            /** Status */
            status: string;
        };
        /**
         * ApplicationReviewEventResponse
         * @description One recorded admissions review decision from the application audit trail.
         */
        ApplicationReviewEventResponse: {
            /** Actor Account Id */
            actor_account_id?: string | null;
            /** From Status */
            from_status: string;
            /** Notes */
            notes: string;
            /**
             * Occurred At
             * Format: date-time
             */
            occurred_at: string;
            /** To Status */
            to_status: string;
        };
        /**
         * ApplicationStatus
         * @description Lifecycle of an enrolment application.
         *
         *     Applications start as 'submitted' and move through review.
         *     An application must not automatically create an approved enrolment.
         * @enum {string}
         */
        ApplicationStatus: "submitted" | "under_review" | "approved" | "rejected" | "withdrawn";
        /** AssessmentSummaryListResponse */
        AssessmentSummaryListResponse: {
            /** Items */
            items: components["schemas"]["AssessmentSummaryResponse"][];
        };
        /** AssessmentSummaryResponse */
        AssessmentSummaryResponse: {
            /**
             * Assessed On
             * Format: date
             */
            assessed_on: string;
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Class Name */
            class_name: string;
            /** Criteria */
            criteria: number;
            /**
             * Enrolment Id
             * Format: uuid
             */
            enrolment_id: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Learner Name */
            learner_name: string;
            /** Next Step Status */
            next_step_status?: ("open" | "done" | "dropped") | null;
            /** Project Title */
            project_title: string;
            /** Rated */
            rated: number;
            /** Rubric Title */
            rubric_title: string;
            /** Rubric Version */
            rubric_version: number;
        };
        /** AssignmentListResponse */
        AssignmentListResponse: {
            /** Items */
            items: components["schemas"]["AssignmentSummaryResponse"][];
        };
        /** AssignmentSummaryResponse */
        AssignmentSummaryResponse: {
            /** Active Learners */
            active_learners: number;
            /**
             * Activity Id
             * Format: uuid
             */
            activity_id: string;
            /** Activity Version */
            activity_version: number;
            /**
             * Activity Version Id
             * Format: uuid
             */
            activity_version_id: string;
            /**
             * Category
             * @enum {string}
             */
            category: "lesson" | "worksheet" | "quiz" | "interactive_video" | "branching" | "coding" | "project" | "reflection";
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Due On */
            due_on?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Instructions */
            instructions?: string | null;
            /** Not Started */
            not_started: number;
            /** Reviewed */
            reviewed: number;
            /** Revision Requested */
            revision_requested: number;
            /**
             * Status
             * @enum {string}
             */
            status: "open" | "closed";
            /** Submitted */
            submitted: number;
            /** Title */
            title: string;
        };
        /**
         * AttachAccountRequest
         * @description Payload to attach an existing approved active account to a verified profile.
         */
        AttachAccountRequest: {
            /**
             * Account Id
             * Format: uuid
             */
            account_id: string;
            /** Assignment Notes */
            assignment_notes: string;
        };
        /** AttemptResponse */
        AttemptResponse: {
            /**
             * Answer Checks
             * @description Objective checks for feedback only — never stored as a score
             */
            answer_checks: {
                [key: string]: components["schemas"]["AnswerCheckResponse"];
            };
            /** Answers */
            answers: {
                [key: string]: unknown;
            };
            /** Attempt */
            attempt: number;
            /** Evidence Note */
            evidence_note?: string | null;
            /** Evidence Url */
            evidence_url?: string | null;
            /** Feedback */
            feedback?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Next Step */
            next_step?: string | null;
            /** Reviewed At */
            reviewed_at?: string | null;
            /** Reviewed By */
            reviewed_by?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "submitted" | "reviewed" | "revision_requested";
            /**
             * Submitted At
             * Format: date-time
             */
            submitted_at: string;
        };
        /**
         * AttendanceContextResponse
         * @description Attendance as context. not_recorded is uncertainty, never counted as absent.
         */
        AttendanceContextResponse: {
            /** Absent */
            absent: number;
            /** Excused */
            excused: number;
            /** Held Sessions */
            held_sessions: number;
            /** Late */
            late: number;
            /** Not Recorded */
            not_recorded: number;
            /** Present */
            present: number;
        };
        /** AttendanceCountsResponse */
        AttendanceCountsResponse: {
            /** Absent */
            absent: number;
            /** Active Roster */
            active_roster: number;
            /** Excused */
            excused: number;
            /** Late */
            late: number;
            /** Not Recorded */
            not_recorded: number;
            /** Present */
            present: number;
            /** Recorded */
            recorded: number;
        };
        /** AttendanceEntryRequest */
        AttendanceEntryRequest: {
            /**
             * Enrolment Id
             * Format: uuid
             */
            enrolment_id: string;
            /** Note */
            note?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "present" | "late" | "absent" | "excused";
        };
        /** AttendanceMarkResponse */
        AttendanceMarkResponse: {
            /** Note */
            note?: string | null;
            /**
             * On
             * Format: date
             */
            on: string;
            /**
             * Session Id
             * Format: uuid
             */
            session_id: string;
            /**
             * Status
             * @description null means not recorded
             */
            status?: ("present" | "late" | "absent" | "excused") | null;
            /** Topic */
            topic?: string | null;
        };
        /**
         * AuthorityCheckDecision
         * @description Administrative decision recorded on a guardian-learner relationship.
         * @enum {string}
         */
        AuthorityCheckDecision: "verified" | "rejected" | "suspended" | "revoked" | "modified";
        /**
         * AuthorizedDocumentVersionResponse
         * @description Authorized view of an active published or previously accepted legal document version.
         */
        AuthorizedDocumentVersionResponse: {
            /** Description */
            description?: string | null;
            /**
             * Document Id
             * Format: uuid
             */
            document_id: string;
            document_type: components["schemas"]["LegalDocumentType"];
            /** Is Required */
            is_required: boolean;
            /** Slug */
            slug: string;
            /** Title */
            title: string;
            version: components["schemas"]["LegalDocumentVersionResponse"];
        };
        /** BlockContractResponse */
        BlockContractResponse: {
            /** Block Types */
            block_types: ("instruction" | "resource" | "question" | "video" | "decision" | "code" | "project" | "reflection")[];
            /** Code Languages */
            code_languages: string[];
            /** Contract Version */
            contract_version: number;
        };
        /** BlockModel */
        BlockModel: {
            /**
             * Data
             * @description Shape depends on type; see the block contract
             */
            data: {
                [key: string]: unknown;
            };
            /** Id */
            id: string;
            /**
             * Type
             * @enum {string}
             */
            type: "instruction" | "resource" | "question" | "video" | "decision" | "code" | "project" | "reflection";
        };
        /** BoardBlockResponse */
        BoardBlockResponse: {
            /** Data */
            data: {
                [key: string]: unknown;
            };
            /** Id */
            id: string;
            /** Type */
            type: string;
        };
        /** CancelSessionRequest */
        CancelSessionRequest: {
            /** Reason */
            reason: string;
        };
        /** CheckRequest */
        CheckRequest: {
            /** Answers */
            answers?: {
                [key: string]: string | null;
            };
            /** Elapsed Ms */
            elapsed_ms?: {
                [key: string]: number;
            } | null;
        };
        /** CheckResponse */
        CheckResponse: {
            /** Results */
            results: {
                [key: string]: components["schemas"]["CheckResult"];
            };
        };
        /** CheckResult */
        CheckResult: {
            /** Correct */
            correct: boolean;
            /** Feedback */
            feedback?: string | null;
        };
        /** ChildEnrolmentResponse */
        ChildEnrolmentResponse: {
            /** Class Id */
            class_id: string;
            /** Class Name */
            class_name: string;
            /** Enrolled On */
            enrolled_on?: string | null;
            /** Enrolment Id */
            enrolment_id: string;
            /** Program Title */
            program_title: string;
            /** Teacher Name */
            teacher_name?: string | null;
        };
        /** ChildLoginListResponse */
        ChildLoginListResponse: {
            /** Items */
            items: components["schemas"]["ChildLoginResponse"][];
            /**
             * Pictures
             * @description The picture set for picture PINs, in order.
             */
            pictures: string[];
        };
        /** ChildLoginResponse */
        ChildLoginResponse: {
            /** Age Years */
            age_years?: number | null;
            /** Created At */
            created_at?: string | null;
            /** Credential Kind */
            credential_kind?: ("picture_pin" | "password") | null;
            /** Eligible */
            eligible: boolean;
            /** First Name */
            first_name: string;
            /** Learner Id */
            learner_id: string;
            /** Reason */
            reason?: string | null;
            /**
             * Required Kind
             * @description Which kind of secret this child's age calls for.
             */
            required_kind?: ("picture_pin" | "password") | null;
            /** Secret Changed At */
            secret_changed_at?: string | null;
            /** Status */
            status?: ("active" | "paused") | null;
            /** Username */
            username?: string | null;
        };
        /** ChildLoginStatusRequest */
        ChildLoginStatusRequest: {
            /**
             * Status
             * @enum {string}
             */
            status: "active" | "paused";
        };
        /** ChildOverviewResponse */
        ChildOverviewResponse: {
            attendance: components["schemas"]["FamilyAttendanceResponse"];
            /** Conversation Prompts */
            conversation_prompts: string[];
            /** Display Name */
            display_name: string;
            /** First Name */
            first_name: string;
            /** Goals */
            goals: components["schemas"]["GoalResponse"][];
            /** Held Sessions */
            held_sessions: components["schemas"]["HeldSessionResponse"][];
            /** Learner Id */
            learner_id: string;
            /** Reports */
            reports: components["schemas"]["ReleasedReportResponse"][];
            /** Upcoming Sessions */
            upcoming_sessions: components["schemas"]["UpcomingSessionResponse"][];
            /** Work */
            work: components["schemas"]["ReviewedWorkResponse"][];
        };
        /** ChildSecretRequest */
        ChildSecretRequest: {
            /** Password */
            password?: string | null;
            /** Pictures */
            pictures?: string[] | null;
        };
        /** ChildSummaryResponse */
        ChildSummaryResponse: {
            /** Display Name */
            display_name: string;
            /** Enrolments */
            enrolments: components["schemas"]["ChildEnrolmentResponse"][];
            /** First Name */
            first_name: string;
            /** Learner Id */
            learner_id: string;
            /** Relationship */
            relationship: string;
        };
        /** ClassGuidanceResponse */
        ClassGuidanceResponse: {
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Class Name */
            class_name: string;
            /**
             * Focus
             * @description Who to observe next (fair rotation), each with the reason
             */
            focus: components["schemas"]["FocusCandidateResponse"][];
            /** Learners */
            learners: components["schemas"]["ClassLearnerGuidanceResponse"][];
            /** Program Title */
            program_title: string;
        };
        /** ClassLearnerGuidanceResponse */
        ClassLearnerGuidanceResponse: {
            attendance: components["schemas"]["AttendanceContextResponse"];
            /**
             * Enrolment Id
             * Format: uuid
             */
            enrolment_id: string;
            /** Last Observed On */
            last_observed_on?: string | null;
            /** Learner Name */
            learner_name: string;
            /** Observations Total */
            observations_total: number;
            /** Open Next Steps */
            open_next_steps: components["schemas"]["OpenNextStepResponse"][];
            /** Suggestions */
            suggestions: components["schemas"]["SuggestionResponse"][];
        };
        /** ClassReportOverviewResponse */
        ClassReportOverviewResponse: {
            /** Items */
            items: components["schemas"]["ClassReportRowResponse"][];
        };
        /** ClassReportRowResponse */
        ClassReportRowResponse: {
            /**
             * Enrolled On
             * Format: date
             */
            enrolled_on: string;
            /**
             * Enrolment Id
             * Format: uuid
             */
            enrolment_id: string;
            /** Learner Name */
            learner_name: string;
            parent_report?: components["schemas"]["ReportRefResponse"] | null;
            teacher_report?: components["schemas"]["ReportRefResponse"] | null;
        };
        /** ClassSessionResponse */
        ClassSessionResponse: {
            /** Cancellation Reason */
            cancellation_reason?: string | null;
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            counts: components["schemas"]["AttendanceCountsResponse"];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Ends At */
            ends_at?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Scheduled On
             * Format: date
             */
            scheduled_on: string;
            /** Starts At */
            starts_at?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "scheduled" | "held" | "cancelled";
            /** Topic */
            topic?: string | null;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** CloseAssessmentStepRequest */
        CloseAssessmentStepRequest: {
            /** Note */
            note?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "done" | "dropped";
        };
        /** CloseNextStepRequest */
        CloseNextStepRequest: {
            /**
             * Note
             * @description Did it help? (optional)
             */
            note?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "done" | "dropped";
        };
        /**
         * ConsentCategory
         * @description Categories of processing and participation consent.
         * @enum {string}
         */
        ConsentCategory: "core_program_participation" | "terms_and_conditions" | "privacy_notice" | "emergency_medical_treatment" | "promotional_photography_and_media" | "learning_analytics_and_feedback";
        /**
         * ConsentDecisionStatus
         * @description Current lifecycle status of a guardian consent record.
         * @enum {string}
         */
        ConsentDecisionStatus: "granted" | "denied" | "withdrawn";
        /**
         * ConsentEventResponse
         * @description Immutable audit trail event for a guardian consent record.
         */
        ConsentEventResponse: {
            /** Actor Account Id */
            actor_account_id?: string | null;
            /**
             * Consent Id
             * Format: uuid
             */
            consent_id: string;
            event_type: components["schemas"]["ConsentEventType"];
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Metadata */
            metadata?: {
                [key: string]: unknown;
            } | null;
            new_status: components["schemas"]["ConsentDecisionStatus"];
            /**
             * Occurred At
             * Format: date-time
             */
            occurred_at: string;
            previous_status?: components["schemas"]["ConsentDecisionStatus"] | null;
            /** Reason */
            reason?: string | null;
        };
        /**
         * ConsentEventType
         * @description Immutable audit event types in the consent lifecycle.
         * @enum {string}
         */
        ConsentEventType: "consent_granted" | "consent_denied" | "consent_withdrawn" | "profile_linked";
        /**
         * ConsentPurposeResponse
         * @description Defined processing or participation purpose bound to a legal document.
         */
        ConsentPurposeResponse: {
            category: components["schemas"]["ConsentCategory"];
            /** Code */
            code: string;
            /** Default Opt In */
            default_opt_in: boolean;
            /** Description */
            description: string;
            /**
             * Document Id
             * Format: uuid
             */
            document_id: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Is Active */
            is_active: boolean;
            /** Is Mandatory */
            is_mandatory: boolean;
            /** Title */
            title: string;
        };
        /** CoverageItemResponse */
        CoverageItemResponse: {
            /** Code */
            code: string;
            /**
             * Domain
             * @enum {string}
             */
            domain: "competency" | "value" | "process";
            /** Label */
            label: string;
            /** Last Observed On */
            last_observed_on?: string | null;
            /**
             * Observations
             * @description 0 means not yet observed — not a low result
             */
            observations: number;
        };
        /** CreateActivityRequest */
        CreateActivityRequest: {
            /** Blocks */
            blocks?: {
                [key: string]: unknown;
            }[];
            /**
             * Category
             * @enum {string}
             */
            category: "lesson" | "worksheet" | "quiz" | "interactive_video" | "branching" | "coding" | "project" | "reflection";
            /** Summary */
            summary?: string | null;
            /** Title */
            title: string;
        };
        /** CreateAssignmentRequest */
        CreateAssignmentRequest: {
            /**
             * Activity Version Id
             * Format: uuid
             */
            activity_version_id: string;
            /** Due On */
            due_on?: string | null;
            /** Instructions */
            instructions?: string | null;
            /** Title */
            title: string;
        };
        /** CreateChildLoginRequest */
        CreateChildLoginRequest: {
            /** Password */
            password?: string | null;
            /** Pictures */
            pictures?: string[] | null;
            /** Username */
            username: string;
        };
        /**
         * CreateGuardianProfileRequest
         * @description Payload to create a permanent guardian profile without requiring a login account.
         */
        CreateGuardianProfileRequest: {
            /** Alternative Phone */
            alternative_phone?: string | null;
            /** Email */
            email: string;
            /** First Name */
            first_name: string;
            /** Idempotency Key */
            idempotency_key?: string | null;
            /**
             * Identity Verified
             * @default false
             */
            identity_verified: boolean;
            /** Last Name */
            last_name: string;
            /** Notes */
            notes?: string | null;
            /** Phone */
            phone?: string | null;
            /** @default email */
            preferred_contact_channel: components["schemas"]["PreferredContactChannel"];
        };
        /** CreateInvitationRequest */
        CreateInvitationRequest: {
            /**
             * Identity Note
             * @description Required when the guardian identity is unconfirmed: how it was checked.
             */
            identity_note?: string | null;
            /**
             * Send Email
             * @description Also email the link to the guardian (when email is set up).
             * @default true
             */
            send_email: boolean;
            /** Valid Days */
            valid_days?: number | null;
        };
        /**
         * CreateLearnerProfileRequest
         * @description Payload to create a permanent learner profile without requiring a login account.
         */
        CreateLearnerProfileRequest: {
            /** Date Of Birth */
            date_of_birth?: string | null;
            /** Emergency Contact Notes */
            emergency_contact_notes?: string | null;
            /** First Name */
            first_name: string;
            gender?: components["schemas"]["LearnerGender"] | null;
            /** Idempotency Key */
            idempotency_key?: string | null;
            /** Last Name */
            last_name: string;
            /** Preferred Name */
            preferred_name?: string | null;
            /** Support Needs Notes */
            support_needs_notes?: string | null;
        };
        /**
         * CreatePendingGuardianLearnerLinkRequest
         * @description Payload to create a guardian-learner relationship in pending_verification status.
         */
        CreatePendingGuardianLearnerLinkRequest: {
            /** @default full_legal_guardian */
            authority_scope: components["schemas"]["GuardianAuthorityScope"];
            /**
             * Guardian Profile Id
             * Format: uuid
             */
            guardian_profile_id: string;
            /** Idempotency Key */
            idempotency_key?: string | null;
            /**
             * Is Primary Contact
             * @default false
             */
            is_primary_contact: boolean;
            /**
             * Learner Profile Id
             * Format: uuid
             */
            learner_profile_id: string;
            /** Notes */
            notes?: string | null;
            relationship: components["schemas"]["GuardianLearnerRelationship"];
        };
        /**
         * CreateProgramClassRequest
         * @description Create a class under a program. New classes start as 'planned'.
         */
        CreateProgramClassRequest: {
            /** Capacity */
            capacity?: number | null;
            /** Ends On */
            ends_on?: string | null;
            /** Lead Teacher Account Id */
            lead_teacher_account_id?: string | null;
            /** Name */
            name: string;
            /** Schedule Notes */
            schedule_notes?: string | null;
            /** Starts On */
            starts_on?: string | null;
        };
        /** CreateReflectionRequest */
        CreateReflectionRequest: {
            /** Class Id */
            class_id?: string | null;
            /** Enrolment Id */
            enrolment_id?: string | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "session" | "learner_support" | "general";
            /** Notes */
            notes?: string | null;
            /** Session Id */
            session_id?: string | null;
            /** What To Change */
            what_to_change?: string | null;
            /** What Worked */
            what_worked?: string | null;
        };
        /** CreateReportRequest */
        CreateReportRequest: {
            /**
             * Audience
             * @enum {string}
             */
            audience: "teacher" | "parent";
            /**
             * Period End
             * @description Defaults to today
             */
            period_end?: string | null;
            /**
             * Period Start
             * @description Defaults to the enrolment date
             */
            period_start?: string | null;
        };
        /** CriterionDraftRequest */
        CriterionDraftRequest: {
            /** Label */
            label: string;
            /** Look For */
            look_for: string;
        };
        /** CriterionResultResponse */
        CriterionResultResponse: {
            /** Comment */
            comment?: string | null;
            /**
             * Criterion Id
             * Format: uuid
             */
            criterion_id: string;
            /** Label */
            label: string;
            /**
             * Level
             * @description null means not assessed
             */
            level?: ("beginning" | "developing" | "achieving" | "exceeding") | null;
            /** Look For */
            look_for: string;
            /** Position */
            position: number;
        };
        /**
         * CsrfTokenResponse
         * @description Pre-session CSRF token issued before sign-in.
         */
        CsrfTokenResponse: {
            /**
             * Csrf Token
             * @description Opaque CSRF token to send in the X-CSRF-Token header on state-changing requests.
             */
            csrf_token: string;
        };
        /**
         * CurrentUserContextResponse
         * @description Authoritative account, role, MFA, and session context returned by GET /api/v1/me.
         */
        CurrentUserContextResponse: {
            access_state: components["schemas"]["AccountAccessState"];
            /**
             * Account Id
             * Format: uuid
             */
            account_id: string;
            account_status: components["schemas"]["AccountStatus"];
            /** Allowed Capabilities */
            allowed_capabilities: string[];
            /**
             * Csrf Token
             * @description Session-bound CSRF token required in X-CSRF-Token for state-changing requests.
             */
            csrf_token: string;
            /** Display Name */
            display_name: string | null;
            /** Email */
            email: string;
            /** Email Verified */
            email_verified: boolean;
            /** Guardian Verified */
            guardian_verified: boolean;
            mfa: components["schemas"]["MfaContextResponse"];
            /**
             * Next Action
             * @description Explainable next step for the current account and session state.
             */
            next_action: string;
            /** Roles */
            roles: components["schemas"]["RoleAssignmentResponse"][];
            session: components["schemas"]["SessionSummaryResponse"];
        };
        /** DecideSkillChangeRequest */
        DecideSkillChangeRequest: {
            /**
             * Decision
             * @enum {string}
             */
            decision: "approve" | "reject";
            /** Note */
            note?: string | null;
        };
        /** DeliveryListResponse */
        DeliveryListResponse: {
            /** Items */
            items: components["schemas"]["DeliveryResponse"][];
        };
        /** DeliveryResponse */
        DeliveryResponse: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Delivered At */
            delivered_at?: string | null;
            /** Email Attempts */
            email_attempts: number;
            /** Email Status */
            email_status: string;
            /** Event Type */
            event_type: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Last Error */
            last_error?: string | null;
            /** Recipient Email */
            recipient_email: string;
            /** Sent At */
            sent_at?: string | null;
            /** Suppressed */
            suppressed: boolean;
        };
        /**
         * DocumentAcceptanceResponse
         * @description Immutable record of a legal document version acceptance or acknowledgement.
         */
        DocumentAcceptanceResponse: {
            /** Acceptance Context */
            acceptance_context?: {
                [key: string]: unknown;
            } | null;
            /**
             * Accepted At
             * Format: date-time
             */
            accepted_at: string;
            /** Account Id */
            account_id?: string | null;
            /** Application Id */
            application_id?: string | null;
            /** Content Sha256 */
            content_sha256?: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Document Slug */
            document_slug?: string | null;
            /** Document Title */
            document_title?: string | null;
            document_type?: components["schemas"]["LegalDocumentType"] | null;
            /**
             * Document Version Id
             * Format: uuid
             */
            document_version_id: string;
            /** Guardian Profile Id */
            guardian_profile_id?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Signer Email */
            signer_email: string;
            /** Signer Name */
            signer_name: string;
            /** Version Number */
            version_number?: number | null;
        };
        /** DraftSavedResponse */
        DraftSavedResponse: {
            /**
             * Saved At
             * Format: date-time
             */
            saved_at: string;
        };
        /** DuplicateRequest */
        DuplicateRequest: {
            /**
             * Version Id
             * @description Defaults to the latest version
             */
            version_id?: string | null;
        };
        /** EndRoomRequest */
        EndRoomRequest: {
            /** Recording Url */
            recording_url?: string | null;
        };
        /**
         * EnrolApplicationRequest
         * @description Place the learner from an approved application into a class of the same program.
         */
        EnrolApplicationRequest: {
            /** Capacity Override Reason */
            capacity_override_reason?: string | null;
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Notes */
            notes?: string | null;
        };
        /** EnrolmentListResponse */
        EnrolmentListResponse: {
            /** Items */
            items: components["schemas"]["EnrolmentResponse"][];
        };
        /** EnrolmentResponse */
        EnrolmentResponse: {
            /** Application Id */
            application_id?: string | null;
            /** Capacity Override Reason */
            capacity_override_reason?: string | null;
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Class Name */
            class_name?: string | null;
            /**
             * Enrolled At
             * Format: date-time
             */
            enrolled_at: string;
            /** Enrolled By Account Id */
            enrolled_by_account_id?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Learner Name */
            learner_name?: string | null;
            /**
             * Learner Profile Id
             * Format: uuid
             */
            learner_profile_id: string;
            /** Notes */
            notes?: string | null;
            /**
             * Program Id
             * Format: uuid
             */
            program_id: string;
            /**
             * Status
             * @enum {string}
             */
            status: "active" | "withdrawn" | "completed";
            /** Withdrawal Reason */
            withdrawal_reason?: string | null;
            /** Withdrawn At */
            withdrawn_at?: string | null;
        };
        /** EventIn */
        EventIn: {
            /** Assignment Id */
            assignment_id?: string | null;
            /** Block Id */
            block_id?: string | null;
            /** Elapsed Ms */
            elapsed_ms?: number | null;
            /**
             * Event Type
             * @enum {string}
             */
            event_type: "activity_opened" | "answer_changed" | "hint_opened" | "feedback_viewed";
        };
        /** EventsRequest */
        EventsRequest: {
            /** Events */
            events: components["schemas"]["EventIn"][];
        };
        /** EventsResponse */
        EventsResponse: {
            /** Recorded */
            recorded: number;
        };
        /** FamilyApplicationResponse */
        FamilyApplicationResponse: {
            /** Application Id */
            application_id: string;
            /** Learner Id */
            learner_id?: string | null;
            /** Learner Name */
            learner_name: string;
            /** Program Slug */
            program_slug: string;
            /** Program Title */
            program_title: string;
            /** Reference */
            reference?: string | null;
            /**
             * Stage
             * @enum {string}
             */
            stage: "received" | "under_review" | "verifying_relationship" | "records_open" | "not_offered" | "withdrawn";
            /** Stage Text */
            stage_text: string;
            /** Status */
            status: string;
            /** Submitted At */
            submitted_at?: string | null;
        };
        /** FamilyAttendanceResponse */
        FamilyAttendanceResponse: {
            /** Absent */
            absent: number;
            /** Attended */
            attended: number;
            /** Excused */
            excused: number;
            /** Held */
            held: number;
            /** Late */
            late: number;
            /** Not Recorded */
            not_recorded: number;
            /** Sentence */
            sentence: string;
        };
        /** FamilyHomeResponse */
        FamilyHomeResponse: {
            /** Applications */
            applications: components["schemas"]["FamilyApplicationResponse"][];
            /** Children */
            children: components["schemas"]["ChildSummaryResponse"][];
        };
        /** FamilyReportSectionResponse */
        FamilyReportSectionResponse: {
            /** Body */
            body: string;
            /** Key */
            key: string;
            /** Title */
            title: string;
        };
        /** FocusAreaResponse */
        FocusAreaResponse: {
            /** Code */
            code: string;
            /**
             * Domain
             * @enum {string}
             */
            domain: "competency" | "value" | "process";
            /** Label */
            label: string;
            /**
             * Look For
             * @description Jjenga Code example of observable behaviour, not a KICD descriptor
             */
            look_for: string;
        };
        /** FocusCandidateResponse */
        FocusCandidateResponse: {
            /**
             * Enrolment Id
             * Format: uuid
             */
            enrolment_id: string;
            /** Learner Name */
            learner_name: string;
            /** Reason */
            reason: string;
            suggested_area?: components["schemas"]["FocusAreaResponse"] | null;
        };
        /** GoalResponse */
        GoalResponse: {
            /** From Title */
            from_title: string;
            /** Set On */
            set_on?: string | null;
            /**
             * Source
             * @enum {string}
             */
            source: "work" | "report";
            /** Text */
            text: string;
        };
        /** GoalStatusRequest */
        GoalStatusRequest: {
            /**
             * Status
             * @enum {string}
             */
            status: "open" | "done" | "dropped";
        };
        /**
         * GuardianAuthorityCheckResponse
         * @description Immutable administrative verification audit entry for a guardian-learner link.
         */
        GuardianAuthorityCheckResponse: {
            /**
             * Checked At
             * Format: date-time
             */
            checked_at: string;
            decision: components["schemas"]["AuthorityCheckDecision"];
            /** Evidence Summary */
            evidence_summary: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Link Id
             * Format: uuid
             */
            link_id: string;
            /** Metadata */
            metadata?: {
                [key: string]: unknown;
            } | null;
            /**
             * Reviewer Account Id
             * Format: uuid
             */
            reviewer_account_id: string;
            /** Verification Method */
            verification_method: string;
        };
        /**
         * GuardianAuthorityDecisionResponse
         * @description Updated guardian-learner relationship and the recorded authority check entry.
         */
        GuardianAuthorityDecisionResponse: {
            latest_check: components["schemas"]["GuardianAuthorityCheckResponse"];
            relationship: components["schemas"]["GuardianLearnerLinkResponse"];
        };
        /**
         * GuardianAuthorityScope
         * @description Scope of a guardian's authority over a learner.
         * @enum {string}
         */
        GuardianAuthorityScope: "full_legal_guardian" | "primary_caregiver" | "emergency_only" | "adult_learner_authorized";
        /**
         * GuardianAuthorityStatus
         * @description Verification lifecycle status of a guardian-learner relationship.
         * @enum {string}
         */
        GuardianAuthorityStatus: "pending_verification" | "verified" | "suspended" | "revoked";
        /**
         * GuardianConsentResponse
         * @description Child-specific, purpose-bound consent decision and its event trail.
         */
        GuardianConsentResponse: {
            /** Application Id */
            application_id?: string | null;
            /** Audit Metadata */
            audit_metadata?: {
                [key: string]: unknown;
            } | null;
            /** Content Sha256 */
            content_sha256: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Decided At
             * Format: date-time
             */
            decided_at: string;
            /** Document Slug */
            document_slug: string;
            /**
             * Document Version Id
             * Format: uuid
             */
            document_version_id: string;
            /** Events */
            events?: components["schemas"]["ConsentEventResponse"][];
            /** Guardian Profile Id */
            guardian_profile_id?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Is Mandatory */
            is_mandatory: boolean;
            /** Learner Profile Id */
            learner_profile_id?: string | null;
            purpose_category: components["schemas"]["ConsentCategory"];
            /** Purpose Code */
            purpose_code: string;
            /**
             * Purpose Id
             * Format: uuid
             */
            purpose_id: string;
            /** Purpose Title */
            purpose_title: string;
            /** Signer Email */
            signer_email: string;
            /** Signer Name */
            signer_name: string;
            status: components["schemas"]["ConsentDecisionStatus"];
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Version Number */
            version_number: number;
            /** Withdrawal Reason */
            withdrawal_reason?: string | null;
            /** Withdrawn At */
            withdrawn_at?: string | null;
        };
        /**
         * GuardianLearnerLinkResponse
         * @description Relationship between a guardian and learner with individual authority and verification.
         */
        GuardianLearnerLinkResponse: {
            /** Adult Authorization Evidence */
            adult_authorization_evidence?: string | null;
            /** Adult Authorization Recorded At */
            adult_authorization_recorded_at?: string | null;
            /** Authority Checks */
            authority_checks?: components["schemas"]["GuardianAuthorityCheckResponse"][];
            authority_scope: components["schemas"]["GuardianAuthorityScope"];
            /** Can Access Records */
            can_access_records: boolean;
            /** Can Authorize Medical */
            can_authorize_medical: boolean;
            /** Can Pickup */
            can_pickup: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Expires At */
            expires_at?: string | null;
            /**
             * Guardian Profile Id
             * Format: uuid
             */
            guardian_profile_id: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Is Primary Contact */
            is_primary_contact: boolean;
            /**
             * Learner Profile Id
             * Format: uuid
             */
            learner_profile_id: string;
            /** Notes */
            notes?: string | null;
            relationship: components["schemas"]["GuardianLearnerRelationship"];
            /** Revoked At */
            revoked_at?: string | null;
            /** Revoked By Account Id */
            revoked_by_account_id?: string | null;
            status: components["schemas"]["GuardianAuthorityStatus"];
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Verified At */
            verified_at?: string | null;
            /** Verified By Account Id */
            verified_by_account_id?: string | null;
        };
        /**
         * GuardianLearnerRelationship
         * @description Relationship between a guardian and a learner.
         * @enum {string}
         */
        GuardianLearnerRelationship: "parent" | "guardian" | "grandparent" | "sibling" | "other";
        /**
         * GuardianProfileDetailResponse
         * @description Complete guardian profile details, links, acceptances, and consents.
         */
        GuardianProfileDetailResponse: {
            /** Consents */
            consents: components["schemas"]["GuardianConsentResponse"][];
            /** Document Acceptances */
            document_acceptances: components["schemas"]["DocumentAcceptanceResponse"][];
            profile: components["schemas"]["GuardianProfileResponse"];
            /** Relationships */
            relationships: components["schemas"]["GuardianLearnerLinkResponse"][];
        };
        /**
         * GuardianProfileResponse
         * @description Permanent guardian identity and authoritative contact record.
         */
        GuardianProfileResponse: {
            /** Account Id */
            account_id?: string | null;
            /** Alternative Phone */
            alternative_phone?: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Email */
            email: string;
            /** First Name */
            first_name: string;
            /** Full Name */
            full_name: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Identity Verified */
            identity_verified: boolean;
            /** Identity Verified At */
            identity_verified_at?: string | null;
            /** Last Name */
            last_name: string;
            /** Notes */
            notes?: string | null;
            /** Phone */
            phone?: string | null;
            preferred_contact_channel: components["schemas"]["PreferredContactChannel"];
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Verified By Account Id */
            verified_by_account_id?: string | null;
        };
        /**
         * GuardianRelationship
         * @description The applicant's relationship to the learner.
         * @enum {string}
         */
        GuardianRelationship: "parent" | "guardian" | "grandparent" | "sibling" | "other";
        /** HeldSessionResponse */
        HeldSessionResponse: {
            /** Class Name */
            class_name: string;
            /**
             * On
             * Format: date
             */
            on: string;
            /** Session Id */
            session_id: string;
            /** Status */
            status?: ("present" | "late" | "absent" | "excused") | null;
            /** Topic */
            topic?: string | null;
        };
        /**
         * InitialConsentDecisionStatus
         * @description Explicit initial consent decision required when recording a new decision.
         * @enum {string}
         */
        InitialConsentDecisionStatus: "granted" | "denied";
        /** InvitationPreviewResponse */
        InvitationPreviewResponse: {
            /**
             * Children First Names
             * @default []
             */
            children_first_names: string[];
            /** Expires At */
            expires_at?: string | null;
            /** Guardian First Name */
            guardian_first_name?: string | null;
            /** Masked Email */
            masked_email?: string | null;
            /**
             * State
             * @enum {string}
             */
            state: "valid" | "used" | "expired" | "revoked" | "invalid";
        };
        /** InvitationStatusResponse */
        InvitationStatusResponse: {
            /** Accepted At */
            accepted_at?: string | null;
            /** Can Invite */
            can_invite: boolean;
            /** Created At */
            created_at?: string | null;
            /** Email */
            email: string;
            /** Expires At */
            expires_at?: string | null;
            /** Identity Verified */
            identity_verified: boolean;
            /**
             * State
             * @enum {string}
             */
            state: "none" | "pending" | "expired" | "revoked" | "accepted";
        };
        /** InvitationTokenRequest */
        InvitationTokenRequest: {
            /** Token */
            token: string;
        };
        /** IssuedInvitationResponse */
        IssuedInvitationResponse: {
            /** Email */
            email: string;
            /**
             * Email Queued
             * @description True when the link was also queued to be emailed.
             */
            email_queued: boolean;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /** Invitation Id */
            invitation_id: string;
            /**
             * Invite Path
             * @description Path (with the token in the fragment) to send to the parent. Shown once.
             */
            invite_path: string;
        };
        /** LearnerAssignmentListResponse */
        LearnerAssignmentListResponse: {
            /** Items */
            items: components["schemas"]["LearnerAssignmentSummaryResponse"][];
        };
        /** LearnerAssignmentResponse */
        LearnerAssignmentResponse: {
            /** Activity Title */
            activity_title: string;
            /** Assignment Id */
            assignment_id: string;
            /** Attempts */
            attempts: components["schemas"]["LearnerAttemptResponse"][];
            /** Blocks */
            blocks: components["schemas"]["LearnerBlockResponse"][];
            /** Can Submit */
            can_submit: boolean;
            /** Category */
            category: string;
            /** Class Name */
            class_name: string;
            draft?: components["schemas"]["LearnerDraftResponse"] | null;
            /** Due On */
            due_on?: string | null;
            /** Instructions */
            instructions?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "open" | "closed";
            /** Title */
            title: string;
        };
        /** LearnerAssignmentSummaryResponse */
        LearnerAssignmentSummaryResponse: {
            /** Assignment Id */
            assignment_id: string;
            /** Category */
            category: string;
            /** Class Name */
            class_name: string;
            /** Due On */
            due_on?: string | null;
            /** Is Lesson */
            is_lesson: boolean;
            /** Latest Attempt */
            latest_attempt?: number | null;
            /**
             * State
             * @enum {string}
             */
            state: "to_do" | "in_progress" | "waiting" | "improve" | "done" | "closed";
            /** Title */
            title: string;
        };
        /** LearnerAttemptResponse */
        LearnerAttemptResponse: {
            /**
             * Answers
             * @default {}
             */
            answers: {
                [key: string]: unknown;
            };
            /** Attempt */
            attempt: number;
            /** Evidence Note */
            evidence_note?: string | null;
            /** Evidence Url */
            evidence_url?: string | null;
            /** Feedback */
            feedback?: string | null;
            /** Next Step */
            next_step?: string | null;
            /** Reviewed At */
            reviewed_at?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "submitted" | "reviewed" | "revision_requested";
            /** Submission Id */
            submission_id: string;
            /** Submitted At */
            submitted_at?: string | null;
        };
        /** LearnerAttemptsResponse */
        LearnerAttemptsResponse: {
            /** Attempts */
            attempts: components["schemas"]["AttemptResponse"][];
            /**
             * Enrolment Id
             * Format: uuid
             */
            enrolment_id: string;
            /** Learner Name */
            learner_name: string;
            /**
             * Progress
             * @enum {string}
             */
            progress: "not_started" | "submitted" | "reviewed" | "revision_requested";
        };
        /** LearnerBlockResponse */
        LearnerBlockResponse: {
            /** Data */
            data: {
                [key: string]: unknown;
            };
            /** Id */
            id: string;
            /** Type */
            type: string;
        };
        /** LearnerClassResponse */
        LearnerClassResponse: {
            /** Class Id */
            class_id: string;
            /** Class Name */
            class_name: string;
            /** Program Title */
            program_title: string;
            /** Teacher Name */
            teacher_name?: string | null;
        };
        /** LearnerDraftResponse */
        LearnerDraftResponse: {
            /**
             * Answers
             * @default {}
             */
            answers: {
                [key: string]: unknown;
            };
            /** Evidence Note */
            evidence_note?: string | null;
            /** Evidence Url */
            evidence_url?: string | null;
            /** Updated At */
            updated_at?: string | null;
        };
        /** LearnerFeedbackEntry */
        LearnerFeedbackEntry: {
            /** Assignment Id */
            assignment_id: string;
            /** Assignment Title */
            assignment_title: string;
            /** Attempt */
            attempt: number;
            /** Class Name */
            class_name: string;
            /** Feedback */
            feedback?: string | null;
            /** Next Step */
            next_step?: string | null;
            /** Reviewed At */
            reviewed_at?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "reviewed" | "revision_requested";
            /** Submission Id */
            submission_id: string;
        };
        /** LearnerFeedbackListResponse */
        LearnerFeedbackListResponse: {
            /** Items */
            items: components["schemas"]["LearnerFeedbackEntry"][];
        };
        /** LearnerFeedbackResponse */
        LearnerFeedbackResponse: {
            /** Assignment Title */
            assignment_title: string;
            /** Feedback */
            feedback?: string | null;
            /** Next Step */
            next_step?: string | null;
            /** Reviewed At */
            reviewed_at?: string | null;
            /** Status */
            status: string;
            /** Submission Id */
            submission_id: string;
        };
        /**
         * LearnerGender
         * @description Optional gender value recorded on a learner profile.
         * @enum {string}
         */
        LearnerGender: "female" | "male" | "non_binary" | "prefer_not_to_say";
        /** LearnerGoalItem */
        LearnerGoalItem: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Done At */
            done_at?: string | null;
            /** Goal Id */
            goal_id: string;
            /**
             * Status
             * @enum {string}
             */
            status: "open" | "done";
            /** Text */
            text: string;
        };
        /** LearnerGoalsResponse */
        LearnerGoalsResponse: {
            /** From Teacher */
            from_teacher: components["schemas"]["TeacherNextStep"][];
            /** Mine */
            mine: components["schemas"]["LearnerGoalItem"][];
        };
        /** LearnerGrowthResponse */
        LearnerGrowthResponse: {
            /**
             * Assessments
             * @description Project assessments, newest first; kept apart from competencies and values
             */
            assessments: components["schemas"]["ProjectAssessmentResponse"][];
            /** Attendance */
            attendance: components["schemas"]["AttendanceMarkResponse"][];
            attendance_summary: components["schemas"]["AttendanceContextResponse"];
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Class Name */
            class_name: string;
            /** Coverage */
            coverage: components["schemas"]["CoverageItemResponse"][];
            /**
             * Enrolled On
             * Format: date
             */
            enrolled_on: string;
            /**
             * Enrolment Id
             * Format: uuid
             */
            enrolment_id: string;
            /** Enrolment Status */
            enrolment_status: string;
            /** Learner Name */
            learner_name: string;
            /** Observations */
            observations: components["schemas"]["ObservationResponse"][];
            /** Program Title */
            program_title: string;
            suggested_focus?: components["schemas"]["FocusAreaResponse"] | null;
            /** Suggestions */
            suggestions: components["schemas"]["SuggestionResponse"][];
        };
        /** LearnerHomeResponse */
        LearnerHomeResponse: {
            /** Age Years */
            age_years?: number | null;
            /** Classes */
            classes: components["schemas"]["LearnerClassResponse"][];
            /** First Name */
            first_name: string;
            /** Greeting */
            greeting: string;
            /** Learner Id */
            learner_id: string;
            /** Recent Feedback */
            recent_feedback: components["schemas"]["LearnerFeedbackResponse"][];
            /** Upcoming Sessions */
            upcoming_sessions: components["schemas"]["LearnerSessionResponse"][];
        };
        /**
         * LearnerProfileDetailResponse
         * @description Authorized detail view of a learner profile including guardian links and consents.
         */
        LearnerProfileDetailResponse: {
            /** Consents */
            consents: components["schemas"]["GuardianConsentResponse"][];
            profile: components["schemas"]["LearnerProfileResponse"];
            /** Relationships */
            relationships: components["schemas"]["GuardianLearnerLinkResponse"][];
        };
        /**
         * LearnerProfileResponse
         * @description Permanent learner identity record decoupled from login accounts.
         */
        LearnerProfileResponse: {
            /** Account Id */
            account_id?: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Date Of Birth */
            date_of_birth?: string | null;
            /** Emergency Contact Notes */
            emergency_contact_notes?: string | null;
            /** First Name */
            first_name: string;
            /** Full Name */
            full_name: string;
            gender?: components["schemas"]["LearnerGender"] | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Last Name */
            last_name: string;
            /** Preferred Name */
            preferred_name?: string | null;
            /** Support Needs Notes */
            support_needs_notes?: string | null;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** LearnerReportResponse */
        LearnerReportResponse: {
            /**
             * Audience
             * @enum {string}
             */
            audience: "teacher" | "parent";
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Class Name */
            class_name: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Created By */
            created_by?: string | null;
            /** Editable */
            editable: boolean;
            /**
             * Enrolment Id
             * Format: uuid
             */
            enrolment_id: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Learner Name */
            learner_name: string;
            /**
             * Period End
             * Format: date
             */
            period_end: string;
            /**
             * Period Start
             * Format: date
             */
            period_start: string;
            /** Previous Report Id */
            previous_report_id?: string | null;
            /** Program Title */
            program_title: string;
            /** Released At */
            released_at?: string | null;
            /** Review Note */
            review_note?: string | null;
            /** Reviewed At */
            reviewed_at?: string | null;
            /** Sections */
            sections: components["schemas"]["ReportSectionResponse"][];
            /** @description How many records the draft was built from */
            sources: components["schemas"]["ReportSourcesResponse"];
            /**
             * Status
             * @enum {string}
             */
            status: "draft" | "submitted" | "returned" | "released";
            /** Submitted At */
            submitted_at?: string | null;
            /** Submitted By */
            submitted_by?: string | null;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Version */
            version: number;
        };
        /** LearnerSessionResponse */
        LearnerSessionResponse: {
            /** Class Name */
            class_name: string;
            /** Ends At */
            ends_at?: string | null;
            /** Live Status */
            live_status?: string | null;
            /** Live Url */
            live_url?: string | null;
            /**
             * On
             * Format: date
             */
            on: string;
            /** Session Id */
            session_id: string;
            /** Starts At */
            starts_at?: string | null;
            /** Topic */
            topic?: string | null;
        };
        /**
         * LegalDocumentType
         * @description Institutional legal document types.
         * @enum {string}
         */
        LegalDocumentType: "terms_of_service" | "privacy_notice" | "learner_enrolment_declaration" | "promotional_photography_consent" | "medical_authorization";
        /**
         * LegalDocumentVersionResponse
         * @description Immutable legal document wording and SHA-256 content digest.
         */
        LegalDocumentVersionResponse: {
            /** Content Html */
            content_html?: string | null;
            /** Content Sha256 */
            content_sha256: string;
            /** Content Text */
            content_text: string;
            /**
             * Document Id
             * Format: uuid
             */
            document_id: string;
            /** Effective From */
            effective_from?: string | null;
            /** Effective To */
            effective_to?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Is Active */
            is_active: boolean;
            /** Published At */
            published_at?: string | null;
            /** Version Number */
            version_number: number;
        };
        /** LibraryItemResponse */
        LibraryItemResponse: {
            /**
             * Activity Id
             * Format: uuid
             */
            activity_id: string;
            /** Block Count */
            block_count: number;
            /**
             * Category
             * @enum {string}
             */
            category: "lesson" | "worksheet" | "quiz" | "interactive_video" | "branching" | "coding" | "project" | "reflection";
            /** Has Unpublished Changes */
            has_unpublished_changes: boolean;
            /** Is Mine */
            is_mine: boolean;
            /** Is Template */
            is_template: boolean;
            /** Latest Version */
            latest_version?: number | null;
            /** Latest Version Id */
            latest_version_id?: string | null;
            /** Owner Name */
            owner_name: string;
            /** Published At */
            published_at?: string | null;
            /** Summary */
            summary?: string | null;
            /** Title */
            title: string;
        };
        /** LibraryResponse */
        LibraryResponse: {
            contract: components["schemas"]["BlockContractResponse"];
            /** Items */
            items: components["schemas"]["LibraryItemResponse"][];
        };
        /** LiveClassListResponse */
        LiveClassListResponse: {
            /** Bigbluebutton Configured */
            bigbluebutton_configured: boolean;
            /** Items */
            items: components["schemas"]["LiveClassSessionResponse"][];
        };
        /** LiveClassSessionResponse */
        LiveClassSessionResponse: {
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Class Name */
            class_name: string;
            /** Ends At */
            ends_at?: string | null;
            room?: components["schemas"]["LiveRoomResponse"] | null;
            /**
             * Scheduled On
             * Format: date
             */
            scheduled_on: string;
            /**
             * Session Id
             * Format: uuid
             */
            session_id: string;
            /** Session Status */
            session_status: string;
            /** Starts At */
            starts_at?: string | null;
            /** Topic */
            topic?: string | null;
        };
        /** LiveRoomResponse */
        LiveRoomResponse: {
            /** Ended At */
            ended_at?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Join Url */
            join_url: string;
            /** Notes */
            notes?: string | null;
            /** Opened At */
            opened_at?: string | null;
            /**
             * Provider
             * @enum {string}
             */
            provider: "external_link" | "bigbluebutton";
            /** Recording Url */
            recording_url?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "ready" | "open" | "ended";
        };
        /** LivenessResponse */
        LivenessResponse: {
            /**
             * Service
             * @default jjenga-lms-api
             * @constant
             */
            service: "jjenga-lms-api";
            /**
             * Status
             * @default ok
             * @constant
             */
            status: "ok";
            /**
             * Version
             * @default 0.1.0
             */
            version: string;
        };
        /** MarkReadRequest */
        MarkReadRequest: {
            /**
             * Ids
             * @description Omit to mark everything as read.
             */
            ids?: string[] | null;
        };
        /** MarkReadResponse */
        MarkReadResponse: {
            /** Marked */
            marked: number;
        };
        /**
         * MatchApplicationProfilesRequest
         * @description Payload to match an enrolment application to guardian and learner profiles.
         */
        MatchApplicationProfilesRequest: {
            /**
             * Guardian Profile Id
             * Format: uuid
             */
            guardian_profile_id: string;
            /**
             * Learner Profile Id
             * Format: uuid
             */
            learner_profile_id: string;
            /** Matching Notes */
            matching_notes: string;
        };
        /** MeetingClass */
        MeetingClass: {
            /** Assignment Count */
            assignment_count: number;
            /** Class Id */
            class_id: string;
            /** Covered */
            covered: components["schemas"]["MeetingCoverage"][];
            /** Lead Teacher */
            lead_teacher?: string | null;
            /** Name */
            name: string;
        };
        /** MeetingClassGap */
        MeetingClassGap: {
            /** Class Id */
            class_id: string;
            /** Covered */
            covered: number;
            /** Missing */
            missing: string[];
            /** Name */
            name: string;
        };
        /** MeetingCoverage */
        MeetingCoverage: {
            /** Assignments */
            assignments: number;
            /** Skill Id */
            skill_id: string;
        };
        /** MeetingNewActivity */
        MeetingNewActivity: {
            /** Activity Id */
            activity_id: string;
            /**
             * Published At
             * Format: date-time
             */
            published_at: string;
            /** Tagged */
            tagged: boolean;
            /** Title */
            title: string;
            /** Version */
            version: number;
        };
        /** MeetingPendingChange */
        MeetingPendingChange: {
            /** Change Id */
            change_id: string;
            /** Into Skill Name */
            into_skill_name?: string | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "add" | "edit" | "merge" | "retire";
            /** Payload */
            payload: {
                [key: string]: unknown;
            };
            /**
             * Proposed At
             * Format: date-time
             */
            proposed_at: string;
            /** Proposed By */
            proposed_by?: string | null;
            /** Reason */
            reason?: string | null;
            /** Skill Name */
            skill_name?: string | null;
        };
        /** MeetingRecord */
        MeetingRecord: {
            /**
             * Held On
             * Format: date
             */
            held_on: string;
            /** Meeting Id */
            meeting_id: string;
            /** Notes */
            notes?: string | null;
            /** Recorded By */
            recorded_by?: string | null;
        };
        /** MeetingSkill */
        MeetingSkill: {
            /** Activity Count */
            activity_count: number;
            /**
             * Area
             * @enum {string}
             */
            area: "technical" | "creative" | "communication" | "business" | "teamwork";
            /** Name */
            name: string;
            /** Skill Id */
            skill_id: string;
        };
        /** MeetingStuckSkill */
        MeetingStuckSkill: {
            /**
             * Area
             * @enum {string}
             */
            area: "technical" | "creative" | "communication" | "business" | "teamwork";
            /** Learners */
            learners: number;
            /** Name */
            name: string;
            /** Skill Id */
            skill_id: string;
        };
        /** MeetingTeacherContent */
        MeetingTeacherContent: {
            /** Activities */
            activities: components["schemas"]["MeetingNewActivity"][];
            /** Count */
            count: number;
            /** Teacher */
            teacher?: string | null;
        };
        /**
         * MfaAssuranceLevel
         * @description Authenticator Assurance Level verified for the session.
         * @enum {string}
         */
        MfaAssuranceLevel: "aal1" | "aal2";
        /**
         * MfaContextResponse
         * @description Multi-factor authentication posture for the current session.
         */
        MfaContextResponse: {
            /** @description Verified Authenticator Assurance Level for the current session. */
            assurance_level: components["schemas"]["MfaAssuranceLevel"];
            /**
             * Enrolled
             * @description True when a verified TOTP authenticator factor is enrolled for this identity.
             */
            enrolled: boolean;
            /**
             * Factor Id
             * @description Identifier of the enrolled TOTP factor when available.
             */
            factor_id?: string | null;
            /**
             * Required
             * @description True when the account's assigned role requires MFA (aal2) verification.
             */
            required: boolean;
            /**
             * Verified At
             * @description Timestamp when MFA was verified for this session.
             */
            verified_at?: string | null;
        };
        /**
         * MfaTotpEnrolRequest
         * @description Request payload for enrolling a new TOTP authenticator factor.
         */
        MfaTotpEnrolRequest: {
            /**
             * Friendly Name
             * @description Human-friendly label for the authenticator factor.
             * @default Jjenga Code Authenticator
             */
            friendly_name: string;
        };
        /**
         * MfaTotpEnrolResponse
         * @description TOTP enrolment secret and QR code returned by the identity provider.
         */
        MfaTotpEnrolResponse: {
            /** Factor Id */
            factor_id: string;
            /** Friendly Name */
            friendly_name: string;
            /**
             * Qr Code
             * @description SVG or data URI representation of the TOTP QR code.
             */
            qr_code: string;
            /**
             * Secret
             * @description Base32 manual entry key for authenticator apps.
             */
            secret: string;
            /**
             * Uri
             * @description Standard otpauth:// provisioning URI.
             */
            uri: string;
        };
        /**
         * MfaTotpVerifyRequest
         * @description Request payload for challenging and verifying a 6-digit TOTP code.
         */
        MfaTotpVerifyRequest: {
            /**
             * Code
             * @description 6-digit numeric code generated by the authenticator app.
             */
            code: string;
            /**
             * Factor Id
             * @description Identifier of the TOTP factor being verified.
             */
            factor_id: string;
        };
        /** NotificationListResponse */
        NotificationListResponse: {
            /** Items */
            items: components["schemas"]["NotificationResponse"][];
            /** Unread */
            unread: number;
        };
        /** NotificationResponse */
        NotificationResponse: {
            /** Body */
            body: string;
            /**
             * Category
             * @enum {string}
             */
            category: "account" | "applications" | "live_classes";
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Event Type */
            event_type: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Link Is External */
            link_is_external: boolean;
            /** Link Label */
            link_label?: string | null;
            /** Link Url */
            link_url?: string | null;
            /** Read At */
            read_at?: string | null;
            /** Title */
            title: string;
        };
        /** ObservationFrameworkResponse */
        ObservationFrameworkResponse: {
            /** Competencies */
            competencies: components["schemas"]["FocusAreaResponse"][];
            process: components["schemas"]["FocusAreaResponse"];
            /** Values */
            values: components["schemas"]["FocusAreaResponse"][];
        };
        /** ObservationResponse */
        ObservationResponse: {
            /**
             * Domain
             * @enum {string}
             */
            domain: "competency" | "value" | "process";
            /** Evidence Note */
            evidence_note?: string | null;
            /** Feedback Given */
            feedback_given?: string | null;
            /** Focus */
            focus: string;
            /** Focus Label */
            focus_label: string;
            /** Follow Up Note */
            follow_up_note?: string | null;
            /** Followed Up At */
            followed_up_at?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Next Step */
            next_step?: string | null;
            /** Next Step Status */
            next_step_status?: ("open" | "done" | "dropped") | null;
            /** Observation */
            observation: string;
            /**
             * Observed On
             * Format: date
             */
            observed_on: string;
            /**
             * Recorded At
             * Format: date-time
             */
            recorded_at: string;
            /** Recorded By */
            recorded_by?: string | null;
            /** Session Id */
            session_id?: string | null;
        };
        /** OpenNextStepResponse */
        OpenNextStepResponse: {
            /**
             * Agreed On
             * Format: date
             */
            agreed_on: string;
            /**
             * Item Id
             * Format: uuid
             */
            item_id: string;
            /** Next Step */
            next_step: string;
            /**
             * Source
             * @enum {string}
             */
            source: "observation" | "assessment";
        };
        /**
         * PaginatedAccountListResponse
         * @description Paginated collection of active accounts for profile attachment.
         */
        PaginatedAccountListResponse: {
            /** Items */
            items: components["schemas"]["AdminAccountSummaryResponse"][];
            /**
             * Page
             * @default 1
             */
            page: number;
            /**
             * Page Size
             * @default 20
             */
            page_size: number;
            /** Total */
            total: number;
            /**
             * Total Pages
             * @default 1
             */
            total_pages: number;
        };
        /**
         * PaginatedApplicationListResponse
         * @description Paginated collection of enrolment applications for administration.
         */
        PaginatedApplicationListResponse: {
            /** Items */
            items: components["schemas"]["AdminApplicationSummaryResponse"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Total */
            total: number;
            /** Total Pages */
            total_pages: number;
        };
        /**
         * PaginatedConsentListResponse
         * @description Paginated guardian consent list.
         */
        PaginatedConsentListResponse: {
            /** Items */
            items: components["schemas"]["GuardianConsentResponse"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Total */
            total: number;
            /** Total Pages */
            total_pages: number;
        };
        /**
         * PaginatedDocumentAcceptanceListResponse
         * @description Paginated legal document acceptance list.
         */
        PaginatedDocumentAcceptanceListResponse: {
            /** Items */
            items: components["schemas"]["DocumentAcceptanceResponse"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Total */
            total: number;
            /** Total Pages */
            total_pages: number;
        };
        /**
         * PaginatedGuardianListResponse
         * @description Paginated guardian profile list.
         */
        PaginatedGuardianListResponse: {
            /** Items */
            items: components["schemas"]["GuardianProfileResponse"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Total */
            total: number;
            /** Total Pages */
            total_pages: number;
        };
        /**
         * PaginatedLearnerListResponse
         * @description Paginated learner profile list.
         */
        PaginatedLearnerListResponse: {
            /** Items */
            items: components["schemas"]["LearnerProfileResponse"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Total */
            total: number;
            /** Total Pages */
            total_pages: number;
        };
        /**
         * PaginatedProgramListResponse
         * @description Paginated collection of programs for administrator catalogue.
         */
        PaginatedProgramListResponse: {
            /** Items */
            items: components["schemas"]["AdminProgramSummaryResponse"][];
            /**
             * Page
             * @default 1
             */
            page: number;
            /**
             * Page Size
             * @default 50
             */
            page_size: number;
            /** Total */
            total: number;
            /**
             * Total Pages
             * @default 1
             */
            total_pages: number;
        };
        /**
         * Pathway
         * @description The three learning pathway categories offered by Jjenga Code.
         * @enum {string}
         */
        Pathway: "school_term" | "saturday_club" | "holiday";
        /**
         * PortalConsentHistoryResponse
         * @description Authorized acceptance and consent history for the current portal user.
         */
        PortalConsentHistoryResponse: {
            /** Consents */
            consents: components["schemas"]["GuardianConsentResponse"][];
            /** Document Acceptances */
            document_acceptances: components["schemas"]["DocumentAcceptanceResponse"][];
        };
        /**
         * PortalFamilyContextResponse
         * @description Self-service family context for an authenticated guardian or learner.
         */
        PortalFamilyContextResponse: {
            /** Authorized Learners */
            authorized_learners: components["schemas"]["LearnerProfileResponse"][];
            guardian_profile?: components["schemas"]["GuardianProfileResponse"] | null;
            own_learner_profile?: components["schemas"]["LearnerProfileResponse"] | null;
            /** Relationships */
            relationships: components["schemas"]["GuardianLearnerLinkResponse"][];
        };
        /**
         * PortalRole
         * @description Explicit LMS roles assignable to an approved account.
         * @enum {string}
         */
        PortalRole: "administrator" | "teacher" | "parent" | "learner";
        /** PortfolioItem */
        PortfolioItem: {
            /** Assignment Title */
            assignment_title: string;
            /** Category */
            category: string;
            /** Class Name */
            class_name: string;
            /** Evidence Note */
            evidence_note?: string | null;
            /** Evidence Url */
            evidence_url?: string | null;
            /** Featured */
            featured: boolean;
            /** Feedback */
            feedback?: string | null;
            /** For Whom */
            for_whom?: string | null;
            /** Problem */
            problem?: string | null;
            /** Reviewed At */
            reviewed_at?: string | null;
            /** Story Updated At */
            story_updated_at?: string | null;
            /** Submission Id */
            submission_id: string;
            /** What I Built */
            what_i_built?: string | null;
            /** What I Changed */
            what_i_changed?: string | null;
        };
        /** PortfolioResponse */
        PortfolioResponse: {
            /** Items */
            items: components["schemas"]["PortfolioItem"][];
        };
        /** PortfolioStoryRequest */
        PortfolioStoryRequest: {
            /**
             * Featured
             * @default true
             */
            featured: boolean;
            /** For Whom */
            for_whom?: string | null;
            /** Problem */
            problem?: string | null;
            /** What I Built */
            what_i_built?: string | null;
            /** What I Changed */
            what_i_changed?: string | null;
        };
        /** PreferenceListResponse */
        PreferenceListResponse: {
            /** Items */
            items: components["schemas"]["PreferenceResponse"][];
        };
        /** PreferenceResponse */
        PreferenceResponse: {
            /**
             * Category
             * @enum {string}
             */
            category: "applications" | "live_classes";
            /** Email Enabled */
            email_enabled: boolean;
        };
        /**
         * PreferredContactChannel
         * @description Preferred communication channel for a guardian.
         * @enum {string}
         */
        PreferredContactChannel: "email" | "phone" | "whatsapp" | "sms";
        /** ProgramClassDetailResponse */
        ProgramClassDetailResponse: {
            /** Program Active Enrolment Count */
            program_active_enrolment_count: number;
            /** Program Capacity */
            program_capacity?: number | null;
            program_class: components["schemas"]["ProgramClassResponse"];
            /** Program Title */
            program_title: string;
            /** Roster */
            roster: components["schemas"]["EnrolmentResponse"][];
        };
        /** ProgramClassListResponse */
        ProgramClassListResponse: {
            /** Items */
            items: components["schemas"]["ProgramClassResponse"][];
            /** Program Active Enrolment Count */
            program_active_enrolment_count: number;
            /** Program Capacity */
            program_capacity?: number | null;
            /**
             * Program Id
             * Format: uuid
             */
            program_id: string;
            /** Program Is Full */
            program_is_full: boolean;
            /** Program Title */
            program_title: string;
        };
        /** ProgramClassResponse */
        ProgramClassResponse: {
            /** Accepts Enrolments */
            accepts_enrolments: boolean;
            /** Active Enrolment Count */
            active_enrolment_count: number;
            /** Capacity */
            capacity?: number | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Ends On */
            ends_on?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Is Full */
            is_full: boolean;
            /** Lead Teacher Account Id */
            lead_teacher_account_id?: string | null;
            /** Lead Teacher Email */
            lead_teacher_email?: string | null;
            /** Name */
            name: string;
            /**
             * Program Id
             * Format: uuid
             */
            program_id: string;
            /** Schedule Notes */
            schedule_notes?: string | null;
            /** Starts On */
            starts_on?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "planned" | "active" | "completed" | "cancelled";
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /**
         * ProgramDelivery
         * @description How a program is delivered to learners.
         * @enum {string}
         */
        ProgramDelivery: "in_person" | "online" | "hybrid";
        /**
         * ProgramDetailResponse
         * @description Full public details of a published program including rich description.
         */
        ProgramDetailResponse: {
            /** Applications Close At */
            applications_close_at: string | null;
            /** Applications Enabled */
            applications_enabled: boolean;
            /** Applications Open At */
            applications_open_at: string | null;
            delivery: components["schemas"]["ProgramDelivery"];
            /** Description */
            description: string;
            /** Display Order */
            display_order: number;
            /** Ends On */
            ends_on: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Max Age Years */
            max_age_years: number | null;
            /** Max Enrolments */
            max_enrolments: number | null;
            /** Min Age Years */
            min_age_years: number | null;
            pathway: components["schemas"]["Pathway"];
            /**
             * Slug
             * @description URL slug (1-100 lowercase alphanumeric characters with hyphens).
             */
            slug: string;
            /** Starts On */
            starts_on: string | null;
            status: components["schemas"]["ProgramStatus"];
            /** Summary */
            summary: string;
            /** Title */
            title: string;
        };
        /**
         * ProgramListResponse
         * @description Paginated collection of published programs.
         */
        ProgramListResponse: {
            /** Items */
            items: components["schemas"]["ProgramSummaryResponse"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Total */
            total: number;
            /** Total Pages */
            total_pages: number;
        };
        /**
         * ProgramStatus
         * @description Publication lifecycle of a program.
         *
         *     Only 'published' programs are visible in public listings.
         * @enum {string}
         */
        ProgramStatus: "draft" | "published" | "archived";
        /**
         * ProgramSummaryResponse
         * @description Brief public overview of a published program.
         */
        ProgramSummaryResponse: {
            /** Applications Close At */
            applications_close_at: string | null;
            /** Applications Enabled */
            applications_enabled: boolean;
            /** Applications Open At */
            applications_open_at: string | null;
            delivery: components["schemas"]["ProgramDelivery"];
            /** Display Order */
            display_order: number;
            /** Ends On */
            ends_on: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Max Age Years */
            max_age_years: number | null;
            /** Max Enrolments */
            max_enrolments: number | null;
            /** Min Age Years */
            min_age_years: number | null;
            pathway: components["schemas"]["Pathway"];
            /**
             * Slug
             * @description URL slug (1-100 lowercase alphanumeric characters with hyphens).
             */
            slug: string;
            /** Starts On */
            starts_on: string | null;
            status: components["schemas"]["ProgramStatus"];
            /** Summary */
            summary: string;
            /** Title */
            title: string;
        };
        /** ProjectAssessmentResponse */
        ProjectAssessmentResponse: {
            /**
             * Assessed On
             * Format: date
             */
            assessed_on: string;
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Class Name */
            class_name: string;
            /** Contribution */
            contribution?: string | null;
            /** Criteria */
            criteria: components["schemas"]["CriterionResultResponse"][];
            /**
             * Enrolment Id
             * Format: uuid
             */
            enrolment_id: string;
            /** Evidence Note */
            evidence_note?: string | null;
            /** Follow Up Note */
            follow_up_note?: string | null;
            /** Followed Up At */
            followed_up_at?: string | null;
            /** Group Project */
            group_project: boolean;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Learner Name */
            learner_name: string;
            /** Next Step */
            next_step?: string | null;
            /** Next Step Status */
            next_step_status?: ("open" | "done" | "dropped") | null;
            /** Overall Feedback */
            overall_feedback?: string | null;
            /** Project Title */
            project_title: string;
            /** Rated */
            rated: number;
            /**
             * Recorded At
             * Format: date-time
             */
            recorded_at: string;
            /** Recorded By */
            recorded_by?: string | null;
            /**
             * Rubric Id
             * Format: uuid
             */
            rubric_id: string;
            /** Rubric Title */
            rubric_title: string;
            /** Rubric Version */
            rubric_version: number;
            /** Session Id */
            session_id?: string | null;
        };
        /** ProposeSkillChangeRequest */
        ProposeSkillChangeRequest: {
            /** Area */
            area?: ("technical" | "creative" | "communication" | "business" | "teamwork") | null;
            /** Builds On Skill Id */
            builds_on_skill_id?: string | null;
            /**
             * Clear Builds On
             * @default false
             */
            clear_builds_on: boolean;
            /** Description */
            description?: string | null;
            /** Into Skill Id */
            into_skill_id?: string | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "add" | "edit" | "merge" | "retire";
            /** Name */
            name?: string | null;
            /** Reason */
            reason?: string | null;
            /** Skill Id */
            skill_id?: string | null;
        };
        /** PublishRequest */
        PublishRequest: {
            /**
             * Expected Updated At
             * Format: date-time
             */
            expected_updated_at: string;
        };
        /** PublishRubricRequest */
        PublishRubricRequest: {
            /**
             * Based On Rubric Id
             * @description Publish as the next version of this rubric's family
             */
            based_on_rubric_id?: string | null;
            /** Criteria */
            criteria: components["schemas"]["CriterionDraftRequest"][];
            /** Description */
            description?: string | null;
            /** Title */
            title: string;
        };
        /**
         * PublishedLegalDocumentListResponse
         * @description Collection of legal documents that currently have an eligible published version.
         */
        PublishedLegalDocumentListResponse: {
            /** Items */
            items: components["schemas"]["PublishedLegalDocumentResponse"][];
        };
        /**
         * PublishedLegalDocumentResponse
         * @description Public or portal view of a legal document with its currently effective published version.
         */
        PublishedLegalDocumentResponse: {
            active_version: components["schemas"]["LegalDocumentVersionResponse"];
            /** Consent Purposes */
            consent_purposes: components["schemas"]["ConsentPurposeResponse"][];
            /** Description */
            description?: string | null;
            document_type: components["schemas"]["LegalDocumentType"];
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Is Required */
            is_required: boolean;
            /** Slug */
            slug: string;
            /** Title */
            title: string;
        };
        /** RatingRequest */
        RatingRequest: {
            /** Comment */
            comment?: string | null;
            /**
             * Criterion Id
             * Format: uuid
             */
            criterion_id: string;
            /**
             * Level
             * @enum {string}
             */
            level: "beginning" | "developing" | "achieving" | "exceeding";
        };
        /** ReadinessResponse */
        ReadinessResponse: {
            /**
             * Status
             * @default ready
             * @constant
             */
            status: "ready";
        };
        /**
         * RecordApplicationReviewDecisionRequest
         * @description Human review of an enrolment application. Does not create an enrolment.
         */
        RecordApplicationReviewDecisionRequest: {
            /**
             * Decision
             * @enum {string}
             */
            decision: "under_review" | "approved" | "rejected" | "withdrawn";
            /** Decision Notes */
            decision_notes: string;
            /**
             * Expected Status
             * @enum {string}
             */
            expected_status: "submitted" | "under_review" | "approved" | "rejected" | "withdrawn";
        };
        /** RecordAssessmentRequest */
        RecordAssessmentRequest: {
            /** Contribution */
            contribution?: string | null;
            /** Evidence Note */
            evidence_note?: string | null;
            /**
             * Group Project
             * @default false
             */
            group_project: boolean;
            /** Next Step */
            next_step?: string | null;
            /** Overall Feedback */
            overall_feedback?: string | null;
            /** Project Title */
            project_title: string;
            /**
             * Ratings
             * @description Criteria left out were not assessed
             */
            ratings: components["schemas"]["RatingRequest"][];
            /**
             * Rubric Id
             * Format: uuid
             */
            rubric_id: string;
            /** Session Id */
            session_id?: string | null;
        };
        /**
         * RecordAttendanceRequest
         * @description Learners not listed stay 'not recorded'.
         */
        RecordAttendanceRequest: {
            /** Entries */
            entries: components["schemas"]["AttendanceEntryRequest"][];
        };
        /**
         * RecordGuardianAuthorityDecisionRequest
         * @description Payload to record an administrative authority verification or modification decision.
         */
        RecordGuardianAuthorityDecisionRequest: {
            /** Adult Authorization Evidence */
            adult_authorization_evidence?: string | null;
            authority_scope?: components["schemas"]["GuardianAuthorityScope"] | null;
            /** Can Access Records */
            can_access_records?: boolean | null;
            /** Can Authorize Medical */
            can_authorize_medical?: boolean | null;
            /** Can Pickup */
            can_pickup?: boolean | null;
            decision: components["schemas"]["AuthorityCheckDecision"];
            /** Evidence Summary */
            evidence_summary: string;
            expected_status?: components["schemas"]["GuardianAuthorityStatus"] | null;
            /** Expires At */
            expires_at?: string | null;
            /** Idempotency Key */
            idempotency_key?: string | null;
            /** Learner Date Of Birth */
            learner_date_of_birth?: string | null;
            /** Metadata */
            metadata?: {
                [key: string]: unknown;
            } | null;
            /** Verification Method */
            verification_method: string;
        };
        /** RecordMeetingRequest */
        RecordMeetingRequest: {
            /**
             * Held On
             * Format: date
             */
            held_on: string;
            /** Notes */
            notes?: string | null;
        };
        /** RecordObservationRequest */
        RecordObservationRequest: {
            /**
             * Domain
             * @enum {string}
             */
            domain: "competency" | "value" | "process";
            /** Evidence Note */
            evidence_note?: string | null;
            /** Feedback Given */
            feedback_given?: string | null;
            /** Focus */
            focus: string;
            /** Next Step */
            next_step?: string | null;
            /**
             * Observation
             * @description What you saw
             */
            observation: string;
            /**
             * Session Id
             * @description The session it was seen in; the date is taken from the session
             */
            session_id?: string | null;
        };
        /**
         * RecordPortalConsentDecisionRequest
         * @description Payload to record an explicit child-specific consent decision (granted or denied).
         */
        RecordPortalConsentDecisionRequest: {
            /** Audit Metadata */
            audit_metadata?: {
                [key: string]: unknown;
            } | null;
            /**
             * Document Version Id
             * Format: uuid
             */
            document_version_id: string;
            /** Idempotency Key */
            idempotency_key?: string | null;
            /**
             * Learner Profile Id
             * Format: uuid
             */
            learner_profile_id: string;
            /** Purpose Code */
            purpose_code: string;
            /** Signer Name */
            signer_name?: string | null;
            status: components["schemas"]["InitialConsentDecisionStatus"];
        };
        /**
         * RecordPortalDocumentAcceptanceRequest
         * @description Payload to record an explicit legal document version acceptance in the portal.
         */
        RecordPortalDocumentAcceptanceRequest: {
            /** Acceptance Context */
            acceptance_context?: {
                [key: string]: unknown;
            } | null;
            /** Document Slug */
            document_slug?: string | null;
            /**
             * Document Version Id
             * Format: uuid
             */
            document_version_id: string;
            /** Idempotency Key */
            idempotency_key?: string | null;
            /** Signer Name */
            signer_name?: string | null;
        };
        /** RecordSubmissionRequest */
        RecordSubmissionRequest: {
            /** Answers */
            answers?: {
                [key: string]: unknown;
            };
            /** Evidence Note */
            evidence_note?: string | null;
            /** Evidence Url */
            evidence_url?: string | null;
        };
        /** RecordedAssessmentResponse */
        RecordedAssessmentResponse: {
            /**
             * Assessment Id
             * Format: uuid
             */
            assessment_id: string;
            growth: components["schemas"]["LearnerGrowthResponse"];
        };
        /** RecordedObservationResponse */
        RecordedObservationResponse: {
            growth: components["schemas"]["LearnerGrowthResponse"];
            /**
             * Observation Id
             * Format: uuid
             */
            observation_id: string;
        };
        /** ReflectionListResponse */
        ReflectionListResponse: {
            /** Items */
            items: components["schemas"]["ReflectionResponse"][];
            /** Prompts */
            prompts: components["schemas"]["ReflectionPromptsResponse"][];
            /**
             * Sessions To Reflect
             * @description Recent held sessions you have not reflected on — prompts, never required
             */
            sessions_to_reflect: components["schemas"]["SessionToReflectResponse"][];
        };
        /** ReflectionPromptsResponse */
        ReflectionPromptsResponse: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "session" | "learner_support" | "general";
            /** Label */
            label: string;
            /** Notes */
            notes: string;
            /** What To Change */
            what_to_change: string;
            /** What Worked */
            what_worked: string;
        };
        /** ReflectionResponse */
        ReflectionResponse: {
            /** Archived */
            archived: boolean;
            /** Class Id */
            class_id?: string | null;
            /** Class Name */
            class_name?: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Enrolment Id */
            enrolment_id?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "session" | "learner_support" | "general";
            /** Learner Name */
            learner_name?: string | null;
            /** Notes */
            notes?: string | null;
            /**
             * Reflected On
             * Format: date
             */
            reflected_on: string;
            /** Session Id */
            session_id?: string | null;
            /** Session On */
            session_on?: string | null;
            /** Session Topic */
            session_topic?: string | null;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** What To Change */
            what_to_change?: string | null;
            /** What Worked */
            what_worked?: string | null;
        };
        /** RefreshReportRequest */
        RefreshReportRequest: {
            /**
             * Expected Updated At
             * Format: date-time
             */
            expected_updated_at: string;
            /** Period End */
            period_end?: string | null;
            /** Period Start */
            period_start?: string | null;
        };
        /** RegisterEntryResponse */
        RegisterEntryResponse: {
            /**
             * Enrolment Id
             * Format: uuid
             */
            enrolment_id: string;
            /** Enrolment Status */
            enrolment_status: string;
            /** Learner Name */
            learner_name: string;
            /**
             * Learner Profile Id
             * Format: uuid
             */
            learner_profile_id: string;
            /** Note */
            note?: string | null;
            /** Previous Status */
            previous_status?: ("present" | "late" | "absent" | "excused") | null;
            /**
             * Recap Suggested
             * @description Recorded absent at the class's previous held session: offer a short recap
             */
            recap_suggested: boolean;
            /** Recorded At */
            recorded_at?: string | null;
            /**
             * Status
             * @description null means not recorded (never treated as absent)
             */
            status?: ("present" | "late" | "absent" | "excused") | null;
        };
        /** ReleasedReportResponse */
        ReleasedReportResponse: {
            /** Class Name */
            class_name: string;
            /**
             * Period End
             * Format: date
             */
            period_end: string;
            /**
             * Period Start
             * Format: date
             */
            period_start: string;
            /** Program Title */
            program_title: string;
            /** Released At */
            released_at?: string | null;
            /** Report Id */
            report_id: string;
            /** Sections */
            sections: components["schemas"]["FamilyReportSectionResponse"][];
            /** Version */
            version: number;
        };
        /** ReportRefResponse */
        ReportRefResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Status
             * @enum {string}
             */
            status: "draft" | "submitted" | "returned" | "released";
            /** Version */
            version: number;
        };
        /** ReportSectionResponse */
        ReportSectionResponse: {
            /** Body */
            body: string;
            /**
             * Key
             * @enum {string}
             */
            key: "attendance" | "projects" | "competencies" | "values" | "goals" | "conversation_prompt" | "teacher_comment";
            /** Title */
            title: string;
        };
        /** ReportSourcesResponse */
        ReportSourcesResponse: {
            /** Assessments */
            assessments: number;
            /** Attendance Sessions */
            attendance_sessions: number;
            /** Observations */
            observations: number;
        };
        /** ReportSummaryListResponse */
        ReportSummaryListResponse: {
            /** Items */
            items: components["schemas"]["ReportSummaryResponse"][];
        };
        /** ReportSummaryResponse */
        ReportSummaryResponse: {
            /**
             * Audience
             * @enum {string}
             */
            audience: "teacher" | "parent";
            /** Class Name */
            class_name: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Learner Name */
            learner_name: string;
            /**
             * Period End
             * Format: date
             */
            period_end: string;
            /**
             * Period Start
             * Format: date
             */
            period_start: string;
            /** Program Title */
            program_title: string;
            /** Released At */
            released_at?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "draft" | "submitted" | "returned" | "released";
            /** Submitted At */
            submitted_at?: string | null;
            /** Submitted By */
            submitted_by?: string | null;
            /** Version */
            version: number;
        };
        /** ReviewBoardResponse */
        ReviewBoardResponse: {
            /**
             * Activity Id
             * Format: uuid
             */
            activity_id: string;
            /** Activity Title */
            activity_title: string;
            /** Activity Version */
            activity_version: number;
            /**
             * Activity Version Id
             * Format: uuid
             */
            activity_version_id: string;
            /** Blocks */
            blocks: components["schemas"]["BoardBlockResponse"][];
            /**
             * Category
             * @enum {string}
             */
            category: "lesson" | "worksheet" | "quiz" | "interactive_video" | "branching" | "coding" | "project" | "reflection";
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Class Name */
            class_name: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Due On */
            due_on?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Instructions */
            instructions?: string | null;
            /** Learners */
            learners: components["schemas"]["LearnerAttemptsResponse"][];
            /**
             * Status
             * @enum {string}
             */
            status: "open" | "closed";
            /** Title */
            title: string;
        };
        /** ReviewReportRequest */
        ReviewReportRequest: {
            /**
             * Decision
             * @enum {string}
             */
            decision: "release" | "return";
            /** Note */
            note?: string | null;
        };
        /** ReviewSubmissionRequest */
        ReviewSubmissionRequest: {
            /**
             * Decision
             * @enum {string}
             */
            decision: "reviewed" | "revision_requested";
            /** Feedback */
            feedback: string;
            /** Next Step */
            next_step?: string | null;
        };
        /** ReviewedWorkResponse */
        ReviewedWorkResponse: {
            /** Assignment Title */
            assignment_title: string;
            /** Attempt */
            attempt: number;
            /** Category */
            category?: string | null;
            /** Class Name */
            class_name: string;
            /** Evidence Note */
            evidence_note?: string | null;
            /** Evidence Url */
            evidence_url?: string | null;
            /** Feedback */
            feedback?: string | null;
            /** Next Step */
            next_step?: string | null;
            /** Reviewed At */
            reviewed_at?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "reviewed" | "revision_requested";
            /** Submission Id */
            submission_id: string;
            /** Submitted At */
            submitted_at?: string | null;
        };
        /**
         * RoleAssignmentResponse
         * @description An active LMS role assignment granted to the account.
         */
        RoleAssignmentResponse: {
            /** Program Id */
            program_id?: string | null;
            role: components["schemas"]["PortalRole"];
        };
        /** RubricCriterionResponse */
        RubricCriterionResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Label */
            label: string;
            /** Look For */
            look_for: string;
            /** Position */
            position: number;
        };
        /** RubricLevelResponse */
        RubricLevelResponse: {
            /** Label */
            label: string;
            /**
             * Value
             * @enum {string}
             */
            value: "beginning" | "developing" | "achieving" | "exceeding";
        };
        /** RubricListResponse */
        RubricListResponse: {
            /** Items */
            items: components["schemas"]["RubricResponse"][];
            /**
             * Levels
             * @description Example scale; each criterion is judged on its own, never totalled
             */
            levels: components["schemas"]["RubricLevelResponse"][];
        };
        /** RubricResponse */
        RubricResponse: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Criteria */
            criteria: components["schemas"]["RubricCriterionResponse"][];
            /** Description */
            description?: string | null;
            /**
             * Family Id
             * Format: uuid
             */
            family_id: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Is Latest */
            is_latest: boolean;
            /** Title */
            title: string;
            /** Version */
            version: number;
        };
        /** SaveDraftRequest */
        SaveDraftRequest: {
            /** Blocks */
            blocks?: {
                [key: string]: unknown;
            }[];
            /**
             * Category
             * @enum {string}
             */
            category: "lesson" | "worksheet" | "quiz" | "interactive_video" | "branching" | "coding" | "project" | "reflection";
            /**
             * Expected Updated At
             * Format: date-time
             */
            expected_updated_at: string;
            /** Summary */
            summary?: string | null;
            /** Title */
            title: string;
        };
        /** SaveDraftResponse */
        SaveDraftResponse: {
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** SaveSectionsRequest */
        SaveSectionsRequest: {
            /**
             * Expected Updated At
             * Format: date-time
             */
            expected_updated_at: string;
            /** Sections */
            sections: components["schemas"]["SectionEditRequest"][];
        };
        /**
         * ScheduleSessionsRequest
         * @description Schedule one session, or the same weekday every week until repeat_weekly_until.
         */
        ScheduleSessionsRequest: {
            /** Ends At */
            ends_at?: string | null;
            /**
             * First Date
             * Format: date
             */
            first_date: string;
            /** Repeat Weekly Until */
            repeat_weekly_until?: string | null;
            /** Starts At */
            starts_at?: string | null;
            /** Topic */
            topic?: string | null;
        };
        /** ScheduleSessionsResponse */
        ScheduleSessionsResponse: {
            /** Created */
            created: number;
            /** Items */
            items: components["schemas"]["ClassSessionResponse"][];
            /** Requested */
            requested: number;
            /** Skipped */
            skipped: number;
        };
        /** SectionEditRequest */
        SectionEditRequest: {
            /** Body */
            body: string;
            /**
             * Key
             * @enum {string}
             */
            key: "attendance" | "projects" | "competencies" | "values" | "goals" | "conversation_prompt" | "teacher_comment";
        };
        /** SessionListResponse */
        SessionListResponse: {
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Class Name */
            class_name: string;
            /** Class Status */
            class_status: string;
            /** Items */
            items: components["schemas"]["ClassSessionResponse"][];
        };
        /** SessionRegisterResponse */
        SessionRegisterResponse: {
            /**
             * Changed
             * @description Records changed by this save
             */
            changed?: number | null;
            /** Class Name */
            class_name: string;
            /** Entries */
            entries: components["schemas"]["RegisterEntryResponse"][];
            /**
             * Program Id
             * Format: uuid
             */
            program_id: string;
            session: components["schemas"]["ClassSessionResponse"];
        };
        /**
         * SessionSummaryResponse
         * @description Non-sensitive metadata describing the active server session.
         */
        SessionSummaryResponse: {
            /**
             * Absolute Expires At
             * Format: date-time
             */
            absolute_expires_at: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Idle Expires At
             * Format: date-time
             */
            idle_expires_at: string;
            /**
             * Last Activity At
             * Format: date-time
             */
            last_activity_at: string;
        };
        /** SessionToReflectResponse */
        SessionToReflectResponse: {
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Class Name */
            class_name: string;
            /**
             * Scheduled On
             * Format: date
             */
            scheduled_on: string;
            /**
             * Session Id
             * Format: uuid
             */
            session_id: string;
            /** Topic */
            topic?: string | null;
        };
        /** SetPreferenceRequest */
        SetPreferenceRequest: {
            /** Email Enabled */
            email_enabled: boolean;
        };
        /** SetRoomRequest */
        SetRoomRequest: {
            /** Join Url */
            join_url: string;
            /** Notes */
            notes?: string | null;
            /**
             * Provider
             * @default external_link
             * @enum {string}
             */
            provider: "external_link" | "bigbluebutton";
        };
        /** SetSkillTagsRequest */
        SetSkillTagsRequest: {
            /**
             * Block Id
             * @description Empty for the whole activity.
             * @default
             */
            block_id: string;
            /**
             * Program Id
             * Format: uuid
             */
            program_id: string;
            /** Skill Ids */
            skill_ids?: string[];
        };
        /**
         * SignInRequest
         * @description Credentials payload for password sign-in.
         */
        SignInRequest: {
            /**
             * Email
             * @description Account email address, or a learner's username.
             */
            email: string;
            /**
             * Password
             * @description Account password (never logged or echoed in error responses).
             */
            password: string;
            /**
             * Shared Device
             * @description Signing in on a shared device: shorter session and nothing remembered.
             * @default false
             */
            shared_device: boolean;
        };
        /**
         * SignOutRequest
         * @description Request payload for signing out and revoking server session(s).
         */
        SignOutRequest: {
            /**
             * @description Choose 'local' for the current device or 'global' to revoke all active sessions.
             * @default local
             */
            scope: components["schemas"]["SignOutScope"];
        };
        /**
         * SignOutResponse
         * @description Confirmation of session revocation and sign-out.
         */
        SignOutResponse: {
            /** Revoked Session Count */
            revoked_session_count: number;
            scope: components["schemas"]["SignOutScope"];
            /**
             * Status
             * @default signed_out
             * @constant
             */
            status: "signed_out";
        };
        /**
         * SignOutScope
         * @description Scope of session revocation during sign-out.
         * @enum {string}
         */
        SignOutScope: "local" | "global";
        /** SkillChangeOutcome */
        SkillChangeOutcome: {
            /** Applied */
            applied: boolean;
            /** Change Id */
            change_id: string;
            framework: components["schemas"]["SkillFrameworkResponse"];
            /** Skill Id */
            skill_id?: string | null;
        };
        /** SkillChangeResponse */
        SkillChangeResponse: {
            /** Change Id */
            change_id: string;
            /** Decided At */
            decided_at?: string | null;
            /** Decided By */
            decided_by?: string | null;
            /** Decision Note */
            decision_note?: string | null;
            /** Into Skill Name */
            into_skill_name?: string | null;
            /** Is Mine */
            is_mine: boolean;
            /**
             * Kind
             * @enum {string}
             */
            kind: "add" | "edit" | "merge" | "retire";
            /** Payload */
            payload: {
                [key: string]: unknown;
            };
            /**
             * Proposed At
             * Format: date-time
             */
            proposed_at: string;
            /** Proposed By */
            proposed_by?: string | null;
            /** Reason */
            reason?: string | null;
            /** Skill Id */
            skill_id?: string | null;
            /** Skill Name */
            skill_name?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "pending" | "applied" | "rejected" | "withdrawn";
        };
        /** SkillFrameworkResponse */
        SkillFrameworkResponse: {
            /** Can Approve */
            can_approve: boolean;
            /** Can Propose */
            can_propose: boolean;
            /** Changes */
            changes: components["schemas"]["SkillChangeResponse"][];
            /** Program Id */
            program_id: string;
            /** Skills */
            skills: components["schemas"]["SkillResponse"][];
            /** Title */
            title: string;
        };
        /** SkillMeetingResponse */
        SkillMeetingResponse: {
            /** Agenda */
            agenda: string[];
            /** Class Gaps */
            class_gaps: components["schemas"]["MeetingClassGap"][];
            /** Classes */
            classes: components["schemas"]["MeetingClass"][];
            /** Last Meeting On */
            last_meeting_on?: string | null;
            /** Meetings */
            meetings: components["schemas"]["MeetingRecord"][];
            /** New Content */
            new_content: components["schemas"]["MeetingTeacherContent"][];
            /** Pending */
            pending: components["schemas"]["MeetingPendingChange"][];
            /** Program Id */
            program_id: string;
            /**
             * Since
             * Format: date-time
             */
            since: string;
            /** Skills */
            skills: components["schemas"]["MeetingSkill"][];
            /** Skills Without Activities */
            skills_without_activities: string[];
            /** Stuck */
            stuck: components["schemas"]["MeetingStuckSkill"][];
            /** Title */
            title: string;
        };
        /** SkillProgramSummary */
        SkillProgramSummary: {
            /** Can Approve */
            can_approve: boolean;
            /** Pending Count */
            pending_count: number;
            /** Program Id */
            program_id: string;
            /** Skill Count */
            skill_count: number;
            /** Title */
            title: string;
        };
        /** SkillProgramsResponse */
        SkillProgramsResponse: {
            /** Items */
            items: components["schemas"]["SkillProgramSummary"][];
        };
        /** SkillResponse */
        SkillResponse: {
            /** Activity Count */
            activity_count: number;
            /**
             * Area
             * @enum {string}
             */
            area: "technical" | "creative" | "communication" | "business" | "teamwork";
            /** Builds On Name */
            builds_on_name?: string | null;
            /** Builds On Skill Id */
            builds_on_skill_id?: string | null;
            /** Description */
            description?: string | null;
            /** Name */
            name: string;
            /** Skill Id */
            skill_id: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** SkillTagResponse */
        SkillTagResponse: {
            /**
             * Area
             * @enum {string}
             */
            area: "technical" | "creative" | "communication" | "business" | "teamwork";
            /** Block Id */
            block_id: string;
            /** Program Id */
            program_id: string;
            /** Skill Id */
            skill_id: string;
            /** Skill Name */
            skill_name: string;
        };
        /**
         * SubmitApplicationRequest
         * @description Applicant payload for submitting an enrolment application.
         *
         *     Unknown properties (for example a client trying to send ``status`` or
         *     ``reviewed_at``) are rejected rather than silently discarded.
         */
        SubmitApplicationRequest: {
            /**
             * Consent Decisions
             * @description Optional explicit purpose-specific consent decisions recorded in the same transaction.
             */
            consent_decisions?: components["schemas"]["ApplicationConsentDecisionInput"][];
            /**
             * Declaration Accepted
             * @description Must be true to acknowledge and accept the applicant declaration.
             */
            declaration_accepted: boolean;
            /**
             * Declaration Version
             * @description Positive version number of the declaration text agreed to.
             * @default 1
             */
            declaration_version: number;
            /**
             * Document Acceptances
             * @description Optional explicit legal document acceptances recorded in the same transaction.
             */
            document_acceptances?: components["schemas"]["ApplicationDocumentAcceptanceInput"][];
            /**
             * Guardian Email
             * @description Contact email address for application correspondence.
             */
            guardian_email: string;
            /**
             * Guardian Name
             * @description Full name of the parent or guardian.
             */
            guardian_name: string;
            /**
             * Guardian Phone
             * @description Optional contact telephone number.
             */
            guardian_phone?: string | null;
            /** @description Relationship of the applicant to the learner. */
            guardian_relationship: components["schemas"]["GuardianRelationship"];
            /**
             * Idempotency Key
             * Format: uuid
             * @description Client-generated UUID to ensure submission idempotency.
             */
            idempotency_key: string;
            /**
             * Learner Age Years
             * @description Age of the learner in completed years, as a whole number. Program eligibility is checked separately against the program's own age range.
             */
            learner_age_years: number;
            /**
             * Learner Name
             * @description Full name of the learner.
             */
            learner_name: string;
            /**
             * Notes
             * @description Optional additional context or special learning requirements.
             */
            notes?: string | null;
        };
        /** SubmitReportRequest */
        SubmitReportRequest: {
            /**
             * Expected Updated At
             * Format: date-time
             */
            expected_updated_at: string;
        };
        /** SubmittedResponse */
        SubmittedResponse: {
            /** Submission Id */
            submission_id: string;
        };
        /** SuggestionResponse */
        SuggestionResponse: {
            /**
             * Action
             * @description An optional action; the teacher decides
             */
            action: string;
            /**
             * Item Id
             * @description Follow-ups: the observation or assessment holding the step
             */
            item_id?: string | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "follow_up_next_step" | "recap_after_absence" | "check_in_attendance" | "first_observation" | "observe_again";
            /**
             * Reason
             * @description The recorded evidence behind the suggestion
             */
            reason: string;
            /** Source */
            source?: ("observation" | "assessment") | null;
            /** Title */
            title: string;
        };
        /** TaggableFramework */
        TaggableFramework: {
            /** Program Id */
            program_id: string;
            /** Skills */
            skills: components["schemas"]["TaggableSkill"][];
            /** Title */
            title: string;
        };
        /** TaggableSkill */
        TaggableSkill: {
            /**
             * Area
             * @enum {string}
             */
            area: "technical" | "creative" | "communication" | "business" | "teamwork";
            /** Name */
            name: string;
            /** Skill Id */
            skill_id: string;
        };
        /** TeacherClassListResponse */
        TeacherClassListResponse: {
            /** Items */
            items: components["schemas"]["TeacherClassResponse"][];
        };
        /** TeacherClassResponse */
        TeacherClassResponse: {
            /** Active Learners */
            active_learners: number;
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Class Name */
            class_name: string;
            /** Class Status */
            class_status: string;
            /** Ends On */
            ends_on?: string | null;
            /** Next Session Id */
            next_session_id?: string | null;
            /** Next Session On */
            next_session_on?: string | null;
            /** Next Session Starts At */
            next_session_starts_at?: string | null;
            /** Program Title */
            program_title: string;
            /**
             * Registers To Take
             * @description Past or today's sessions that are still scheduled (no register taken)
             */
            registers_to_take: number;
            /** Schedule Notes */
            schedule_notes?: string | null;
            /** Starts On */
            starts_on?: string | null;
        };
        /** TeacherNextStep */
        TeacherNextStep: {
            /** Assignment Title */
            assignment_title: string;
            /** Next Step */
            next_step: string;
            /** Reviewed At */
            reviewed_at?: string | null;
        };
        /** TeacherNextStepListResponse */
        TeacherNextStepListResponse: {
            /** Items */
            items: components["schemas"]["TeacherNextStepResponse"][];
        };
        /** TeacherNextStepResponse */
        TeacherNextStepResponse: {
            /**
             * Agreed On
             * Format: date
             */
            agreed_on: string;
            /**
             * Class Id
             * Format: uuid
             */
            class_id: string;
            /** Class Name */
            class_name: string;
            /**
             * Enrolment Id
             * Format: uuid
             */
            enrolment_id: string;
            /**
             * Item Id
             * Format: uuid
             */
            item_id: string;
            /** Learner Name */
            learner_name: string;
            /** Next Step */
            next_step: string;
            /**
             * Source
             * @enum {string}
             */
            source: "observation" | "assessment";
        };
        /** TeacherOptionListResponse */
        TeacherOptionListResponse: {
            /** Items */
            items: components["schemas"]["TeacherOptionResponse"][];
        };
        /** TeacherOptionResponse */
        TeacherOptionResponse: {
            /**
             * Account Id
             * Format: uuid
             */
            account_id: string;
            /** Display Name */
            display_name?: string | null;
            /** Email */
            email: string;
        };
        /**
         * TeacherRegisterEntryResponse
         * @description A register line for teachers: the learner's display name and attendance only.
         */
        TeacherRegisterEntryResponse: {
            /**
             * Enrolment Id
             * Format: uuid
             */
            enrolment_id: string;
            /** Enrolment Status */
            enrolment_status: string;
            /** Learner Name */
            learner_name: string;
            /** Note */
            note?: string | null;
            /** Recap Suggested */
            recap_suggested: boolean;
            /** Recorded At */
            recorded_at?: string | null;
            /**
             * Status
             * @description null means not recorded (never treated as absent)
             */
            status?: ("present" | "late" | "absent" | "excused") | null;
        };
        /** TeacherRegisterResponse */
        TeacherRegisterResponse: {
            /** Changed */
            changed?: number | null;
            /** Class Name */
            class_name: string;
            /** Entries */
            entries: components["schemas"]["TeacherRegisterEntryResponse"][];
            session: components["schemas"]["ClassSessionResponse"];
        };
        /** UpcomingSessionResponse */
        UpcomingSessionResponse: {
            /** Class Name */
            class_name: string;
            /** Ends At */
            ends_at?: string | null;
            /** Live Status */
            live_status?: ("ready" | "open" | "ended") | null;
            /** Live Url */
            live_url?: string | null;
            /**
             * On
             * Format: date
             */
            on: string;
            /** Program Title */
            program_title: string;
            /** Recording Url */
            recording_url?: string | null;
            /** Session Id */
            session_id: string;
            /** Starts At */
            starts_at?: string | null;
            /** Topic */
            topic?: string | null;
        };
        /**
         * UpdateGuardianProfileRequest
         * @description Allowlisted fields and audit evidence to update a guardian profile.
         */
        UpdateGuardianProfileRequest: {
            /** Alternative Phone */
            alternative_phone?: string | null;
            /** Audit Notes */
            audit_notes: string;
            /**
             * Clear Alternative Phone
             * @default false
             */
            clear_alternative_phone: boolean;
            /**
             * Clear Notes
             * @default false
             */
            clear_notes: boolean;
            /**
             * Clear Phone
             * @default false
             */
            clear_phone: boolean;
            /** Email */
            email?: string | null;
            /** Expected Updated At */
            expected_updated_at?: string | null;
            /** First Name */
            first_name?: string | null;
            /** Last Name */
            last_name?: string | null;
            /** Notes */
            notes?: string | null;
            /** Phone */
            phone?: string | null;
            preferred_contact_channel?: components["schemas"]["PreferredContactChannel"] | null;
        };
        /**
         * UpdateLearnerProfileRequest
         * @description Allowlisted fields and audit evidence to update a learner profile.
         */
        UpdateLearnerProfileRequest: {
            /** Audit Notes */
            audit_notes: string;
            /**
             * Clear Emergency Contact Notes
             * @default false
             */
            clear_emergency_contact_notes: boolean;
            /**
             * Clear Gender
             * @default false
             */
            clear_gender: boolean;
            /**
             * Clear Preferred Name
             * @default false
             */
            clear_preferred_name: boolean;
            /**
             * Clear Support Needs Notes
             * @default false
             */
            clear_support_needs_notes: boolean;
            /** Emergency Contact Notes */
            emergency_contact_notes?: string | null;
            /** Expected Updated At */
            expected_updated_at?: string | null;
            /** First Name */
            first_name?: string | null;
            gender?: components["schemas"]["LearnerGender"] | null;
            /** Last Name */
            last_name?: string | null;
            /** Preferred Name */
            preferred_name?: string | null;
            /** Support Needs Notes */
            support_needs_notes?: string | null;
        };
        /**
         * UpdateProgramClassRequest
         * @description Replace a class's editable fields. Send expected_updated_at from the last read.
         */
        UpdateProgramClassRequest: {
            /** Capacity */
            capacity?: number | null;
            /** Ends On */
            ends_on?: string | null;
            /**
             * Expected Updated At
             * Format: date-time
             */
            expected_updated_at: string;
            /** Lead Teacher Account Id */
            lead_teacher_account_id?: string | null;
            /** Name */
            name: string;
            /** Schedule Notes */
            schedule_notes?: string | null;
            /** Starts On */
            starts_on?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "planned" | "active" | "completed" | "cancelled";
        };
        /** UpdateReflectionRequest */
        UpdateReflectionRequest: {
            /**
             * Expected Updated At
             * Format: date-time
             */
            expected_updated_at: string;
            /** Notes */
            notes?: string | null;
            /** What To Change */
            what_to_change?: string | null;
            /** What Worked */
            what_worked?: string | null;
        };
        /** UsernameAvailableResponse */
        UsernameAvailableResponse: {
            /** Available */
            available: boolean;
            /** Reason */
            reason?: string | null;
            /** Username */
            username: string;
        };
        /** WebhookAck */
        WebhookAck: {
            /** Duplicate */
            duplicate: boolean;
            /** Received */
            received: boolean;
        };
        /** WithdrawEnrolmentRequest */
        WithdrawEnrolmentRequest: {
            /** Reason */
            reason: string;
        };
        /**
         * WithdrawPortalConsentRequest
         * @description Payload to withdraw an eligible granted consent decision. Explanation is optional.
         */
        WithdrawPortalConsentRequest: {
            /** Withdrawal Reason */
            withdrawal_reason?: string | null;
        };
        /** WorkRequest */
        WorkRequest: {
            /** Answers */
            answers?: {
                [key: string]: string | null;
            };
            /** Evidence Note */
            evidence_note?: string | null;
            /** Evidence Url */
            evidence_url?: string | null;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    listAdminAccounts: {
        parameters: {
            query?: {
                /** @description Search account email */
                search?: string | null;
                /** @description Page number */
                page?: number;
                /** @description Items per page */
                page_size?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedAccountListResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Administrator with admin:accounts:read capability required */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Persistence layer temporarily unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    listAdminApplications: {
        parameters: {
            query?: {
                /** @description Filter by application status */
                status?: string | null;
                /** @description Filter by program ID */
                program_id?: string | null;
                /** @description Search by applicant or learner */
                search?: string | null;
                /** @description Page number */
                page?: number;
                /** @description Items per page */
                page_size?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedApplicationListResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Administrator with admin:applications:match capability required */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Persistence layer temporarily unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    getAdminApplicationDetail: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                application_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdminApplicationDetailResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Administrator with admin:applications:match capability required */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Application not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Persistence layer temporarily unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    enrolAdminApplicationInClass: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                application_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EnrolApplicationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EnrolmentResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Capacity reached (send a reason) or placement conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    matchAdminApplicationToProfiles: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                application_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MatchApplicationProfilesRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApplicationProfileMatchResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    recordAdminApplicationReviewDecision: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                application_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecordApplicationReviewDecisionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApplicationReviewDecisionResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getAdminProgramClass: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                class_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProgramClassDetailResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    updateAdminProgramClass: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                class_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateProgramClassRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProgramClassResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listAdminClassSessions: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                class_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    scheduleAdminClassSessions: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                class_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScheduleSessionsRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScheduleSessionsResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listAdminConsents: {
        parameters: {
            query?: {
                guardian_profile_id?: string | null;
                learner_profile_id?: string | null;
                application_id?: string | null;
                purpose_code?: string | null;
                status?: components["schemas"]["ConsentDecisionStatus"] | null;
                page?: number;
                page_size?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedConsentListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listAdminDocumentAcceptances: {
        parameters: {
            query?: {
                guardian_profile_id?: string | null;
                account_id?: string | null;
                application_id?: string | null;
                document_version_id?: string | null;
                page?: number;
                page_size?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedDocumentAcceptanceListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listAdminEmailDeliveries: {
        parameters: {
            query?: {
                status?: ("pending" | "sending" | "sent" | "delivered" | "bounced" | "complained" | "failed" | "suppressed" | "skipped" | "cancelled") | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeliveryListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    retryAdminEmailDelivery: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                notification_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listAdminEnrolments: {
        parameters: {
            query?: {
                application_id?: string | null;
                learner_profile_id?: string | null;
                class_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EnrolmentListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    withdrawAdminEnrolment: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                enrolment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WithdrawEnrolmentRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EnrolmentResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getAdminPortalEntry: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdminPortalEntryResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Account pending approval, suspended, revoked, non-admin, or MFA (aal2) required */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Authentication service temporarily unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    createAdminGuardianLearnerLink: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreatePendingGuardianLearnerLinkRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuardianLearnerLinkResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    recordAdminGuardianAuthorityDecision: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                link_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecordGuardianAuthorityDecisionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuardianAuthorityDecisionResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listAdminGuardians: {
        parameters: {
            query?: {
                search?: string | null;
                identity_verified?: boolean | null;
                has_account?: boolean | null;
                page?: number;
                page_size?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedGuardianListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    createAdminGuardian: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateGuardianProfileRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuardianProfileResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getAdminGuardianDetail: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                guardian_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuardianProfileDetailResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    updateAdminGuardian: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                guardian_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateGuardianProfileRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuardianProfileResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    attachAccountToGuardian: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                guardian_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AttachAccountRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuardianProfileResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getAdminGuardianInvitation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                guardian_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitationStatusResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    createAdminGuardianInvitation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                guardian_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateInvitationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["IssuedInvitationResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listAdminLearners: {
        parameters: {
            query?: {
                search?: string | null;
                has_account?: boolean | null;
                page?: number;
                page_size?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedLearnerListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    createAdminLearner: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateLearnerProfileRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerProfileResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getAdminLearnerDetail: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                learner_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerProfileDetailResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    updateAdminLearner: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                learner_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateLearnerProfileRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerProfileResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    attachAccountToLearner: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                learner_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AttachAccountRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerProfileResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getAdminOverviewMetrics: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdminOverviewMetricsResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Administrator with admin:portal:access capability required */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Persistence layer temporarily unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    listAdminPrograms: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedProgramListResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Administrator with admin:programs:read capability required */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Persistence layer temporarily unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    listAdminProgramClasses: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                program_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProgramClassListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    createAdminProgramClass: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                program_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateProgramClassRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProgramClassResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getSkillMeetingView: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                program_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SkillMeetingResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    recordSkillMeeting: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                program_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecordMeetingRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SkillMeetingResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listAdminReports: {
        parameters: {
            query?: {
                status_filter?: "draft" | "submitted" | "returned" | "released";
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReportSummaryListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getAdminReport: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                report_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerReportResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    reviewAdminReport: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                report_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReviewReportRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerReportResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getAdminSessionRegister: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionRegisterResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    recordAdminSessionAttendance: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecordAttendanceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionRegisterResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    cancelAdminClassSession: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CancelSessionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ClassSessionResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listAdminEligibleTeachers: {
        parameters: {
            query?: {
                /** @description Include teachers scoped to this program as well as global teachers */
                program_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TeacherOptionListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    issueCsrfToken: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CsrfTokenResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    enrolMfaTotp: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MfaTotpEnrolRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MfaTotpEnrolResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description CSRF validation failed or account suspended/revoked */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unable to enrol TOTP factor */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Too many MFA requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    verifyMfaTotp: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MfaTotpVerifyRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurrentUserContextResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description CSRF validation failed or account suspended/revoked */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Invalid or expired TOTP verification code */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Too many MFA verification attempts */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    signInWithPassword: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SignInRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurrentUserContextResponse"];
                };
            };
            /** @description Invalid email or password */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description CSRF validation failed or account access revoked */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Too many sign-in attempts; see Retry-After */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Authentication service temporarily unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    signOut: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SignOutRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SignOutResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description CSRF validation failed */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listPublishedLegalDocuments: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublishedLegalDocumentListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getPublishedLegalDocument: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublishedLegalDocumentResponse"];
                };
            };
            /** @description Legal document slug not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Legal document has no eligible published version or persistence is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    getLiveness: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LivenessResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getReadiness: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReadinessResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Database unavailable or unconfigured */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    acceptInvitation: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AcceptInvitationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AcceptInvitationResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    previewInvitation: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InvitationTokenRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitationPreviewResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listLearnerAssignments: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerAssignmentListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getLearnerAssignment: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerAssignmentResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    checkLearnerAnswers: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CheckRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CheckResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    saveLearnerDraft: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WorkRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftSavedResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    submitLearnerWork: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WorkRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SubmittedResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    logLearnerEvents: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EventsRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventsResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listLearnerFeedback: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerFeedbackListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getLearnerGoals: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerGoalsResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    addLearnerGoal: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AddGoalRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerGoalsResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    setLearnerGoalStatus: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                goal_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["GoalStatusRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerGoalsResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getLearnerHome: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerHomeResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getLearnerPortfolio: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PortfolioResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    saveLearnerPortfolioStory: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                submission_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PortfolioStoryRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PortfolioResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getCurrentUserContext: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurrentUserContextResponse"];
                };
            };
            /** @description No active session or session expired */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Account access has been revoked */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Authentication service temporarily unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    getMyConsentHistory: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PortalConsentHistoryResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Account not active or lacks family/learner capability */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    recordMyConsentDecision: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecordPortalConsentDecisionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuardianConsentResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description CSRF validation failed or no verified guardian authority */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Active granted consent already exists for this learner and purpose */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Invalid purpose or document version binding */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Covering legal document has no eligible published version */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    withdrawMyConsent: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                consent_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WithdrawPortalConsentRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuardianConsentResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description CSRF validation failed or unauthorized to withdraw this consent */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Consent record not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Consent is already withdrawn or was denied */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    recordMyDocumentAcceptance: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecordPortalDocumentAcceptanceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentAcceptanceResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description CSRF validation failed or insufficient permissions */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Legal document slug not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Missing or invalid document version reference */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Required legal document has no eligible published version */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    getMyAuthorizedDocumentVersion: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                version_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthorizedDocumentVersionResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Account not active or lacks portal capability */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Document version not found or not accessible */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getMyFamilyContext: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PortalFamilyContextResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Account not active or lacks family/learner capability */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getMyAuthorizedLearner: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                learner_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerProfileDetailResponse"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Account not active or lacks family/learner capability */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Learner not found or outside verified guardian authority */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getMyNotificationPreferences: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PreferenceListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    setMyNotificationPreference: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category: "applications" | "live_classes";
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SetPreferenceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PreferenceListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listMyNotifications: {
        parameters: {
            query?: {
                limit?: number;
                before?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NotificationListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    markMyNotificationsRead: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MarkReadRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MarkReadResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getParentChild: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                learner_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChildOverviewResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    createChildSignIn: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                learner_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateChildLoginRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChildLoginResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    resetChildSignInSecret: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                learner_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChildSecretRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChildLoginResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    setChildSignInStatus: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                learner_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChildLoginStatusRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChildLoginResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getParentFamily: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FamilyHomeResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listParentLearnerLogins: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChildLoginListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    checkLearnerUsername: {
        parameters: {
            query: {
                username: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UsernameAvailableResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    list_programs_api_v1_programs_get: {
        parameters: {
            query?: {
                /** @description Filter by learning pathway */
                pathway?: components["schemas"]["Pathway"] | null;
                /** @description Page number for pagination */
                page?: number;
                /** @description Items per page (max 50) */
                page_size?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProgramListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    get_program_api_v1_programs__slug__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProgramDetailResponse"];
                };
            };
            /** @description No published program has this slug */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Persistence temporarily unavailable; retry rather than assume absence */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    submit_application_api_v1_programs__slug__applications_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SubmitApplicationRequest"];
            };
        };
        responses: {
            /** @description Original receipt returned for safe idempotent replay */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApplicationReceiptResponse"];
                };
            };
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApplicationReceiptResponse"];
                };
            };
            /** @description Program not found or not published */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Idempotency key reused with different request payload */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Request body exceeds the configured size limit */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation failure, ineligible age or applications closed */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Too many submissions from this connection; see Retry-After */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Persistence temporarily unavailable; the submission may need a retry */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    getActivitySkillTags: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                activity_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActivitySkillTagsResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    setActivitySkillTags: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                activity_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SetSkillTagsRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActivitySkillTagsResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    decideSkillChange: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                change_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DecideSkillChangeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SkillChangeOutcome"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    withdrawSkillChange: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                change_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listSkillPrograms: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SkillProgramsResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getSkillFramework: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                program_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SkillFrameworkResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    proposeSkillChange: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                program_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProposeSkillChangeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SkillChangeOutcome"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getActivityLibrary: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LibraryResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    createActivity: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateActivityRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActivityResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getActivity: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                activity_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActivityResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    archiveActivity: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                activity_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    saveActivityDraft: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                activity_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SaveDraftRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SaveDraftResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    duplicateActivity: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                activity_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DuplicateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActivityResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    publishActivity: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                activity_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PublishRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActivityResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listTeacherRecentAssessments: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssessmentSummaryListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getTeacherAssessment: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assessment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectAssessmentResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    closeTeacherAssessmentNextStep: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assessment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CloseAssessmentStepRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerGrowthResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getAssignmentBoard: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReviewBoardResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    closeAssignment: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReviewBoardResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    recordSubmission: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                assignment_id: string;
                enrolment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecordSubmissionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReviewBoardResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listTeacherClasses: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TeacherClassListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listClassAssignments: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                class_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssignmentListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    createAssignment: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                class_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateAssignmentRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReviewBoardResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getTeacherClassGuidance: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                class_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ClassGuidanceResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getTeacherClassReports: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                class_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ClassReportOverviewResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listTeacherClassSessions: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                class_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    recordTeacherAssessment: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                enrolment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecordAssessmentRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecordedAssessmentResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getTeacherLearnerGrowth: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                enrolment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerGrowthResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    recordTeacherObservation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                enrolment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecordObservationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecordedObservationResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    createTeacherReportDraft: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                enrolment_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateReportRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerReportResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listTeacherLiveClasses: {
        parameters: {
            query?: {
                start?: string | null;
                end?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LiveClassListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    endTeacherLiveRoom: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EndRoomRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LiveClassSessionResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    openTeacherLiveRoom: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LiveClassSessionResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    setTeacherLiveRoom: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SetRoomRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LiveClassSessionResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listTeacherOpenNextSteps: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TeacherNextStepListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getObservationFramework: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ObservationFrameworkResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    closeTeacherNextStep: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                observation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CloseNextStepRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerGrowthResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listMyReflections: {
        parameters: {
            query?: {
                class_id?: string | null;
                enrolment_id?: string | null;
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReflectionListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    createReflection: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateReflectionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReflectionResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    updateReflection: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                reflection_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateReflectionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReflectionResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    archiveReflection: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                reflection_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getTeacherReport: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                report_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerReportResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    refreshTeacherReport: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                report_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RefreshReportRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerReportResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    saveTeacherReportSections: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                report_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SaveSectionsRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerReportResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    submitTeacherReport: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                report_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SubmitReportRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LearnerReportResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    listTeacherRubrics: {
        parameters: {
            query?: {
                include_history?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RubricListResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    publishTeacherRubric: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PublishRubricRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RubricResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getTeacherRubric: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                rubric_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RubricResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    getTeacherSessionRegister: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TeacherRegisterResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    recordTeacherSessionAttendance: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecordAttendanceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TeacherRegisterResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    reviewSubmission: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                submission_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReviewSubmissionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReviewBoardResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
    receiveResendWebhook: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookAck"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        /** Detail */
                        detail: string;
                        /** Errors */
                        errors?: {
                            [key: string]: unknown;
                        }[] | null;
                        /** Instance */
                        instance: string;
                        /** Request Id */
                        request_id: string;
                        /** Status */
                        status: number;
                        /** Title */
                        title: string;
                        /**
                         * Type
                         * @default about:blank
                         */
                        type: string;
                    };
                };
            };
        };
    };
}
