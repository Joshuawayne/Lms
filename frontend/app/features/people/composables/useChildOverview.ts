/**
 * One child's family view (GET /api/v1/parent/children/{id}), shared by the child's pages.
 *
 * The server returns only released and finished work: attendance as context, upcoming sessions,
 * reviewed work with teacher feedback, next steps, released reports and conversation starters.
 */
import { ref, watch, type Ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'

export type ChildOverview = components['schemas']['ChildOverviewResponse']
export type ReviewedWork = components['schemas']['ReviewedWorkResponse']
export type UpcomingSession = components['schemas']['UpcomingSessionResponse']

const ATTENDANCE_LABELS: Record<string, string> = {
  present: 'Present',
  late: 'Came late',
  absent: 'Absent',
  excused: 'Excused',
}

export function attendanceLabel(status: string | null | undefined): string {
  return status ? (ATTENDANCE_LABELS[status] ?? status) : 'Not recorded'
}

export function friendlyDay(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(`${iso.slice(0, 10)}T00:00:00`)
  return d.toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' })
}

export function clock(t: string | null | undefined): string {
  return t ? t.slice(0, 5) : ''
}

export function useChildOverview(learnerId: Ref<string>) {
  const { $api } = useNuxtApp()
  const child = ref<ChildOverview | null>(null)
  const error = ref<string | null>(null)
  const loading = ref(false)

  async function load() {
    loading.value = true
    error.value = null
    try {
      child.value = await $api<ChildOverview>(`/api/v1/parent/children/${learnerId.value}`, { method: 'GET' })
    } catch (err: unknown) {
      const problem = readApiProblem(err)
      error.value = problem?.status === 404
        ? 'This child is not linked to your account yet. The school confirms each relationship before records open.'
        : (problem?.detail ?? 'We could not load this page. Please try again.')
    } finally {
      loading.value = false
    }
  }

  watch(learnerId, load, { immediate: true })
  return { child, error, loading, reload: load }
}
