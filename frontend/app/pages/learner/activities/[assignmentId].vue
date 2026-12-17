<!--
  Learner activity — /learner/activities/:assignmentId

  The child works through the activity in the shared player. Answers and notes autosave as a draft
  (resume on any device), "Check my answers" explains choice questions without a score, and
  "Hand it in" submits. After review the teacher's feedback shows above, and "Make it better" is
  only possible when the teacher asked for it. Opening and answer changes are logged as learning
  events with time spent per question.
-->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import ActivityPlayer from '~/features/activities/player/components/ActivityPlayer.vue'
import type { AnswerCheck, Block } from '~/features/activities/blocks/types'
import { dueLabel, useLearningEvents } from '~/features/learner/composables/learnerWork'

definePageMeta({ layout: 'learner', middleware: 'learner' })

type Assignment = components['schemas']['LearnerAssignmentResponse']
type Check = components['schemas']['CheckResponse']
type Saved = components['schemas']['DraftSavedResponse']

const route = useRoute()
const { $api } = useNuxtApp()
const id = computed(() => String(route.params.assignmentId))
const events = useLearningEvents()

const doc = ref<Assignment | null>(null)
const error = ref<string | null>(null)
const answers = ref<Record<string, string | undefined>>({})
const note = ref('')
const link = ref('')
const checks = ref<Record<string, AnswerCheck>>({})
const savedAt = ref<Date | null>(null)
const saving = ref(false)
const checking = ref(false)
const submitting = ref(false)
const justSubmitted = ref(false)
const actionError = ref<string | null>(null)

useHead(() => ({ title: `${doc.value?.title ?? 'Activity'} — Jjenga Code` }))

const blocks = computed(() => (doc.value?.blocks ?? []) as unknown as Block[])
const hasChoiceQuestions = computed(() =>
  blocks.value.some(b => b.type === 'question' && (b.data as { kind?: string }).kind === 'single_choice'))
const latest = computed(() => doc.value?.attempts[0] ?? null)
const reviewed = computed(() => doc.value?.attempts.find(a => a.status !== 'submitted') ?? null)
const canEdit = computed(() => !!doc.value?.can_submit && !justSubmitted.value)

// Time spent on each question, measured from when the page opened or the previous answer.
let lastMark = Date.now()
const elapsed: Record<string, number> = {}
let loaded = false

function cleaned(): Record<string, string | null> {
  const out: Record<string, string | null> = {}
  for (const [k, v] of Object.entries(answers.value)) if (v != null && v !== '') out[k] = v
  return out
}

async function load() {
  try {
    doc.value = await $api<Assignment>(`/api/v1/learner/assignments/${id.value}`, { method: 'GET' })
    const draft = doc.value.draft
    const prior = doc.value.attempts[0]
    const source = draft ?? (doc.value.can_submit ? prior : null)
    answers.value = { ...((source?.answers ?? {}) as Record<string, string>) }
    note.value = source?.evidence_note ?? ''
    link.value = source?.evidence_url ?? ''
    if (draft?.updated_at) savedAt.value = new Date(draft.updated_at)
    events.log({ event_type: 'activity_opened', assignment_id: id.value })
    if (doc.value.attempts.some(a => a.status !== 'submitted')) {
      events.log({ event_type: 'feedback_viewed', assignment_id: id.value })
    }
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'We could not open this activity.'
  } finally {
    lastMark = Date.now()
    setTimeout(() => (loaded = true), 0)
  }
}

let saveTimer: ReturnType<typeof setTimeout> | null = null
function scheduleSave() {
  if (!canEdit.value) return
  if (saveTimer) clearTimeout(saveTimer)
  saveTimer = setTimeout(() => void saveDraft(), 1500)
}

async function saveDraft() {
  if (!canEdit.value) return
  saving.value = true
  try {
    const res = await $api<Saved>(`/api/v1/learner/assignments/${id.value}/draft`, {
      method: 'PUT',
      body: { answers: cleaned(), evidence_note: note.value || null, evidence_url: link.value || null },
    })
    savedAt.value = new Date(res.saved_at)
    actionError.value = null
  } catch (err: unknown) {
    actionError.value = readApiProblem(err)?.detail ?? 'Could not save. Check your internet.'
  } finally {
    saving.value = false
  }
}

watch(answers, (now, before) => {
  if (!loaded) return
  const t = Date.now()
  for (const key of Object.keys(now)) {
    if (now[key] !== before?.[key]) {
      const ms = t - lastMark
      elapsed[key] = (elapsed[key] ?? 0) + ms
      events.log({ event_type: 'answer_changed', assignment_id: id.value, block_id: key, elapsed_ms: Math.min(ms, 86_400_000) })
    }
  }
  const changed = Object.keys(now).filter(k => now[k] !== before?.[k])
  if (changed.length) {
    checks.value = Object.fromEntries(Object.entries(checks.value).filter(([k]) => !changed.includes(k)))
  }
  lastMark = t
  scheduleSave()
}, { deep: true })
watch([note, link], () => loaded && scheduleSave())

async function checkAnswers() {
  checking.value = true
  try {
    const res = await $api<Check>(`/api/v1/learner/assignments/${id.value}/check`, {
      method: 'POST',
      body: { answers: cleaned(), elapsed_ms: { ...elapsed } },
    })
    checks.value = res.results
  } catch (err: unknown) {
    actionError.value = readApiProblem(err)?.detail ?? 'Could not check right now.'
  } finally {
    checking.value = false
  }
}

async function handIn() {
  submitting.value = true
  actionError.value = null
  if (saveTimer) clearTimeout(saveTimer)
  try {
    await $api(`/api/v1/learner/assignments/${id.value}/submissions`, {
      method: 'POST',
      body: { answers: cleaned(), evidence_note: note.value || null, evidence_url: link.value || null },
    })
    justSubmitted.value = true
    await events.flush()
    await load()
  } catch (err: unknown) {
    actionError.value = readApiProblem(err)?.detail ?? 'Could not hand it in. Try again.'
  } finally {
    submitting.value = false
  }
}

onMounted(load)
onBeforeUnmount(() => {
  if (saveTimer) {
    clearTimeout(saveTimer)
    void saveDraft()
  }
  void events.flush()
})
</script>

<template>
  <div class="space-y-5">
    <NuxtLink to="/learner/activities" class="text-sm font-semibold text-emerald-700">
      ← My activities
    </NuxtLink>
    <UAlert v-if="error" color="error" variant="subtle" :description="error" />

    <template v-if="doc">
      <header class="space-y-1">
        <h1 class="text-2xl font-bold" data-testid="activity-title">
          {{ doc.title }}
        </h1>
        <p class="text-sm text-slate-500">
          {{ doc.class_name }}<template v-if="dueLabel(doc.due_on)">
            · {{ dueLabel(doc.due_on) }}
          </template>
        </p>
        <p v-if="doc.instructions" class="text-slate-700 whitespace-pre-line">
          {{ doc.instructions }}
        </p>
      </header>

      <section
        v-if="reviewed"
        class="rounded-2xl p-4 space-y-1"
        :class="reviewed.status === 'revision_requested' ? 'bg-orange-50 border border-orange-200' : 'bg-emerald-50 border border-emerald-200'"
        data-testid="teacher-feedback"
      >
        <p class="font-bold">
          {{ reviewed.status === 'revision_requested' ? 'Your teacher has ideas to make it even better' : 'Your teacher looked at your work' }}
        </p>
        <p v-if="reviewed.feedback" class="text-sm">
          {{ reviewed.feedback }}
        </p>
        <p v-if="reviewed.next_step" class="text-sm font-semibold">
          Try next: {{ reviewed.next_step }}
        </p>
      </section>

      <UAlert
        v-if="justSubmitted || (latest?.status === 'submitted' && !doc.can_submit)"
        color="success"
        variant="subtle"
        title="Handed in!"
        description="Your teacher will look at it soon. You can see it in My work."
        data-testid="handed-in"
      />
      <UAlert v-else-if="doc.status === 'closed' && !latest" color="neutral" variant="subtle" description="This activity is closed." />

      <fieldset :disabled="!canEdit" class="space-y-5">
        <ActivityPlayer v-model:answers="answers" :blocks="blocks" :title="doc.activity_title" :checks="checks" />

        <section v-if="canEdit" class="rounded-2xl bg-white border border-stone-200 p-4 space-y-3">
          <p class="font-bold">
            Show what you did
          </p>
          <UFormField label="A note for your teacher" hint="What did you make? What was tricky?">
            <UTextarea v-model="note" :rows="3" class="w-full" data-testid="evidence-note" />
          </UFormField>
          <UFormField label="Link to your project (optional)" hint="For example your Scratch project link">
            <UInput v-model="link" type="url" placeholder="https://" class="w-full" />
          </UFormField>
        </section>
      </fieldset>

      <UAlert v-if="actionError" color="error" variant="subtle" :description="actionError" />

      <div v-if="canEdit" class="flex flex-wrap items-center gap-3">
        <UButton
          v-if="hasChoiceQuestions"
          color="neutral"
          variant="outline"
          class="rounded-full"
          icon="i-lucide-circle-help"
          :loading="checking"
          data-testid="check-answers"
          @click="checkAnswers"
        >
          Check my answers
        </UButton>
        <UButton class="rounded-full" size="lg" icon="i-lucide-send" :loading="submitting" data-testid="hand-in" @click="handIn">
          {{ latest ? 'Hand in my better version' : 'Hand it in' }}
        </UButton>
        <span class="text-xs text-slate-500" aria-live="polite">
          <template v-if="saving">Saving…</template>
          <template v-else-if="savedAt">Saved {{ savedAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) }}</template>
        </span>
      </div>
    </template>
    <USkeleton v-else-if="!error" class="h-64 rounded-2xl" />
  </div>
</template>
