/**
 * Visual evidence and responsive layout verification for Jjenga Code Administrator Portal.
 *
 * Runs with synthetic mock data across desktop (1280x800) and mobile (375x812) viewports.
 * Saves screenshots to docs/evidence/screenshots/ for architecture and portal milestone review.
 */

import { expect, test } from '@playwright/test'
import path from 'node:path'

const SCREENSHOT_DIR = path.resolve('docs/evidence/screenshots')

const ADMIN_USER_AAL2 = {
  account_id: '11111111-1111-4111-8111-111111111111',
  email: 'ada.admin@jengacode.tech',
  display_name: 'Ada Admin',
  email_verified: true,
  guardian_verified: true,
  account_status: 'active',
  access_state: 'active',
  roles: [{ role: 'administrator', program_id: null }],
  mfa: {
    required: true,
    enrolled: true,
    assurance_level: 'aal2',
    verified_at: '2026-11-13T08:00:00Z',
    factor_id: 'factor-totp-admin-1',
  },
  session: {
    id: '33333333-3333-4333-8333-333333333333',
    created_at: '2026-11-13T08:00:00Z',
    last_activity_at: '2026-11-13T08:15:00Z',
    idle_expires_at: '2026-11-13T08:45:00Z',
    absolute_expires_at: '2026-11-13T20:00:00Z',
  },
  csrf_token: 'csrf-admin-synthetic-token-2026',
  allowed_capabilities: [
    'admin:portal:access',
    'admin:accounts:read',
    'admin:programs:read',
    'admin:guardians:read',
    'admin:guardians:write',
    'admin:learners:read',
    'admin:learners:write',
    'admin:authority:verify',
    'admin:applications:match',
  ],
  next_action: 'Proceed to the administrator portal.',
}

const ADMIN_ENTRY = {
  portal_status: 'ready',
  account_id: '11111111-1111-4111-8111-111111111111',
  email: 'ada.admin@jengacode.tech',
  display_name: 'Ada Admin',
  roles: [{ role: 'administrator', program_id: null }],
  mfa_assurance: 'aal2',
  mfa_verified_at: '2026-11-13T08:00:00Z',
  session_id: '33333333-3333-4333-8333-333333333333',
  idle_expires_at: '2026-11-13T08:45:00Z',
  absolute_expires_at: '2026-11-13T20:00:00Z',
  granted_permissions: [
    'admin:portal:access',
    'admin:accounts:read',
    'admin:programs:read',
    'admin:guardians:read',
    'admin:guardians:write',
    'admin:learners:read',
    'admin:learners:write',
    'admin:authority:verify',
    'admin:applications:match',
  ],
  notice: 'Operational Jjenga Code Administrator Portal ready with verified AAL2 multi-factor credentials.',
}

const OVERVIEW_METRICS = {
  applications_count: 42,
  submitted_applications_count: 18,
  learner_profiles_count: 85,
  guardian_profiles_count: 64,
  enrolments_count: 24,
  pending_verifications_count: 5,
  recent_applications: [
    {
      id: '22222222-2222-2222-2222-222222222222',
      reference: 'APP-2026-NBI-0042',
      program_id: '88888888-8888-8888-8888-888888888888',
      program_title: 'Software Engineering Foundations',
      guardian_name: 'Grace Hopper',
      guardian_email: 'grace.hopper@navy.mil',
      guardian_phone: '+254711000111',
      guardian_relationship: 'Mother',
      learner_name: 'Michael Faraday',
      learner_age_years: 14,
      status: 'submitted',
      submitted_at: '2026-11-13T07:30:00Z',
      matched_guardian_profile_id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
      matched_learner_profile_id: 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
    },
    {
      id: '22222222-2222-2222-2222-222222222223',
      reference: 'APP-2026-NBI-0041',
      program_id: '88888888-8888-8888-8888-888888888888',
      program_title: 'Software Engineering Foundations',
      guardian_name: 'Katherine Johnson',
      guardian_email: 'katherine.johnson@nasa.gov',
      guardian_phone: '+254722000222',
      guardian_relationship: 'Aunt',
      learner_name: 'Dorothy Vaughan',
      learner_age_years: 15,
      status: 'under_review',
      submitted_at: '2026-11-12T15:20:00Z',
      matched_guardian_profile_id: null,
      matched_learner_profile_id: null,
    },
    {
      id: '22222222-2222-2222-2222-222222222224',
      reference: 'APP-2026-NBI-0040',
      program_id: '99999999-9999-9999-9999-999999999999',
      program_title: 'Creative Computing & Robotics',
      guardian_name: 'Thomas Edison',
      guardian_email: 't.edison@invent.org',
      guardian_phone: '+254733000333',
      guardian_relationship: 'Father',
      learner_name: 'Nikola Tesla',
      learner_age_years: 12,
      status: 'approved',
      submitted_at: '2026-11-11T09:10:00Z',
      matched_guardian_profile_id: 'cccccccc-cccc-cccc-cccc-cccccccccccc',
      matched_learner_profile_id: 'dddddddd-dddd-dddd-dddd-dddddddddddd',
    },
  ],
}

const GUARDIANS_LIST = {
  items: [
    {
      id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
      account_id: '44444444-4444-4444-8444-444444444444',
      first_name: 'Grace',
      last_name: 'Hopper',
      email: 'grace.hopper@navy.mil',
      phone: '+254711000111',
      alternative_phone: '+254711000112',
      preferred_contact_channel: 'email',
      identity_verified: true,
      identity_verified_at: '2026-11-05T10:00:00Z',
      notes: 'Lead researcher and verified parent contact.',
      created_at: '2026-11-01T09:00:00Z',
      updated_at: '2026-11-05T10:00:00Z',
    },
    {
      id: 'cccccccc-cccc-cccc-cccc-cccccccccccc',
      account_id: null,
      first_name: 'Katherine',
      last_name: 'Johnson',
      email: 'katherine.johnson@nasa.gov',
      phone: '+254722000222',
      alternative_phone: null,
      preferred_contact_channel: 'phone',
      identity_verified: false,
      identity_verified_at: null,
      notes: 'Pending identity document verification.',
      created_at: '2026-11-08T11:00:00Z',
      updated_at: '2026-11-08T11:00:00Z',
    },
  ],
  total: 2,
  page: 1,
  page_size: 20,
}

const GUARDIAN_DETAIL = {
  profile: GUARDIANS_LIST.items[0],
  attached_account: {
    id: '44444444-4444-4444-8444-444444444444',
    email: 'grace.hopper@navy.mil',
    status: 'active',
    created_at: '2026-11-01T08:30:00Z',
  },
  relationships: [
    {
      id: '55555555-5555-5555-5555-555555555551',
      guardian_profile_id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
      learner_profile_id: 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
      relationship_type: 'mother',
      authority_scope: 'full_legal_guardian',
      status: 'verified',
      is_primary_contact: true,
      can_access_records: true,
      can_pickup: true,
      can_authorize_medical: true,
      verified_at: '2026-11-05T10:30:00Z',
      expires_at: null,
      notes: 'Primary parent with full decision authority.',
      created_at: '2026-11-02T09:00:00Z',
      updated_at: '2026-11-05T10:30:00Z',
      learner_first_name: 'Michael',
      learner_last_name: 'Faraday',
      guardian_first_name: 'Grace',
      guardian_last_name: 'Hopper',
      authority_checks: [
        {
          id: '66666666-6666-6666-6666-666666666661',
          link_id: '55555555-5555-5555-5555-555555555551',
          decision: 'verified',
          verification_method: 'national_id_and_birth_cert',
          evidence_summary: 'Verified Government National ID and Birth Certificate No. BC-2012-9901.',
          decided_at: '2026-11-05T10:30:00Z',
          decided_by_account_id: '11111111-1111-4111-8111-111111111111',
          authority_scope: 'full_legal_guardian',
          can_access_records: true,
          can_pickup: true,
          can_authorize_medical: true,
          expires_at: null,
          metadata: null,
        },
      ],
    },
  ],
}

const LEARNERS_LIST = {
  items: [
    {
      id: 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
      account_id: null,
      first_name: 'Michael',
      last_name: 'Faraday',
      preferred_name: 'Mike',
      date_of_birth: '2012-09-22',
      gender: 'male',
      emergency_contact_notes: 'Dr. Humphry Davy (+254700111222) if primary guardian unavailable.',
      support_needs_notes: 'Requires large-print worksheets and dyslexia-friendly font.',
      created_at: '2026-11-02T09:00:00Z',
      updated_at: '2026-11-05T10:30:00Z',
    },
    {
      id: 'dddddddd-dddd-dddd-dddd-dddddddddddd',
      account_id: '77777777-7777-7777-7777-777777777777',
      first_name: 'Nikola',
      last_name: 'Tesla',
      preferred_name: 'Niko',
      date_of_birth: '2014-07-10',
      gender: 'male',
      emergency_contact_notes: 'Family emergency service (+254700333444).',
      support_needs_notes: null,
      created_at: '2026-11-04T12:00:00Z',
      updated_at: '2026-11-11T09:10:00Z',
    },
  ],
  total: 2,
  page: 1,
  page_size: 20,
}

const LEARNER_DETAIL = {
  profile: LEARNERS_LIST.items[0],
  attached_account: null,
  relationships: GUARDIAN_DETAIL.relationships,
  consent_history: [
    {
      id: 'cccc1111-1111-1111-1111-111111111111',
      application_id: '22222222-2222-2222-2222-222222222222',
      guardian_profile_id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
      learner_profile_id: 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
      purpose_id: 'purp-0001-emergency-medical',
      purpose_code: 'emergency_medical_treatment',
      purpose_title: 'Emergency Medical Care & Hospital Transport',
      category: 'medical',
      status: 'granted',
      is_mandatory: true,
      decided_at: '2026-11-13T07:30:00Z',
      withdrawn_at: null,
      withdrawal_reason: null,
      document_slug: 'medical-treatment-consent',
      document_version: 1,
      document_version_id: 'docv-0001',
      events: [
        {
          id: 'ev-0001',
          consent_id: 'cccc1111-1111-1111-1111-111111111111',
          event_type: 'granted',
          occurred_at: '2026-11-13T07:30:00Z',
          recorded_by_account_id: '11111111-1111-4111-8111-111111111111',
          reason: null,
          ip_address: '127.0.0.1',
          user_agent: 'Synthetic Playwright Test Harness',
        },
      ],
    },
    {
      id: 'cccc2222-2222-2222-2222-222222222222',
      application_id: '22222222-2222-2222-2222-222222222222',
      guardian_profile_id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
      learner_profile_id: 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
      purpose_id: 'purp-0002-media-release',
      purpose_code: 'media_photography_release',
      purpose_title: 'Photography & Showcase Media Release',
      category: 'media',
      status: 'granted',
      is_mandatory: false,
      decided_at: '2026-11-13T07:30:00Z',
      withdrawn_at: null,
      withdrawal_reason: null,
      document_slug: 'student-media-release',
      document_version: 1,
      document_version_id: 'docv-0002',
      events: [
        {
          id: 'ev-0002',
          consent_id: 'cccc2222-2222-2222-2222-222222222222',
          event_type: 'granted',
          occurred_at: '2026-11-13T07:30:00Z',
          recorded_by_account_id: '11111111-1111-4111-8111-111111111111',
          reason: null,
          ip_address: '127.0.0.1',
          user_agent: 'Synthetic Playwright Test Harness',
        },
      ],
    },
  ],
}

const APPLICATIONS_LIST = {
  items: OVERVIEW_METRICS.recent_applications,
  total: 42,
  page: 1,
  page_size: 20,
}

const APPLICATION_DETAIL = {
  summary: OVERVIEW_METRICS.recent_applications[0],
  notes: 'Learner is very enthusiastic about robotics and building embedded microcontrollers.',
  declaration_version: 1,
  declaration_accepted_at: '2026-11-13T07:30:00Z',
  matched_guardian: GUARDIAN_DETAIL.profile,
  matched_learner: LEARNER_DETAIL.profile,
  document_acceptances: [
    {
      id: 'acc-0001',
      document_slug: 'parent-code-of-conduct',
      document_title: 'Parent Code of Conduct & Safety Guidelines',
      document_type: 'code_of_conduct',
      version_number: 1,
      document_digest_sha256: '9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08',
      accepted_at: '2026-11-13T07:30:00Z',
      ip_address: '127.0.0.1',
    },
  ],
  consents: LEARNER_DETAIL.consent_history,
}

const PROGRAMS_LIST = {
  items: [
    {
      id: '88888888-8888-8888-8888-888888888888',
      title: 'Software Engineering Foundations',
      slug: 'software-engineering-foundations',
      pathway: 'software_engineering',
      status: 'published',
      min_age_years: 13,
      max_age_years: 17,
      capacity: 30,
      applications_enabled: true,
      applications_open_at: '2026-10-01T00:00:00Z',
      applications_close_at: '2026-12-15T23:59:59Z',
      applications_count: 24,
      enrolments_count: 16,
      created_at: '2026-09-15T10:00:00Z',
    },
    {
      id: '99999999-9999-9999-9999-999999999999',
      title: 'Creative Computing & Robotics',
      slug: 'creative-computing-robotics',
      pathway: 'robotics',
      status: 'published',
      min_age_years: 10,
      max_age_years: 14,
      capacity: 20,
      applications_enabled: true,
      applications_open_at: '2026-10-15T00:00:00Z',
      applications_close_at: '2026-12-01T23:59:59Z',
      applications_count: 18,
      enrolments_count: 8,
      created_at: '2026-09-20T11:00:00Z',
    },
  ],
  total: 2,
  page: 1,
  page_size: 20,
}

const ACCOUNTS_LIST = {
  items: [
    {
      id: '44444444-4444-4444-8444-444444444444',
      email: 'grace.hopper@navy.mil',
      status: 'active',
      created_at: '2026-11-01T08:30:00Z',
    },
    {
      id: '77777777-7777-7777-7777-777777777777',
      email: 'nikola.tesla@invent.org',
      status: 'active',
      created_at: '2026-11-04T11:45:00Z',
    },
  ],
  total: 2,
  page: 1,
  page_size: 20,
}

async function setupSyntheticApiMocks(page: any) {
  await page.route('**/api/v1/me', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(ADMIN_USER_AAL2),
    })
  })

  await page.route('**/api/v1/auth/csrf', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ csrf_token: 'csrf-admin-synthetic-token-2026' }),
    })
  })

  await page.route('**/api/v1/admin/entry', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(ADMIN_ENTRY),
    })
  })

  await page.route('**/api/v1/admin/overview', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(OVERVIEW_METRICS),
    })
  })

  await page.route('**/api/v1/admin/guardians?*', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(GUARDIANS_LIST),
    })
  })

  await page.route('**/api/v1/admin/guardians/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(GUARDIAN_DETAIL),
    })
  })

  await page.route('**/api/v1/admin/learners?*', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(LEARNERS_LIST),
    })
  })

  await page.route('**/api/v1/admin/learners/bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(LEARNER_DETAIL),
    })
  })

  await page.route('**/api/v1/admin/applications?*', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(APPLICATIONS_LIST),
    })
  })

  await page.route('**/api/v1/admin/applications/22222222-2222-2222-2222-222222222222', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(APPLICATION_DETAIL),
    })
  })

  await page.route('**/api/v1/admin/programs?*', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(PROGRAMS_LIST),
    })
  })

  await page.route('**/api/v1/admin/consents?*', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: LEARNER_DETAIL.consent_history,
        total: 2,
        page: 1,
        page_size: 20,
      }),
    })
  })

  await page.route('**/api/v1/admin/document-acceptances?*', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: APPLICATION_DETAIL.document_acceptances,
        total: 1,
        page: 1,
        page_size: 20,
      }),
    })
  })

  await page.route('**/api/v1/admin/accounts?*', async (route: any) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(ACCOUNTS_LIST),
    })
  })
}

test.describe('Admin Portal Visual Verification & Screenshots', () => {
  const pagesToCapture = [
    { name: 'admin-dashboard', path: '/admin' },
    { name: 'admin-guardians', path: '/admin/guardians' },
    { name: 'admin-guardian-detail', path: '/admin/guardians/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa' },
    { name: 'admin-learners', path: '/admin/learners' },
    { name: 'admin-learner-detail', path: '/admin/learners/bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb' },
    { name: 'admin-applications', path: '/admin/applications' },
    { name: 'admin-application-detail', path: '/admin/applications/22222222-2222-2222-2222-222222222222' },
    { name: 'admin-programs', path: '/admin/programs' },
    { name: 'admin-consents', path: '/admin/consents' },
    { name: 'admin-account', path: '/admin/account' },
  ]

  for (const pageConfig of pagesToCapture) {
    test(`capture desktop screenshot: ${pageConfig.name}`, async ({ page }) => {
      await page.setViewportSize({ width: 1280, height: 800 })
      await setupSyntheticApiMocks(page)
      await page.goto(pageConfig.path)
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(500)

      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, `${pageConfig.name}-desktop.png`),
        fullPage: true,
      })
    })

    test(`capture mobile screenshot: ${pageConfig.name}`, async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 812 })
      await setupSyntheticApiMocks(page)
      await page.goto(pageConfig.path)
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(500)

      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, `${pageConfig.name}-mobile.png`),
        fullPage: true,
      })
    })
  }
})
