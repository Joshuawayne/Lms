/**
 * The signed-in person's notification inbox (GET /api/v1/me/notifications).
 *
 * One shared state per page load: the bell and the full notifications page read the same list.
 * The bell refreshes every minute while the tab is visible, and when the tab comes back into view.
 */
import { onBeforeUnmount, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'

export type NotificationItem = components['schemas']['NotificationResponse']
type Listing = components['schemas']['NotificationListResponse']

const REFRESH_MS = 60_000

export function timeAgo(iso: string): string {
  const seconds = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000)
  if (seconds < 60) return 'just now'
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} h ago`
  const days = Math.floor(seconds / 86400)
  if (days < 7) return days === 1 ? 'yesterday' : `${days} days ago`
  return new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
}

export function useNotifications(options: { poll?: boolean, limit?: number } = {}) {
  const { $api } = useNuxtApp()
  const items = useState<NotificationItem[]>('notifications:items', () => [])
  const unread = useState<number>('notifications:unread', () => 0)
  const error = ref<string | null>(null)
  const loading = ref(false)
  let timer: ReturnType<typeof setInterval> | null = null

  async function refresh() {
    loading.value = true
    try {
      const res = await $api<Listing>('/api/v1/me/notifications', { method: 'GET', query: { limit: options.limit ?? 20 } })
      items.value = res.items
      unread.value = res.unread
      error.value = null
    } catch (err: unknown) {
      error.value = readApiProblem(err)?.detail ?? 'Could not load notifications.'
    } finally {
      loading.value = false
    }
  }

  async function markRead(ids?: string[]) {
    try {
      await $api('/api/v1/me/notifications/read', { method: 'POST', body: { ids: ids ?? null } })
      const now = new Date().toISOString()
      items.value = items.value.map(i => (!ids || ids.includes(i.id)) && !i.read_at ? { ...i, read_at: now } : i)
      unread.value = ids ? Math.max(0, unread.value - ids.length) : 0
    } catch {
      // Reading state is a convenience; the next refresh corrects it.
    }
  }

  function onVisible() {
    if (document.visibilityState === 'visible') void refresh()
  }

  onMounted(() => {
    void refresh()
    if (options.poll) {
      timer = setInterval(() => {
        if (document.visibilityState === 'visible') void refresh()
      }, REFRESH_MS)
      document.addEventListener('visibilitychange', onVisible)
    }
  })
  onBeforeUnmount(() => {
    if (timer) clearInterval(timer)
    document.removeEventListener('visibilitychange', onVisible)
  })

  return { items, unread, error, loading, refresh, markRead }
}
