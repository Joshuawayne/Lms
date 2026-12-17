/**
 * Auth session store — memory-only Pinia store for authenticated user context,
 * CSRF token tracking, TOTP MFA enrolment/verification state, and protected
 * administrator entry context.
 *
 * Security invariants:
 *   - Never persists tokens, cookies, or personal identity state to localStorage
 *     or sessionStorage.
 *   - Uses a monotonic sessionEpoch counter so late or out-of-order responses
 *     cannot repopulate user state after sign-out or account switch.
 *   - Clears portal entry and MFA enrolment state immediately on sign-out,
 *     401 unauthenticated responses, or when switching accounts.
 */
import { defineStore } from 'pinia'
import type { components } from '~/api/generated/types'
import { isTimeoutError, readApiProblem } from '~/api/errors'

export type CurrentUserContext = components['schemas']['CurrentUserContextResponse']
export type AdminPortalEntry = components['schemas']['AdminPortalEntryResponse']
export type CsrfTokenResponse = components['schemas']['CsrfTokenResponse']
export type MfaTotpEnrolResponse = components['schemas']['MfaTotpEnrolResponse']
export type SignInRequest = components['schemas']['SignInRequest']
export type SignOutScope = components['schemas']['SignOutScope']
export type SignOutResponse = components['schemas']['SignOutResponse']
export type AccountAccessState = components['schemas']['AccountAccessState']

export type ApiFetcher = <T>(
  request: string,
  options?: {
    method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
    body?: Record<string, unknown> | BodyInit | null
    headers?: Record<string, string>
  },
) => Promise<T>

let globalSessionEpoch = 0

export interface AuthSessionState {
  currentUser: CurrentUserContext | null
  adminEntry: AdminPortalEntry | null
  csrfToken: string | null
  mfaEnrollment: MfaTotpEnrolResponse | null
  loading: boolean
  authError: string | null
  sessionEpoch: number
}

export const useAuthSessionStore = defineStore('authSession', {
  state: (): AuthSessionState => ({
    currentUser: null,
    adminEntry: null,
    csrfToken: null,
    mfaEnrollment: null,
    loading: false,
    authError: null,
    sessionEpoch: 0,
  }),

  getters: {
    /** True when the server session is authenticated with a resolved user context. */
    isAuthenticated(state): boolean {
      return state.currentUser !== null
    },

    /** Effective access posture returned by the backend. */
    accessState(state): AccountAccessState | null {
      return state.currentUser?.access_state ?? null
    },

    /** True when the account has an active administrator role assignment. */
    hasAdminRole(state): boolean {
      return (
        state.currentUser?.roles.some(assignment => assignment.role === 'administrator')
        ?? false
      )
    },

    /** True when the account has an active teacher role assignment. */
    hasTeacherRole(state): boolean {
      return (
        state.currentUser?.roles.some(assignment => assignment.role === 'teacher')
        ?? false
      )
    },

    /** True when an active account holds a teacher role (teachers do not require MFA). */
    isActiveTeacher(state): boolean {
      return (
        state.currentUser?.access_state === 'active'
        && state.currentUser?.account_status === 'active'
        && state.currentUser.roles.some(assignment => assignment.role === 'teacher')
      )
    },

    /** True when an active account holds the learner role (a child's own sign-in). */
    isActiveLearner(state): boolean {
      return (
        state.currentUser?.access_state === 'active'
        && state.currentUser?.account_status === 'active'
        && state.currentUser.roles.some(assignment => assignment.role === 'learner')
        && state.currentUser.allowed_capabilities.includes('learner:portal:access')
      )
    },

    /** True when an active account holds a parent role and the school has verified the guardian. */
    isActiveParent(state): boolean {
      return (
        state.currentUser?.access_state === 'active'
        && state.currentUser?.account_status === 'active'
        && state.currentUser.roles.some(assignment => assignment.role === 'parent')
        && state.currentUser.allowed_capabilities.includes('parent:portal:access')
      )
    },

    /** True when the account requires MFA elevation before accessing protected routes. */
    requiresMfa(state): boolean {
      return (
        state.currentUser?.access_state === 'mfa_required'
        || (Boolean(state.currentUser?.mfa.required)
          && state.currentUser?.mfa.assurance_level !== 'aal2')
      )
    },

    /** True when the account is awaiting administrator approval. */
    isPendingApproval(state): boolean {
      return state.currentUser?.access_state === 'pending_approval'
    },

    /** True when the account is an active administrator with verified aal2 MFA assurance. */
    isActiveAdminWithAal2(state): boolean {
      return (
        state.currentUser?.access_state === 'active'
        && state.currentUser?.account_status === 'active'
        && state.currentUser?.mfa.assurance_level === 'aal2'
        && state.currentUser.roles.some(assignment => assignment.role === 'administrator')
      )
    },

    /** Active TOTP factor ID from either an in-progress enrolment or existing user context. */
    activeFactorId(state): string | null {
      return state.mfaEnrollment?.factor_id ?? state.currentUser?.mfa.factor_id ?? null
    },
  },

  actions: {
    /** Advances and returns a new monotonic epoch token for guarding async requests. */
    advanceEpoch(): number {
      globalSessionEpoch += 1
      this.sessionEpoch = globalSessionEpoch
      return this.sessionEpoch
    },

    /** Updates CSRF token if the epoch is still current. */
    setCsrfToken(token: string, epoch?: number) {
      if (epoch !== undefined && epoch !== this.sessionEpoch) {
        return
      }
      this.csrfToken = token
    },

    /**
     * Records the authoritative current-user context from the backend.
     * Clears stale adminEntry or mfaEnrollment if the user identity changed
     * or if the response came from an outdated session epoch.
     */
    applyCurrentUserContext(context: CurrentUserContext, epoch?: number): boolean {
      if (epoch !== undefined && epoch !== this.sessionEpoch) {
        return false
      }
      const previousAccountId = this.currentUser?.account_id
      if (previousAccountId && previousAccountId !== context.account_id) {
        this.adminEntry = null
        this.mfaEnrollment = null
      }
      if (context.mfa.assurance_level === 'aal2') {
        this.mfaEnrollment = null
      }
      this.currentUser = context
      this.csrfToken = context.csrf_token
      this.authError = null
      return true
    },

    /** Records TOTP enrolment secret and QR code if the epoch is still current. */
    recordMfaEnrollment(enrollment: MfaTotpEnrolResponse, epoch?: number): boolean {
      if (epoch !== undefined && epoch !== this.sessionEpoch) {
        return false
      }
      this.mfaEnrollment = enrollment
      return true
    },

    /** Records protected administrator portal entry context if the epoch and account match. */
    recordAdminEntry(entry: AdminPortalEntry, epoch?: number): boolean {
      if (epoch !== undefined && epoch !== this.sessionEpoch) {
        return false
      }
      if (this.currentUser && this.currentUser.account_id !== entry.account_id) {
        return false
      }
      this.adminEntry = entry
      return true
    },

    /**
     * Clears all user, MFA, CSRF, and portal state and advances the session epoch
     * so any in-flight responses from before sign-out are ignored.
     */
    resetSessionState() {
      this.advanceEpoch()
      this.currentUser = null
      this.adminEntry = null
      this.csrfToken = null
      this.mfaEnrollment = null
      this.loading = false
      this.authError = null
    },

    /** Ensures a CSRF token is present before state-changing requests such as sign-in. */
    async ensureCsrfToken(api: ApiFetcher): Promise<string> {
      if (this.csrfToken) {
        return this.csrfToken
      }
      const epoch = this.sessionEpoch
      const response = await api<CsrfTokenResponse>('/auth/csrf', { method: 'GET' })
      this.setCsrfToken(response.csrf_token, epoch)
      return response.csrf_token
    },

    /** Fetches current authenticated user context from GET /api/v1/me. */
    async fetchCurrentUser(api: ApiFetcher): Promise<CurrentUserContext | null> {
      const epoch = this.advanceEpoch()
      this.authError = null
      try {
        const context = await api<CurrentUserContext>('/me', { method: 'GET' })
        this.applyCurrentUserContext(context, epoch)
        return this.currentUser
      } catch (err: unknown) {
        const problem = readApiProblem(err)
        if (problem?.status === 401) {
          if (epoch === this.sessionEpoch) {
            this.currentUser = null
            this.adminEntry = null
            this.mfaEnrollment = null
          }
          return null
        }
        if (epoch === this.sessionEpoch) {
          if (isTimeoutError(err)) {
            this.authError = 'Session check timed out. Please refresh the page.'
          } else {
            this.authError = problem?.detail || 'Unable to verify your current session.'
          }
        }
        throw err
      }
    },

    /** Authenticates with email and password via POST /api/v1/auth/sign-in. */
    async signIn(
      api: ApiFetcher,
      credentials: Omit<SignInRequest, 'shared_device'> & { shared_device?: boolean },
    ): Promise<CurrentUserContext> {
      const epoch = this.advanceEpoch()
      this.loading = true
      this.authError = null
      try {
        const csrf = await api<CsrfTokenResponse>('/auth/csrf', { method: 'GET' })
        this.setCsrfToken(csrf.csrf_token, epoch)
        const context = await api<CurrentUserContext>('/auth/sign-in', {
          method: 'POST',
          body: {
            email: credentials.email.trim().toLowerCase(),
            password: credentials.password,
            shared_device: credentials.shared_device ?? false,
          },
          headers: { 'X-CSRF-Token': csrf.csrf_token },
        })
        this.applyCurrentUserContext(context, epoch)
        return context
      } catch (err: unknown) {
        const problem = readApiProblem(err)
        if (epoch === this.sessionEpoch) {
          if (problem?.status === 401) {
            this.authError = problem.detail || 'Invalid email or password.'
          } else if (problem?.status === 403) {
            this.authError = problem.detail || 'Sign-in is not permitted for this account.'
          } else if (problem?.status === 429) {
            this.authError = problem.detail || 'Too many authentication attempts. Please wait and try again.'
          } else if (problem?.status === 503) {
            this.authError = problem.detail || 'Authentication service is temporarily unavailable.'
          } else if (isTimeoutError(err)) {
            this.authError = 'The sign-in request timed out. Please check your network and try again.'
          } else {
            this.authError = problem?.detail || 'Unable to complete sign-in. Please try again.'
          }
        }
        throw err
      } finally {
        this.loading = false
      }
    },

    /** Starts TOTP authenticator enrolment via POST /api/v1/auth/mfa/totp/enrol. */
    async enrolMfaTotp(
      api: ApiFetcher,
      friendlyName: string = 'Jjenga Code Authenticator',
    ): Promise<MfaTotpEnrolResponse> {
      const epoch = this.sessionEpoch
      this.loading = true
      this.authError = null
      try {
        const enrollment = await api<MfaTotpEnrolResponse>('/auth/mfa/totp/enrol', {
          method: 'POST',
          body: { friendly_name: friendlyName },
        })
        this.recordMfaEnrollment(enrollment, epoch)
        return enrollment
      } catch (err: unknown) {
        const problem = readApiProblem(err)
        if (epoch === this.sessionEpoch) {
          if (isTimeoutError(err)) {
            this.authError = 'Authenticator setup timed out. Please try again.'
          } else {
            this.authError = problem?.detail || 'Unable to start authenticator enrolment.'
          }
        }
        throw err
      } finally {
        this.loading = false
      }
    },

    /** Verifies a 6-digit TOTP code and elevates the session to aal2. */
    async verifyMfaTotp(
      api: ApiFetcher,
      factorId: string,
      code: string,
    ): Promise<CurrentUserContext> {
      const epoch = this.advanceEpoch()
      this.loading = true
      this.authError = null
      try {
        const context = await api<CurrentUserContext>('/auth/mfa/totp/verify', {
          method: 'POST',
          body: {
            factor_id: factorId,
            code: code.trim(),
          },
        })
        this.applyCurrentUserContext(context, epoch)
        return context
      } catch (err: unknown) {
        const problem = readApiProblem(err)
        if (epoch === this.sessionEpoch) {
          if (isTimeoutError(err)) {
            this.authError = 'Verification request timed out. Please try again.'
          } else {
            this.authError = problem?.detail || 'Invalid authenticator code. Please try again.'
          }
        }
        throw err
      } finally {
        this.loading = false
      }
    },

    /** Loads the protected administrator portal entry context from GET /api/v1/admin/entry. */
    async fetchAdminEntry(api: ApiFetcher): Promise<AdminPortalEntry> {
      const epoch = this.sessionEpoch
      this.loading = true
      this.authError = null
      try {
        const entry = await api<AdminPortalEntry>('/admin/entry', { method: 'GET' })
        this.recordAdminEntry(entry, epoch)
        return entry
      } catch (err: unknown) {
        const problem = readApiProblem(err)
        if (epoch === this.sessionEpoch) {
          if (problem?.status === 401) {
            this.currentUser = null
            this.adminEntry = null
            this.mfaEnrollment = null
          }
          this.authError = problem?.detail || 'Administrator portal access denied.'
        }
        throw err
      } finally {
        this.loading = false
      }
    },

    /** Revokes the current session (`local`) or all user sessions (`global`) and clears store state upon confirmed revocation. */
    async signOut(
      api: ApiFetcher,
      scope: SignOutScope = 'local',
    ): Promise<SignOutResponse> {
      const csrf = this.csrfToken
      const headers: Record<string, string> = {}
      if (csrf) {
        headers['X-CSRF-Token'] = csrf
      }
      const response = await api<SignOutResponse>('/auth/sign-out', {
        method: 'POST',
        body: { scope },
        headers,
      })
      if (response?.status === 'signed_out') {
        this.resetSessionState()
      }
      return response
    },
  },
})

