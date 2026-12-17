/**
 * Learner portal route middleware — requires an active learner account (a child's own sign-in,
 * switched on by their parent). Anyone else is sent to the learner sign-in page.
 */
import { useAuthSessionStore } from '~/stores/authSession'

export default defineNuxtRouteMiddleware(async () => {
  const auth = useAuthSessionStore()
  const { $api } = useNuxtApp()

  if (!auth.currentUser) {
    try {
      await auth.fetchCurrentUser($api)
    } catch {
      return navigateTo('/learner/sign-in')
    }
  }
  if (!auth.isActiveLearner) {
    return navigateTo('/learner/sign-in')
  }
})
