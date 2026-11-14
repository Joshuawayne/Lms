/**
 * Unit tests for the authSession Pinia store.
 *
 * Verifies memory-only session state, CSRF header propagation, pending approval
 * and MFA (aal1 -> aal2) state transitions, account switch cleanup, and the
 * monotonic sessionEpoch guard against late responses after sign-out.
 */
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  type AdminPortalEntry,
  type ApiFetcher,
  type CurrentUserContext,
  type MfaTotpEnrolResponse,
  useAuthSessionStore,
} from '../../../app/stores/authSession'

function makeContext(overrides: Partial<CurrentUserContext> = {}): CurrentUserContext {
  return {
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
      created_at: '2026-11-02T09:00:00Z',
      last_activity_at: '2026-11-02T09:00:00Z',
      idle_expires_at: '2026-11-02T09:30:00Z',
      absolute_expires_at: '2026-11-02T17:00:00Z',
    },
    csrf_token: 'session-csrf-aal1',
    allowed_capabilities: ['mfa:enrol', 'mfa:verify'],
    next_action: 'Enrol an authenticator app (TOTP) and verify a 6-digit code.',
    ...overrides,
  }
}

function makeAdminEntry(accountId = '11111111-1111-4111-8111-111111111111'): AdminPortalEntry {
  return {
    portal_status: 'ready',
    account_id: accountId,
    email: 'admin@jengacode.tech',
    display_name: 'Ada Admin',
    roles: [{ role: 'administrator', program_id: null }],
    mfa_assurance: 'aal2',
    mfa_verified_at: '2026-11-02T09:05:00Z',
    session_id: '33333333-3333-4333-8333-333333333333',
    idle_expires_at: '2026-11-02T09:35:00Z',
    absolute_expires_at: '2026-11-02T17:00:00Z',
    granted_permissions: ['admin:portal:access', 'admin:accounts:read', 'admin:programs:read'],
    notice: 'Protected administrator portal entry verified.',
  }
}

describe('useAuthSessionStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('starts unauthenticated with empty state', () => {
    const store = useAuthSessionStore()
    expect(store.isAuthenticated).toBe(false)
    expect(store.currentUser).toBeNull()
    expect(store.adminEntry).toBeNull()
    expect(store.csrfToken).toBeNull()
    expect(store.isActiveAdminWithAal2).toBe(false)
  })

  it('performs sign-in, MFA enrolment, TOTP verification, and admin portal entry', async () => {
    const store = useAuthSessionStore()
    const aal1Context = makeContext()
    const enrolment: MfaTotpEnrolResponse = {
      factor_id: 'factor-totp-1',
      friendly_name: 'Jjenga Code Authenticator',
      qr_code: '<svg></svg>',
      secret: 'JBSWY3DPEHPK3PXP',
      uri: 'otpauth://totp/JjengaCode:admin?secret=JBSWY3DPEHPK3PXP',
    }
    const aal2Context = makeContext({
      access_state: 'active',
      mfa: {
        required: true,
        enrolled: true,
        assurance_level: 'aal2',
        verified_at: '2026-11-02T09:05:00Z',
        factor_id: 'factor-totp-1',
      },
      csrf_token: 'session-csrf-aal2-rotated',
      allowed_capabilities: ['admin:portal:access', 'admin:accounts:read', 'admin:programs:read'],
    })
    const adminEntry = makeAdminEntry()

    const mockApi = vi.fn(async (path: string) => {
      if (path === '/auth/csrf') return { csrf_token: 'pre-session-csrf' }
      if (path === '/auth/sign-in') return aal1Context
      if (path === '/auth/mfa/totp/enrol') return enrolment
      if (path === '/auth/mfa/totp/verify') return aal2Context
      if (path === '/admin/entry') return adminEntry
      if (path === '/auth/sign-out') return { status: 'signed_out', scope: 'global', revoked_session_count: 1 }
      throw new Error(`Unexpected path: ${path}`)
    }) as unknown as ApiFetcher

    // 1. Sign in -> AAL1 MFA required
    await store.signIn(mockApi, { email: 'Admin@JengaCode.tech', password: 'secret' })
    expect(store.isAuthenticated).toBe(true)
    expect(store.requiresMfa).toBe(true)
    expect(store.isActiveAdminWithAal2).toBe(false)
    expect(store.csrfToken).toBe('session-csrf-aal1')

    // 2. Enrol TOTP
    await store.enrolMfaTotp(mockApi, 'My Authenticator')
    expect(store.activeFactorId).toBe('factor-totp-1')
    expect(store.mfaEnrollment?.secret).toBe('JBSWY3DPEHPK3PXP')

    // 3. Verify TOTP -> elevates to AAL2, clears enrolment secret, rotates CSRF token
    await store.verifyMfaTotp(mockApi, 'factor-totp-1', '123456')
    expect(store.requiresMfa).toBe(false)
    expect(store.isActiveAdminWithAal2).toBe(true)
    expect(store.mfaEnrollment).toBeNull()
    expect(store.csrfToken).toBe('session-csrf-aal2-rotated')

    // 4. Fetch admin entry
    await store.fetchAdminEntry(mockApi)
    expect(store.adminEntry?.portal_status).toBe('ready')

    // 5. Sign out clears all state immediately
    await store.signOut(mockApi, 'global')
    expect(store.isAuthenticated).toBe(false)
    expect(store.currentUser).toBeNull()
    expect(store.adminEntry).toBeNull()
    expect(store.csrfToken).toBeNull()
  })

  it('ignores late responses from an earlier session epoch after sign-out', () => {
    const store = useAuthSessionStore()
    const staleEpoch = store.advanceEpoch()

    // User signs out, advancing the epoch
    store.resetSessionState()

    // Late response from staleEpoch arrives after sign-out
    const applied = store.applyCurrentUserContext(makeContext(), staleEpoch)
    expect(applied).toBe(false)
    expect(store.currentUser).toBeNull()
    expect(store.isAuthenticated).toBe(false)
  })

  it('clears adminEntry when switching to a different account_id', () => {
    const store = useAuthSessionStore()
    const epoch = store.advanceEpoch()
    store.applyCurrentUserContext(makeContext(), epoch)
    store.recordAdminEntry(makeAdminEntry(), epoch)
    expect(store.adminEntry).not.toBeNull()

    // Switch to a second user account
    const secondUser = makeContext({
      account_id: '99999999-9999-4999-8999-999999999999',
      email: 'pending@example.org',
      account_status: 'pending_approval',
      access_state: 'pending_approval',
      roles: [],
    })
    store.applyCurrentUserContext(secondUser, epoch)
    expect(store.adminEntry).toBeNull()
    expect(store.isPendingApproval).toBe(true)
  })

  it('fetchCurrentUser does not toggle loading to true and does not clear session if superseded by signIn', async () => {
    const store = useAuthSessionStore()

    let resolveMe: (value: unknown) => void
    const mePromise = new Promise((resolve) => {
      resolveMe = resolve
    })

    const mockApi = vi.fn(async (path: string) => {
      if (path === '/me') {
        await mePromise
        const error = new Error('Unauthorized') as Error & { status: number; data: unknown }
        error.status = 401
        error.data = { status: 401, title: 'Unauthorized', detail: 'Session expired' }
        throw error
      }
      if (path === '/auth/csrf') return { csrf_token: 'csrf-123' }
      if (path === '/auth/sign-in') return makeContext()
      throw new Error(`Unexpected path: ${path}`)
    }) as unknown as ApiFetcher

    // Background fetchCurrentUser probe begins
    const fetchPromise = store.fetchCurrentUser(mockApi)
    // loading must remain false during background probe
    expect(store.loading).toBe(false)

    // User signs in while background probe is still in-flight
    await store.signIn(mockApi, { email: 'admin@jengacode.tech', password: 'secret' })
    expect(store.isAuthenticated).toBe(true)
    expect(store.currentUser).not.toBeNull()
    expect(store.loading).toBe(false)

    // Now resolve the late 401 from /me
    resolveMe!(null)
    const result = await fetchPromise
    expect(result).toBeNull()

    // Supeseded probe must not have wiped authenticated state or set loading
    expect(store.isAuthenticated).toBe(true)
    expect(store.currentUser).not.toBeNull()
    expect(store.loading).toBe(false)
  })

  it('signIn resets loading to false and captures authError on 401 invalid credentials', async () => {
    const store = useAuthSessionStore()

    const mockApi = vi.fn(async (path: string) => {
      if (path === '/auth/csrf') return { csrf_token: 'csrf-123' }
      if (path === '/auth/sign-in') {
        const error = new Error('Unauthorized') as Error & { status: number; data: unknown }
        error.status = 401
        error.data = { status: 401, title: 'Invalid Credentials', detail: 'Invalid email address or password.' }
        throw error
      }
      throw new Error(`Unexpected path: ${path}`)
    }) as unknown as ApiFetcher

    await expect(
      store.signIn(mockApi, { email: 'admin@jengacode.tech', password: 'wrong' }),
    ).rejects.toThrow()

    expect(store.loading).toBe(false)
    expect(store.authError).toBe('Invalid email address or password.')
    expect(store.isAuthenticated).toBe(false)
  })

  it('signIn captures specific error message on timeout / abort error', async () => {
    const store = useAuthSessionStore()

    const mockApi = vi.fn(async (path: string) => {
      if (path === '/auth/csrf') return { csrf_token: 'csrf-123' }
      if (path === '/auth/sign-in') {
        const error = new Error('The operation was aborted.')
        error.name = 'AbortError'
        throw error
      }
      throw new Error(`Unexpected path: ${path}`)
    }) as unknown as ApiFetcher

    await expect(
      store.signIn(mockApi, { email: 'admin@jengacode.tech', password: 'secret' }),
    ).rejects.toThrow()

    expect(store.loading).toBe(false)
    expect(store.authError).toBe('The sign-in request timed out. Please check your network and try again.')
    expect(store.isAuthenticated).toBe(false)
  })
})


