import { onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import type { LearnerAssignment } from './learnerWork'

type ListResponse = components['schemas']['LearnerAssignmentListResponse']

/** Loads the child's assignments once on mount. */
export function useLearnerAssignments() {
  const { $api } = useNuxtApp()
  const items = ref<LearnerAssignment[]>([])
  const loading = ref(true)
  const error = ref<string | null>(null)

  onMounted(async () => {
    try {
      items.value = (await $api<ListResponse>('/api/v1/learner/assignments', { method: 'GET' })).items
    } catch (err: unknown) {
      error.value = readApiProblem(err)?.detail ?? 'We could not load your work. Try again.'
    } finally {
      loading.value = false
    }
  })

  return { items, loading, error }
}
