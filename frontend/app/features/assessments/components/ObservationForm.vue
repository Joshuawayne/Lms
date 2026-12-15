<!--
  ObservationForm — record what a teacher saw, in under a minute.

  One observation = one focus area (a competency, a value, or "how they worked"), what was seen,
  and optionally the feedback given and a next step agreed with the learner. There is no rating:
  the growth model keeps evidence descriptive and "not yet observed" separate from "low".

  The prompts follow well-evidenced practice for learners: feedback names the strategy or effort,
  not the person ("you tested one LED at a time", not "you're clever"); next steps are small,
  concrete and in "when…, I will…" form so they are easy to act on and to follow up next session.
-->
<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'
import {
  DOMAIN_LABELS,
  apiErrorDetail,
  useObservationFramework,
  type FocusArea,
  type ObservationDomain,
} from '~/features/assessments/composables/useObservationFramework'

type Recorded = components['schemas']['RecordedObservationResponse']

const props = defineProps<{
  enrolmentId: string
  learnerName: string
  /** The session the observation was made in; the date is taken from it. */
  sessionId?: string | null
  sessionLabel?: string | null
  /** Pre-select an area, e.g. the next competency not yet observed. */
  suggestedArea?: FocusArea | null
}>()

const emit = defineEmits<{
  saved: [data: Recorded]
  cancel: []
}>()

const { $api } = useNuxtApp()
const { framework, error: frameworkError, ensure, areasFor } = useObservationFramework()

const domain = ref<ObservationDomain>('competency')
const focus = ref<string>('')
const observation = ref('')
const evidenceNote = ref('')
const feedbackGiven = ref('')
const nextStep = ref('')
const showMore = ref(false)
const saving = ref(false)
const saveError = ref<string | null>(null)

const DOMAINS = Object.entries(DOMAIN_LABELS) as [ObservationDomain, string][]
const areas = computed(() => areasFor(domain.value))
const selectedArea = computed(() => areas.value.find(a => a.code === focus.value) ?? null)
const canSave = computed(() => Boolean(focus.value) && observation.value.trim().length >= 5 && !saving.value)

function applySuggestion() {
  if (props.suggestedArea) {
    domain.value = props.suggestedArea.domain
    focus.value = props.suggestedArea.code
  }
}

// The suggestion can arrive after mount (the page loads the learner first); apply it if nothing
// has been chosen yet.
watch(() => props.suggestedArea, (area) => {
  if (area && !focus.value) applySuggestion()
})

watch(domain, (d) => {
  if (!areasFor(d).some(a => a.code === focus.value)) {
    focus.value = d === 'process' ? 'general' : ''
  }
})

async function save() {
  if (!canSave.value) return
  saving.value = true
  saveError.value = null
  try {
    const data = await $api<Recorded>(`/api/v1/teacher/learners/${props.enrolmentId}/observations`, {
      method: 'POST',
      body: {
        session_id: props.sessionId || null,
        domain: domain.value,
        focus: focus.value,
        observation: observation.value,
        evidence_note: evidenceNote.value || null,
        feedback_given: feedbackGiven.value || null,
        next_step: nextStep.value || null,
      },
    })
    observation.value = ''
    evidenceNote.value = ''
    feedbackGiven.value = ''
    nextStep.value = ''
    emit('saved', data)
  } catch (err: unknown) {
    saveError.value = apiErrorDetail(err, 'The observation could not be saved.')
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  await ensure()
  applySuggestion()
})
</script>

<template>
  <form class="bg-white rounded-2xl border border-purple-200 p-5 shadow-xs space-y-4" data-testid="observation-form" @submit.prevent="save">
    <div class="flex items-start justify-between gap-3">
      <div>
        <h2 class="text-base font-heading font-semibold text-slate-900">Note an observation</h2>
        <p class="text-xs text-slate-500">
          {{ learnerName }}<template v-if="sessionLabel"> · {{ sessionLabel }}</template>
        </p>
      </div>
      <button type="button" class="text-xs text-slate-500 hover:text-slate-700" @click="emit('cancel')">Close</button>
    </div>

    <p v-if="frameworkError" class="text-xs text-rose-700" role="alert">{{ frameworkError }}</p>

    <template v-if="framework">
      <div class="flex flex-wrap gap-1.5" role="radiogroup" aria-label="Kind of observation">
        <button
          v-for="[key, label] in DOMAINS"
          :key="key"
          type="button"
          role="radio"
          :aria-checked="domain === key"
          class="px-3 py-1.5 rounded-lg border text-xs font-semibold transition"
          :class="domain === key ? 'bg-purple-600 text-white border-purple-600' : 'bg-white text-slate-600 border-slate-200 hover:border-slate-300'"
          @click="domain = key"
        >
          {{ label }}
        </button>
      </div>

      <div v-if="domain !== 'process'" class="flex flex-wrap gap-1.5" role="radiogroup" :aria-label="`Which ${DOMAIN_LABELS[domain].toLowerCase()}`">
        <button
          v-for="a in areas"
          :key="a.code"
          type="button"
          role="radio"
          :aria-checked="focus === a.code"
          class="px-2.5 py-1 rounded-full border text-[11px] font-medium transition"
          :class="focus === a.code ? 'bg-purple-50 text-purple-800 border-purple-400' : 'bg-white text-slate-600 border-slate-200 hover:border-slate-300'"
          @click="focus = a.code"
        >
          {{ a.label }}
          <span v-if="suggestedArea && suggestedArea.code === a.code && suggestedArea.domain === a.domain" class="ml-1 text-[10px] text-purple-600">· not yet observed</span>
        </button>
      </div>

      <p v-if="selectedArea" class="text-[11px] text-slate-500 flex gap-1.5">
        <UIcon name="i-lucide-eye" class="w-3.5 h-3.5 shrink-0 mt-px text-purple-500" />
        <span><strong class="font-semibold text-slate-600">Look for:</strong> {{ selectedArea.look_for }}</span>
      </p>

      <label class="block space-y-1">
        <span class="text-xs font-semibold text-slate-700">What did you see? <span class="font-normal text-slate-400">(what they did or said, not a judgement)</span></span>
        <textarea
          v-model="observation"
          rows="2"
          maxlength="1000"
          required
          data-testid="observation-text"
          class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm"
          placeholder="e.g. Tested one LED at a time until she found the loose wire."
        />
      </label>

      <label class="block space-y-1">
        <span class="text-xs font-semibold text-slate-700">Next step agreed <span class="font-normal text-slate-400">(optional — it comes back as a follow-up)</span></span>
        <input
          v-model="nextStep"
          maxlength="300"
          data-testid="observation-next-step"
          class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm"
          placeholder="Small and concrete, e.g. When the code fails, read the error line before changing anything."
        >
      </label>

      <button v-if="!showMore" type="button" class="text-xs font-semibold text-purple-700" @click="showMore = true">
        + Feedback given and evidence
      </button>
      <template v-else>
        <label class="block space-y-1">
          <span class="text-xs font-semibold text-slate-700">Feedback you gave</span>
          <input
            v-model="feedbackGiven"
            maxlength="500"
            class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm"
            placeholder="Name the strategy, not the person: “Checking one change at a time found it.”"
          >
        </label>
        <label class="block space-y-1">
          <span class="text-xs font-semibold text-slate-700">Evidence <span class="font-normal text-slate-400">(where to find it: project, file, photo)</span></span>
          <input v-model="evidenceNote" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="e.g. traffic-light.ino in her project folder">
        </label>
      </template>

      <p v-if="saveError" class="text-xs text-rose-700" role="alert">{{ saveError }}</p>

      <div class="flex items-center justify-end gap-3 pt-1">
        <p class="text-[11px] text-slate-400 mr-auto">Staff-only until a report is reviewed and released.</p>
        <UButton type="submit" size="sm" :loading="saving" :disabled="!canSave" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" data-testid="save-observation">
          Save observation
        </UButton>
      </div>
    </template>
  </form>
</template>
