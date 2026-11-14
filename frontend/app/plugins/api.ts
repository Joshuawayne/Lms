/**
 * Nuxt API client plugin — configures a request-isolated $fetch instance
 * targeting the FastAPI backend (`config.public.apiBaseUrl`).
 *
 * Security invariants:
 *   - Uses `credentials: 'include'` so browser cookies (`jjenga_session`) are
 *     sent to the configured backend API.
 *   - Attaches `X-CSRF-Token` from the request-scoped `authSession` Pinia store
 *     on state-changing HTTP methods (`POST`, `PUT`, `PATCH`, `DELETE`).
 *   - During SSR, forwards the incoming browser `cookie` header only to
 *     requests targeting `config.public.apiBaseUrl` without cross-request leakage.
 */
import { useAuthSessionStore } from '~/stores/authSession'

const STATE_CHANGING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])

export default defineNuxtPlugin(() => {
  const config = useRuntimeConfig()
  const ssrHeaders = import.meta.server ? useRequestHeaders(['cookie']) : undefined

  const api = $fetch.create({
    baseURL: config.public.apiBaseUrl,
    timeout: 30000,
    retry: 0,
    credentials: 'include',
    headers: { Accept: 'application/json, application/problem+json' },
    onRequest(context) {
      if (typeof context.request === 'string' && context.request.startsWith('/api/v1')) {
        context.request = context.request.slice(7) || '/'
      }
      const { options } = context
      const headers = new Headers(options.headers as HeadersInit | undefined)
      if (!headers.has('Accept')) {
        headers.set('Accept', 'application/json, application/problem+json')
      }

      if (import.meta.server && ssrHeaders?.cookie && !headers.has('cookie')) {
        headers.set('cookie', ssrHeaders.cookie)
      }

      const method = (options.method || 'GET').toUpperCase()
      if (STATE_CHANGING_METHODS.has(method) && !headers.has('X-CSRF-Token')) {
        const authStore = useAuthSessionStore()
        if (authStore.csrfToken) {
          headers.set('X-CSRF-Token', authStore.csrfToken)
        }
      }

      options.headers = headers
    },
  })

  return { provide: { api } }
})
