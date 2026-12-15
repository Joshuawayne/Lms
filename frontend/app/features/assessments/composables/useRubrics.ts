/**
 * useRubrics — the shared rubric library (latest version of each rubric) and the example level
 * scale. Levels are labels for one criterion at a time; the UI never adds them up.
 */
import type { components } from '~/api/generated/types'
import { apiErrorDetail } from '~/features/assessments/composables/useObservationFramework'

export type Rubric = components['schemas']['RubricResponse']
export type RubricLevel = components['schemas']['RubricLevelResponse']['value']

export const LEVELS: RubricLevel[] = ['beginning', 'developing', 'achieving', 'exceeding']

export const LEVEL_LABELS: Record<RubricLevel, string> = {
  beginning: 'Beginning',
  developing: 'Developing',
  achieving: 'Achieving',
  exceeding: 'Exceeding',
}

// One hue in steps, so levels read as a progression rather than pass/fail colours.
export const LEVEL_STYLES: Record<RubricLevel, string> = {
  beginning: 'bg-purple-50 text-purple-700',
  developing: 'bg-purple-100 text-purple-800',
  achieving: 'bg-purple-200 text-purple-900',
  exceeding: 'bg-purple-600 text-white',
}

export function useRubrics() {
  const { $api } = useNuxtApp()
  const rubrics = ref<Rubric[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function load(includeHistory = false) {
    loading.value = true
    error.value = null
    try {
      const data = await $api<components['schemas']['RubricListResponse']>('/api/v1/teacher/rubrics', {
        method: 'GET',
        query: includeHistory ? { include_history: true } : undefined,
      })
      rubrics.value = data.items
    } catch (err: unknown) {
      error.value = apiErrorDetail(err, 'Could not load rubrics.')
    } finally {
      loading.value = false
    }
  }

  return { rubrics, loading, error, load }
}
