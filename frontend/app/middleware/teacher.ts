/**
 * Teacher portal route middleware — requires an authenticated, active account with an active
 * teacher role. Teachers do not need MFA; the server re-checks the role and class leadership on
 * every request, so this guard only decides where to send the browser.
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

  if (!auth.hasTeacherRole) {
    return navigateTo('/')
  }
})
