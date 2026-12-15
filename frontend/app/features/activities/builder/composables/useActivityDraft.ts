/**
 * useActivityDraft — load an activity, autosave the owner's draft (debounced), publish versions.
 * Saves send the draft timestamp they started from; if the draft was saved elsewhere (another tab)
 * the server answers 409 and autosave stops until the teacher reloads, so nothing is overwritten.
 */
import { ref, watch } from 'vue'
import type { components } from '~/api/generated/types'
import { asBlocks, toApiBlocks, type Block } from '~/features/activities/blocks/types'
import { apiErrorDetail } from '~/features/assessments/composables/useObservationFramework'

export type Activity = components['schemas']['ActivityResponse']
export type Category = components['schemas']['CreateActivityRequest']['category']

const AUTOSAVE_MS = 1500

export function useActivityDraft(activityId: string) {
  const { $api } = useNuxtApp()
  const activity = ref<Activity | null>(null)
  const title = ref('')
  const summary = ref('')
  const category = ref<Category>('lesson')
  const blocks = ref<Block[]>([])
  const updatedAt = ref<string | null>(null)
  const state = ref<'idle' | 'dirty' | 'saving' | 'saved' | 'error' | 'conflict'>('idle')
  const error = ref<string | null>(null)
  let timer: ReturnType<typeof setTimeout> | null = null
  let loading = false

  async function load() {
    loading = true
    try {
      const a = await $api<Activity>(`/api/v1/teacher/activities/${activityId}`, { method: 'GET' })
      activity.value = a
      if (a.draft) {
        title.value = a.draft.title
        summary.value = a.draft.summary ?? ''
        category.value = a.draft.category
        blocks.value = JSON.parse(JSON.stringify(asBlocks(a.draft.blocks))) as Block[]
        updatedAt.value = a.draft.updated_at
      }
      state.value = 'idle'
    } catch (err: unknown) {
      error.value = apiErrorDetail(err, 'Failed to load this activity.')
      state.value = 'error'
    } finally {
      setTimeout(() => {
        loading = false
      }, 0)
    }
  }

  async function save(): Promise<boolean> {
    if (!activity.value?.can_edit || !updatedAt.value || state.value === 'conflict') return false
    if (timer) clearTimeout(timer)
    state.value = 'saving'
    try {
      const res = await $api<components['schemas']['SaveDraftResponse']>(`/api/v1/teacher/activities/${activityId}/draft`, {
        method: 'PUT',
        body: {
          expected_updated_at: updatedAt.value,
          title: title.value,
          summary: summary.value || null,
          category: category.value,
          blocks: toApiBlocks(blocks.value),
        },
      })
      updatedAt.value = res.updated_at
      state.value = 'saved'
      error.value = null
      return true
    } catch (err: unknown) {
      const status = (err as { statusCode?: number, status?: number })?.statusCode ?? (err as { status?: number })?.status
      state.value = status === 409 ? 'conflict' : 'error'
      error.value = apiErrorDetail(err, 'Could not save the draft.')
      return false
    }
  }

  function schedule() {
    if (loading || !activity.value?.can_edit || state.value === 'conflict') return
    state.value = 'dirty'
    if (timer) clearTimeout(timer)
    timer = setTimeout(save, AUTOSAVE_MS)
  }

  async function publish(): Promise<boolean> {
    if (state.value !== 'saved' && state.value !== 'idle' && !(await save())) return false
    try {
      activity.value = await $api<Activity>(`/api/v1/teacher/activities/${activityId}/publish`, {
        method: 'POST',
        body: { expected_updated_at: updatedAt.value },
      })
      updatedAt.value = activity.value.draft?.updated_at ?? updatedAt.value
      error.value = null
      return true
    } catch (err: unknown) {
      error.value = apiErrorDetail(err, 'Could not publish.')
      return false
    }
  }

  watch([title, summary, category, blocks], schedule, { deep: true })

  return { activity, title, summary, category, blocks, state, error, load, save, publish }
}
