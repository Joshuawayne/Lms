/**
 * Admin portal route middleware — enforces authenticated session, administrator role,
 * and verified AAL2 MFA assurance level before entering any /admin/* route.
 */
import { useAuthSessionStore } from '~/stores/authSession'

export default defineNuxtRouteMiddleware(async () => {
  const auth = useAuthSessionStore()
  const { $api } = useNuxtApp()

  // 1. Resolve current user context if not yet cached in store
  if (!auth.currentUser) {
    try {
      await auth.fetchCurrentUser($api)
    } catch {
      return navigateTo('/sign-in')
    }
  }

  // 2. Reject unauthenticated or inactive accounts
  if (!auth.currentUser || auth.currentUser.access_state !== 'active') {
    return navigateTo('/sign-in')
  }

  // 3. Reject non-administrators
  if (!auth.hasAdminRole) {
    return navigateTo('/')
  }

  // 4. Require AAL2 MFA assurance
  if (auth.requiresMfa || auth.currentUser.mfa.assurance_level !== 'aal2') {
    return navigateTo('/sign-in')
  }

  // 5. Ensure admin entry token / metadata is cached
  if (!auth.adminEntry) {
    try {
      await auth.fetchAdminEntry($api)
    } catch {
      return navigateTo('/sign-in')
    }
  }
})
