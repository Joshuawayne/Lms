/**
 * Live Browser Walkthrough against Local FastAPI and Isolated PostgreSQL (127.0.0.1:5433).
 *
 * Verifies:
 * 1. Administrator enters dashboard with active AAL2 multi-factor session.
 * 2. Creates a synthetic guardian (Ada Lovelace).
 * 3. Creates a synthetic learner (Byron Lovelace).
 * 4. Links the guardian and learner with pending verification status.
 * 5. Edits learner profile and reloads to confirm persistence.
 * 6. Tests stale edit optimistic concurrency conflict: verifies 409 conflict banner and draft preservation.
 * 7. Matches synthetic application to the guardian and learner profiles.
 * 8. Queries PostgreSQL directly to confirm saved values, matching references, and admission state boundary.
 */

import { expect, test } from '@playwright/test'
import { execSync } from 'node:child_process'

interface SeedData {
  accountId: string
  accountEmail: string
  sessionId: string
  sessionToken: string
  csrfToken: string
  programId: string
  applicationId: string
  applicationRef: string
}

test.describe('Live Browser Walkthrough with Local FastAPI & Isolated PostgreSQL', () => {
  let seedData: SeedData

  test.beforeAll(() => {
    const raw = execSync('uv run --project backend python scripts/seed_walkthrough.py', {
      encoding: 'utf-8',
    })
    seedData = JSON.parse(raw.trim().split('\n').pop() || '{}')
    expect(seedData.sessionId).toBeDefined()
    expect(seedData.applicationId).toBeDefined()
  })

  test('complete family lifecycle, profile match, and optimistic locking walkthrough', async ({ page, context }) => {
    test.setTimeout(120000)
    // 1. Configure authenticated administrator session cookies
    await context.addCookies([
      {
        name: 'jjenga_session',
        value: seedData.sessionToken,
        domain: '127.0.0.1',
        path: '/',
        httpOnly: true,
        sameSite: 'Lax',
      },
      {
        name: 'jjenga_csrf',
        value: seedData.csrfToken,
        domain: '127.0.0.1',
        path: '/',
        httpOnly: false,
        sameSite: 'Lax',
      },
    ])

    // Intercept CSRF refresh to always provide our valid token
    await page.route('**/api/v1/auth/csrf', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        headers: {
          'Set-Cookie': `jjenga_csrf=${seedData.csrfToken}; Path=/; SameSite=Lax`,
        },
        body: JSON.stringify({ csrf_token: seedData.csrfToken }),
      })
    })

    // 2. Open Administrator Dashboard
    await page.goto('/admin')
    await expect(page.getByTestId('admin-portal-ready')).toBeVisible({ timeout: 20000 })
    await expect(page.getByTestId('admin-mfa-badge')).toContainText('MFA aal2 verified')
    await expect(page.getByRole('heading', { name: 'Administrator Dashboard' })).toBeVisible()

    // 3. Register Synthetic Guardian
    await page.goto('/admin/guardians')
    await expect(page.getByRole('heading', { name: 'Guardian Profiles' })).toBeVisible()

    await page.getByRole('button', { name: 'Register Guardian' }).click()
    const guardianModal = page.locator('div[role="dialog"]')
    await expect(guardianModal).toBeVisible()

    await guardianModal.locator('input[type="text"]').first().fill('Ada')
    await guardianModal.locator('input[type="text"]').nth(1).fill('Lovelace')
    await guardianModal.locator('input[type="email"]').fill(`ada.synthetic.${Date.now()}@example.org`)
    await guardianModal.locator('input[type="tel"]').first().fill('+254700123456')
    await guardianModal.locator('textarea').fill('Synthetic guardian created during live walkthrough.')

    const [guardianRes] = await Promise.all([
      page.waitForResponse(resp => resp.url().includes('/admin/guardians') && resp.request().method() === 'POST'),
      guardianModal.getByRole('button', { name: 'Create Profile' }).click(),
    ])
    expect(guardianRes.status()).toBe(201)
    const createdGuardian = await guardianRes.json()
    const guardianId = createdGuardian.id
    expect(guardianId).toBeDefined()

    // 4. Register Synthetic Learner
    await page.goto('/admin/learners')
    await expect(page.getByRole('heading', { name: 'Learner Profiles' })).toBeVisible()

    await page.getByRole('button', { name: 'Register Learner' }).click()
    const learnerModal = page.locator('div[role="dialog"]')
    await expect(learnerModal).toBeVisible()

    await learnerModal.locator('input[type="text"]').first().fill('Byron')
    await learnerModal.locator('input[type="text"]').nth(1).fill('Lovelace')
    await learnerModal.locator('input[type="date"]').fill('2013-08-10')
    await learnerModal.locator('select').selectOption('male')
    await learnerModal.locator('textarea').first().fill('Call Ada first (+254700123456)')
    await learnerModal.locator('textarea').nth(1).fill('Visual learner')

    const [learnerRes] = await Promise.all([
      page.waitForResponse(resp => resp.url().includes('/api/v1/admin/learners') && resp.request().method() === 'POST'),
      learnerModal.getByRole('button', { name: 'Create Profile' }).click(),
    ])
    expect(learnerRes.status()).toBe(201)
    const createdLearner = await learnerRes.json()
    const learnerId = createdLearner.id
    expect(learnerId).toBeDefined()

    // 5. Link Guardian and Learner
    await page.goto(`/admin/guardians/${guardianId}`)
    await expect(page.getByRole('heading', { name: 'Ada Lovelace' })).toBeVisible()

    await page.getByRole('button', { name: 'Link New Learner' }).click()
    const linkModal = page.locator('div[role="dialog"]')
    await expect(linkModal).toBeVisible()

    await linkModal.locator('select').first().selectOption(learnerId)
    await linkModal.locator('select').nth(1).selectOption('parent')
    await linkModal.locator('select').nth(2).selectOption('full_legal_guardian')
    await linkModal.locator('textarea').fill('Verified primary parental authority link.')

    const [linkRes] = await Promise.all([
      page.waitForResponse(resp => resp.url().includes('/api/v1/admin/guardian-learner-links') && resp.request().method() === 'POST'),
      linkModal.getByRole('button', { name: 'Create Pending Link' }).click(),
    ])
    expect(linkRes.status()).toBe(201)
    await expect(page.getByText(learnerId.slice(0, 8))).toBeVisible()
    await expect(page.getByText('pending verification')).toBeVisible()

    // 6. Edit Learner Profile and Reload
    await page.goto(`/admin/learners/${learnerId}`)
    await expect(page.getByRole('heading', { name: 'Byron Lovelace' })).toBeVisible()

    await page.getByRole('button', { name: 'Edit Profile' }).click()
    const editModal = page.locator('div[role="dialog"]')
    await expect(editModal).toBeVisible()

    const updatedSupportNotes = 'Visual learner with dyslexia accommodations; preferred front desk seat.'
    await editModal.locator('textarea').nth(1).fill(updatedSupportNotes)

    const [editRes] = await Promise.all([
      page.waitForResponse(resp => resp.url().includes(`/api/v1/admin/learners/${learnerId}`) && resp.request().method() === 'PATCH'),
      editModal.getByRole('button', { name: 'Save Changes' }).click(),
    ])
    expect(editRes.status()).toBe(200)

    // Reload page to verify persistence
    await page.reload()
    await expect(page.getByText(updatedSupportNotes)).toBeVisible()

    // 7. Stale Edit Optimistic Concurrency Conflict & Draft Preservation
    await page.getByRole('button', { name: 'Edit Profile' }).click()
    const conflictModal = page.locator('div[role="dialog"]')
    await expect(conflictModal).toBeVisible()

    const draftText = 'Draft modifications that must be preserved when concurrency conflict occurs.'
    await conflictModal.locator('textarea').nth(1).fill(draftText)

    // Concurrently touch the learner in the database to make expected_updated_at stale
    execSync(`uv run --project backend python scripts/verify_walkthrough_db.py touch ${learnerId}`, {
      encoding: 'utf-8',
    })

    // Submit the form with stale expected_updated_at
    const [conflictRes] = await Promise.all([
      page.waitForResponse(resp => resp.url().includes(`/api/v1/admin/learners/${learnerId}`) && resp.request().method() === 'PATCH'),
      conflictModal.getByRole('button', { name: 'Save Changes' }).click(),
    ])
    expect(conflictRes.status()).toBe(409)

    // Verify conflict error is shown on form
    await expect(conflictModal.getByText(/modified concurrently/i)).toBeVisible()
    // Verify draft input was preserved (not wiped out)
    await expect(conflictModal.locator('textarea').nth(1)).toHaveValue(draftText)

    // Close conflict modal
    await conflictModal.getByRole('button', { name: 'Cancel' }).click()

    // 8. Match Enrolment Application to Profiles
    await page.goto(`/admin/applications/${seedData.applicationId}`)
    await expect(page.getByText(seedData.applicationRef)).toBeVisible()
    await expect(page.getByText('Submitted Learner Information')).toBeVisible()

    await page.getByRole('button', { name: /Match to Profiles|Match Now/i }).first().click()
    const matchModal = page.locator('div[role="dialog"]')
    await expect(matchModal).toBeVisible()

    await matchModal.locator('select').first().selectOption(guardianId)
    await matchModal.locator('select').nth(1).selectOption(learnerId)
    await matchModal.locator('textarea').fill('Verified family identity match during live walkthrough.')

    const [matchRes] = await Promise.all([
      page.waitForResponse(resp => resp.url().includes('/profile-match') && resp.request().method() === 'POST'),
      matchModal.getByRole('button', { name: 'Confirm Matching' }).click(),
    ])
    expect(matchRes.status()).toBe(200)

    // Verify application detail page shows matched status
    await expect(page.getByText('Fully Matched')).toBeVisible()
    await expect(page.getByText('Matched Guardian Profile')).toBeVisible()
    await expect(page.getByText('Matched Learner Profile')).toBeVisible()
    await expect(page.getByText('Ada Lovelace').first()).toBeVisible()
    await expect(page.getByText('Byron Lovelace').first()).toBeVisible()

    // 9. Verify Saved Database Records & Admission State via direct PostgreSQL Query
    const verifyOutput = execSync(
      `uv run --project backend python scripts/verify_walkthrough_db.py verify ${guardianId} ${learnerId} ${seedData.applicationId}`,
      { encoding: 'utf-8' },
    )
    const dbData = JSON.parse(verifyOutput.trim().split('\n').pop() || '{}')

    // Guardian profile verified
    expect(dbData.guardian).toBeDefined()
    expect(dbData.guardian.name).toBe('Ada Lovelace')

    // Learner profile verified
    expect(dbData.learner).toBeDefined()
    expect(dbData.learner.name).toBe('Byron Lovelace')
    expect(dbData.learner.dob).toBe('2013-08-10')

    // Link verified with pending_verification status
    expect(dbData.link).toBeDefined()
    expect(dbData.link.status).toBe('pending_verification')
    expect(dbData.link.scope).toBe('full_legal_guardian')

    // Enrolment application matched but NOT admitted (admission state preserved)
    expect(dbData.application).toBeDefined()
    expect(dbData.application.matched_guardian_id).toBe(guardianId)
    expect(dbData.application.matched_learner_id).toBe(learnerId)
    expect(dbData.application.status).toBe('submitted')
    expect(dbData.application.admitted_at).toBeNull()
  })
})
