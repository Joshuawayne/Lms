import { expect, test } from '@playwright/test'

test.describe('Portal authentication, pending approval, MFA (aal2), and admin entry', () => {
  test('unauthenticated visitor is denied /admin access and sees fail-closed gate', async ({ page }) => {
    await page.route('**/api/v1/me', async (route) => {
      await route.fulfill({
        status: 401,
        contentType: 'application/problem+json',
        body: JSON.stringify({
          type: 'about:blank',
          title: 'Authentication Required',
          status: 401,
          detail: 'Sign in to access your Jjenga Code account.',
          instance: '/api/v1/me',
          request_id: 'req-e2e-unauth-admin',
        }),
      })
    })
    await page.goto('/admin')
    const deniedPanel = page.getByTestId('admin-access-denied')
    await expect(deniedPanel).toBeVisible({ timeout: 30000 })
    await expect(deniedPanel).toContainText('Administrator access required')
    await expect(page.getByTestId('admin-portal-ready')).toHaveCount(0)
  })

  test('pending approval identity sees limited account standing and cannot enter /admin', async ({ page }) => {
    let pendingSignedIn = false
    const pendingAccountPayload = {
      account_id: '44444444-4444-4444-8444-444444444444',
      email: 'guardian@example.org',
      display_name: 'Grace Guardian',
      email_verified: true,
      guardian_verified: false,
      account_status: 'pending_approval',
      access_state: 'pending_approval',
      roles: [],
      mfa: {
        required: false,
        enrolled: false,
        assurance_level: 'aal1',
        verified_at: null,
        factor_id: null,
      },
      session: {
        id: '55555555-5555-4555-8555-555555555555',
        created_at: '2026-11-02T10:00:00Z',
        last_activity_at: '2026-11-02T10:00:00Z',
        idle_expires_at: '2026-11-02T10:30:00Z',
        absolute_expires_at: '2026-11-02T22:00:00Z',
      },
      csrf_token: 'csrf-session-pending-123456',
      allowed_capabilities: [],
      next_action: 'Your identity is verified and awaiting Jjenga Code administrator approval and role assignment.',
    }

    await page.route('**/api/v1/me', async (route) => {
      if (!pendingSignedIn) {
        await route.fulfill({
          status: 401,
          contentType: 'application/problem+json',
          body: JSON.stringify({
            type: 'about:blank',
            title: 'Authentication Required',
            status: 401,
            detail: 'Sign in to access your Jjenga Code account.',
            instance: '/api/v1/me',
            request_id: 'req-e2e-unauth',
          }),
        })
        return
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(pendingAccountPayload),
      })
    })

    await page.route('**/api/v1/auth/csrf', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ csrf_token: 'csrf-pre-session-token-123456' }),
      })
    })

    await page.route('**/api/v1/auth/sign-in', async (route) => {
      pendingSignedIn = true
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(pendingAccountPayload),
      })
    })

    await page.goto('/sign-in')
    await page.waitForResponse(resp => resp.url().includes('/me')).catch(() => null)
    await page.waitForTimeout(500)
    await page.getByLabel('Email address').fill('guardian@example.org')
    await page.getByLabel('Password').fill('GuardianSecret!2026')
    await page.getByRole('button', { name: 'Sign in' }).click()

    const standingPanel = page.getByTestId('account-standing-panel')
    await expect(standingPanel).toBeVisible({ timeout: 15000 })
    await expect(page.getByTestId('account-access-state')).toHaveText('pending_approval')
    await expect(standingPanel).toContainText('Not yet verified')
    await expect(standingPanel).toContainText('None assigned')

    // Keep pending account signed in, visit /admin and assert access is denied
    await page.goto('/admin')
    const deniedPanel = page.getByTestId('admin-access-denied')
    await expect(deniedPanel).toBeVisible({ timeout: 15000 })
    await expect(deniedPanel).toContainText('Administrator access required')
    await expect(page.getByTestId('admin-portal-ready')).toHaveCount(0)
  })

  test('administrator completes TOTP MFA enrolment & verification (aal2), enters /admin, and signs out', async ({ page }) => {
    let signedInState: 'unauth' | 'aal1' | 'aal2' = 'unauth'

    const aal1Payload = {
      account_id: '11111111-1111-4111-8111-111111111111',
      email: 'admin@jengacode.tech',
      display_name: 'Ada Admin',
      email_verified: true,
      guardian_verified: false,
      account_status: 'active',
      access_state: 'mfa_required',
      roles: [{ role: 'administrator', program_id: null }],
      mfa: {
        required: true,
        enrolled: false,
        assurance_level: 'aal1',
        verified_at: null,
        factor_id: null,
      },
      session: {
        id: '22222222-2222-4222-8222-222222222222',
        created_at: '2026-11-02T10:00:00Z',
        last_activity_at: '2026-11-02T10:00:00Z',
        idle_expires_at: '2026-11-02T10:30:00Z',
        absolute_expires_at: '2026-11-02T22:00:00Z',
      },
      csrf_token: 'csrf-aal1-token',
      allowed_capabilities: ['mfa:enrol', 'mfa:verify'],
      next_action: 'Enrol an authenticator app (TOTP) and verify a 6-digit code to enter the administrator portal.',
    }

    const aal2Payload = {
      ...aal1Payload,
      access_state: 'active',
      mfa: {
        required: true,
        enrolled: true,
        assurance_level: 'aal2',
        verified_at: '2026-11-02T10:02:00Z',
        factor_id: 'factor-totp-e2e-1',
      },
      session: {
        id: '33333333-3333-4333-8333-333333333333',
        created_at: '2026-11-02T10:02:00Z',
        last_activity_at: '2026-11-02T10:02:00Z',
        idle_expires_at: '2026-11-02T10:32:00Z',
        absolute_expires_at: '2026-11-02T22:00:00Z',
      },
      csrf_token: 'csrf-aal2-rotated-token',
      allowed_capabilities: [
        'admin:portal:access',
        'admin:accounts:read',
        'admin:programs:read',
        'admin:applications:match',
      ],
      next_action: 'Proceed to the administrator entry portal.',
    }

    await page.route('**/api/v1/me', async (route) => {
      if (signedInState === 'unauth') {
        await route.fulfill({
          status: 401,
          contentType: 'application/problem+json',
          body: JSON.stringify({
            type: 'about:blank',
            title: 'Authentication Required',
            status: 401,
            detail: 'Sign in to access your Jjenga Code account.',
            instance: '/api/v1/me',
            request_id: 'req-e2e-me-401',
          }),
        })
        return
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(signedInState === 'aal2' ? aal2Payload : aal1Payload),
      })
    })

    await page.route('**/api/v1/auth/csrf', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ csrf_token: 'csrf-pre-session-admin' }),
      })
    })

    await page.route('**/api/v1/auth/sign-in', async (route) => {
      signedInState = 'aal1'
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(aal1Payload),
      })
    })

    await page.route('**/api/v1/auth/mfa/totp/enrol', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          factor_id: 'factor-totp-e2e-1',
          friendly_name: 'Jjenga Code Authenticator',
          qr_code: '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"></svg>',
          secret: 'JBSWY3DPEHPK3PXP',
          uri: 'otpauth://totp/JjengaCode:admin@jengacode.tech?secret=JBSWY3DPEHPK3PXP',
        }),
      })
    })

    await page.route('**/api/v1/auth/mfa/totp/verify', async (route) => {
      signedInState = 'aal2'
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(aal2Payload),
      })
    })

    await page.route('**/api/v1/admin/entry', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          portal_status: 'ready',
          account_id: '11111111-1111-4111-8111-111111111111',
          email: 'admin@jengacode.tech',
          display_name: 'Ada Admin',
          roles: [{ role: 'administrator', program_id: null }],
          mfa_assurance: 'aal2',
          mfa_verified_at: '2026-11-02T10:02:00Z',
          session_id: '33333333-3333-4333-8333-333333333333',
          idle_expires_at: '2026-11-02T10:32:00Z',
          absolute_expires_at: '2026-11-02T22:00:00Z',
          granted_permissions: [
            'admin:portal:access',
            'admin:accounts:read',
            'admin:programs:read',
            'admin:applications:match',
          ],
          notice: 'Authenticated administrator entry confirmed (aal2).',
        }),
      })
    })

    const sampleApplication = {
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
      matched_guardian_profile_id: null,
      matched_learner_profile_id: null,
    }

    await page.route('**/api/v1/admin/overview', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          applications_count: 42,
          submitted_applications_count: 18,
          learner_profiles_count: 85,
          guardian_profiles_count: 64,
          enrolments_count: 24,
          pending_verifications_count: 3,
          recent_applications: [sampleApplication],
        }),
      })
    })

    await page.route('**/api/v1/admin/applications*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          items: [sampleApplication],
          total: 42,
          page: 1,
          page_size: 20,
        }),
      })
    })

    await page.route('**/api/v1/auth/sign-out', async (route) => {
      signedInState = 'unauth'
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'signed_out',
          scope: 'global',
          revoked_session_count: 1,
        }),
      })
    })

    await page.goto('/sign-in')
    await page.waitForResponse(resp => resp.url().includes('/me')).catch(() => null)
    await page.waitForTimeout(500)
    await page.getByLabel('Email address').fill('admin@jengacode.tech')
    await page.getByLabel('Password').fill('AdminStrongPass!2026')
    await page.getByRole('button', { name: 'Sign in' }).click()

    await expect(page.getByTestId('mfa-step')).toBeVisible({ timeout: 15000 })
    await page.getByTestId('enrol-totp-button').click()

    await expect(page.getByTestId('mfa-enrolment-details')).toBeVisible()
    await expect(page.getByTestId('mfa-enrolment-details')).toContainText('JBSWY3DPEHPK3PXP')

    await page.getByLabel('6-digit authenticator code').fill('654321')
    await page.getByTestId('verify-totp-button').click()

    await expect(page).toHaveURL(/\/admin$/)
    await expect(page.getByTestId('admin-portal-ready')).toBeVisible()
    await expect(page.getByTestId('admin-mfa-badge')).toContainText('MFA aal2 verified')
    await expect(page.getByRole('heading', { name: 'Administrator Dashboard' })).toBeVisible()
    await expect(page.getByRole('cell', { name: 'APP-2026-NBI-0042' })).toBeVisible()

    // Visit Application Inbox and verify inbox view
    await page.getByRole('link', { name: 'Review Applications' }).click()
    await expect(page).toHaveURL(/\/admin\/applications$/)
    await expect(page.getByRole('heading', { name: 'Application Inbox' })).toBeVisible()
    await expect(page.getByText('APP-2026-NBI-0042')).toBeVisible()

    // Return to dashboard and sign out
    await page.goto('/admin')
    await page.getByTestId('admin-sign-out-global').click()
    await expect(page).toHaveURL(/\/sign-in$/)
    await expect(page.getByRole('heading', { name: 'Sign in to your account' })).toBeVisible()
  })
})

