/**
 * Family portal route middleware — requires an active account with the parent role whose
 * guardian identity the school has verified. The server re-checks the verified relationship to
 * each child on every request, so this guard only decides where to send the browser.
 */
import { useAuthSessionStore } from '~/stores/authSession'

export default defineNuxtRouteMiddleware(async () => {
  const auth = useAuthSessionStore()
  const { $api } = useNuxtApp()

  if (!auth.currentUser) {
    try {
      await auth.fetchCurrentUser($api)
    } catch {
      return navigateTo('/sign-in')
    }
  }

  if (!auth.currentUser || auth.currentUser.access_state !== 'active') {
    return navigateTo('/sign-in')
  }

  if (!auth.isActiveParent) {
    return navigateTo('/sign-in')
  }
})
