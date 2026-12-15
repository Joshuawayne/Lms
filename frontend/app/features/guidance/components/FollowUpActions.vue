<!--
  FollowUpActions — close an open next step as done or dropped, with an optional "did it help?"
  note. Next steps live on observations or on project assessments (``source``). The teacher
  decides; nothing is closed automatically.
-->
<script setup lang="ts">
import { ref } from 'vue'
import type { components } from '~/api/generated/types'
import { apiErrorDetail } from '~/features/assessments/composables/useObservationFramework'

type Growth = components['schemas']['LearnerGrowthResponse']

const props = withDefaults(defineProps<{
  itemId: string
  source?: 'observation' | 'assessment'
}>(), { source: 'observation' })
const emit = defineEmits<{ closed: [growth: Growth] }>()

const { $api } = useNuxtApp()
const choice = ref<'done' | 'dropped' | null>(null)
const note = ref('')
const saving = ref(false)
const error = ref<string | null>(null)

async function confirm() {
  if (!choice.value) return
  saving.value = true
  error.value = null
  try {
    const base = props.source === 'assessment' ? 'assessments' : 'observations'
    const growth = await $api<Growth>(`/api/v1/teacher/${base}/${props.itemId}/next-step`, {
      method: 'POST',
      body: { status: choice.value, note: note.value || null },
    })
    emit('closed', growth)
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not update the next step.')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="space-y-2">
    <div v-if="!choice" class="flex flex-wrap gap-1.5">
      <button type="button" class="px-2.5 py-1 rounded-lg border border-emerald-300 bg-emerald-50 text-emerald-800 text-[11px] font-semibold" data-testid="follow-up-done" @click="choice = 'done'">
        Done
      </button>
      <button type="button" class="px-2.5 py-1 rounded-lg border border-slate-200 bg-white text-slate-600 text-[11px] font-semibold" @click="choice = 'dropped'">
        Drop
      </button>
    </div>
    <div v-else class="flex flex-col sm:flex-row gap-2">
      <input
        v-model="note"
        maxlength="300"
        class="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs"
        :placeholder="choice === 'done' ? 'Did it help? (optional) e.g. Read the error first — fixed it alone' : 'Why drop it? (optional)'"
        data-testid="follow-up-note"
      >
      <div class="flex gap-1.5">
        <UButton size="xs" :loading="saving" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" data-testid="follow-up-confirm" @click="confirm">
          Mark {{ choice }}
        </UButton>
        <UButton size="xs" color="neutral" variant="outline" class="rounded-lg bg-white" @click="choice = null">Back</UButton>
      </div>
    </div>
    <p v-if="error" class="text-[11px] text-rose-700" role="alert">{{ error }}</p>
  </div>
</template>
