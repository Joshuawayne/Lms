-- Local-only administrator portal seed (NOT a migration).
--
-- Purpose: give the admin catalogue and public featured-program slug real rows
-- for local walkthroughs. Do NOT apply to hosted Supabase.
--
-- Prerequisites:
--   * programs / applications migrations already applied on the target DB
--   * run as migration owner / LMS_MIGRATION_DATABASE_URL (not lms_api)
--
--   psql "$LMS_MIGRATION_DATABASE_URL" -f supabase/seed-development.sql
--   psql "$LMS_MIGRATION_DATABASE_URL" -f supabase/seed-admin-portal-local.sql
--
-- Family/consent fixtures still require the pending
-- 20261106000001_family_foundation_and_consent.sql on an isolated local DB
-- (never re-run 20261102000001 on hosted — identity already exists there).

-- Featured holiday camp referenced by the public homepage slug.
INSERT INTO lms.programs (
    pathway, title, slug, summary, description, delivery, status,
    applications_enabled,
    applications_open_at, applications_close_at,
    starts_on, ends_on, min_age_years, max_age_years, display_order
) VALUES (
    'holiday',
    'Coding & Robotics Camp — November 2026',
    'coding-robotics-camp-nov-2026',
    'A focused holiday camp where learners design, build, test, and present coding and robotics projects.',
    'Learners work through authentic build challenges with mentor support. Sessions emphasise agency, iteration, and evidence of growth — debugging and revision are treated as part of making, not as failure. Placement and progress decisions remain human-reviewed.',
    'in_person',
    'published',
    true,
    now() - interval '7 days',
    now() + interval '45 days',
    '2026-11-23',
    '2026-11-27',
    7, 17, 0
)
ON CONFLICT (slug) DO UPDATE SET
    title = EXCLUDED.title,
    summary = EXCLUDED.summary,
    description = EXCLUDED.description,
    status = EXCLUDED.status,
    applications_enabled = EXCLUDED.applications_enabled,
    applications_open_at = EXCLUDED.applications_open_at,
    applications_close_at = EXCLUDED.applications_close_at,
    starts_on = EXCLUDED.starts_on,
    ends_on = EXCLUDED.ends_on,
    min_age_years = EXCLUDED.min_age_years,
    max_age_years = EXCLUDED.max_age_years,
    display_order = EXCLUDED.display_order,
    updated_at = now();

-- Publish one draft pathway program for local admin catalogue browsing.
UPDATE lms.programs
SET
    status = 'published',
    applications_enabled = true,
    applications_open_at = now() - interval '1 day',
    applications_close_at = now() + interval '60 days',
    updated_at = now()
WHERE slug = 'saturday-coding-club-jan-2027';
