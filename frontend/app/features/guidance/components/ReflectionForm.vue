<!--
  ReflectionForm — write or edit a private reflection with the three prompts for its kind
  (after a session, supporting a learner, or my teaching). Private to the author: administrators
  and other teachers cannot read it, and it never appears in reports.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { apiErrorDetail } from '~/features/assessments/composables/useObservationFramework'

type Reflection = components['schemas']['ReflectionResponse']
type Prompts = components['schemas']['ReflectionPromptsResponse']

const props = defineProps<{
  prompts: Prompts[]
  kind: Prompts['kind']
  /** Context line, e.g. "Saturday Group A · 8 Dec 2026". */
  context?: string | null
  sessionId?: string | null
  enrolmentId?: string | null
  classId?: string | null
  /** Edit an existing reflection instead of creating one. */
  existing?: Reflection | null
}>()
const emit = defineEmits<{ saved: [reflection: Reflection], cancel: [] }>()

const { $api } = useNuxtApp()
const worked = ref(props.existing?.what_worked ?? '')
const change = ref(props.existing?.what_to_change ?? '')
const notes = ref(props.existing?.notes ?? '')
const saving = ref(false)
const error = ref<string | null>(null)

const prompt = computed(() => props.prompts.find(p => p.kind === props.kind) ?? null)
const canSave = computed(() => (worked.value + change.value + notes.value).trim().length >= 3 && !saving.value)

async function save() {
  if (!canSave.value) return
  saving.value = true
  error.value = null
  try {
    const body = { what_worked: worked.value || null, what_to_change: change.value || null, notes: notes.value || null }
    const saved = props.existing
      ? await $api<Reflection>(`/api/v1/teacher/reflections/${props.existing.id}`, {
          method: 'PUT',
          body: { ...body, expected_updated_at: props.existing.updated_at },
        })
      : await $api<Reflection>('/api/v1/teacher/reflections', {
          method: 'POST',
          body: {
            ...body,
            kind: props.kind,
            session_id: props.sessionId || null,
            enrolment_id: props.enrolmentId || null,
            class_id: props.classId || null,
          },
        })
    emit('saved', saved)
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'The reflection could not be saved.')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <form v-if="prompt" class="bg-white rounded-2xl border border-amber-200 p-5 space-y-3" data-testid="reflection-form" @submit.prevent="save">
    <div class="flex items-start justify-between gap-3">
      <div>
        <h2 class="text-base font-heading font-semibold text-slate-900 flex items-center gap-2">
          <UIcon name="i-lucide-lock" class="w-4 h-4 text-amber-600" />
          {{ prompt.label }}
        </h2>
        <p class="text-xs text-slate-500">
          <template v-if="context">{{ context }} · </template>Private to you — not visible to administrators or in reports.
        </p>
      </div>
      <button type="button" class="text-xs text-slate-500 hover:text-slate-700" @click="emit('cancel')">Close</button>
    </div>
    <label class="block space-y-1">
      <span class="text-xs font-semibold text-slate-700">{{ prompt.what_worked }}</span>
      <textarea v-model="worked" rows="2" maxlength="2000" data-testid="reflection-worked" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" />
    </label>
    <label class="block space-y-1">
      <span class="text-xs font-semibold text-slate-700">{{ prompt.what_to_change }}</span>
      <textarea v-model="change" rows="2" maxlength="2000" data-testid="reflection-change" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" />
    </label>
    <label class="block space-y-1">
      <span class="text-xs font-semibold text-slate-700">{{ prompt.notes }}</span>
      <textarea v-model="notes" rows="2" maxlength="4000" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" />
    </label>
    <p v-if="error" class="text-xs text-rose-700" role="alert">{{ error }}</p>
    <div class="flex justify-end">
      <UButton type="submit" size="sm" :loading="saving" :disabled="!canSave" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" data-testid="save-reflection">
        Save reflection
      </UButton>
    </div>
  </form>
</template>
