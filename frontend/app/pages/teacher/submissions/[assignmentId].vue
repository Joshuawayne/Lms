<!--
  Submissions — /teacher/submissions/:assignmentId

  One assignment's review board: the exact activity version assigned, and every learner's
  progress. The teacher records work (a note, a link, or the learner's answers) until learners
  can submit themselves, then gives specific feedback and a next step — or asks for a revision,
  which keeps the earlier attempt. Quiz answers are checked for feedback only, never scored.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { CATEGORY_LABELS } from '~/features/activities/blocks/registry'
import { asBlocks, type QuestionData } from '~/features/activities/blocks/types'
import ActivityPlayer from '~/features/activities/player/components/ActivityPlayer.vue'
import { apiErrorDetail, formatShortDay } from '~/features/assessments/composables/useObservationFramework'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type Board = components['schemas']['ReviewBoardResponse']
type Learner = components['schemas']['LearnerAttemptsResponse']

const route = useRoute()
const { $api } = useNuxtApp()
const assignmentId = String(route.params.assignmentId)
const board = ref<Board | null>(null)
const error = ref<string | null>(null)
const open = ref<string | null>(null)
const showActivity = ref(false)
const busy = ref(false)
const formError = ref<string | null>(null)

// Record form
const note = ref('')
const url = ref('')
const answers = ref<Record<string, string | undefined>>({})
// Review form
const feedback = ref('')
const nextStep = ref('')

const blocks = computed(() => asBlocks(board.value?.blocks ?? []))
const questions = computed(() => blocks.value.filter(b => b.type === 'question'))
const PROGRESS: Record<Learner['progress'], { label: string, style: string }> = {
  not_started: { label: 'Not started', style: 'bg-slate-100 text-slate-600' },
  submitted: { label: 'Waiting for feedback', style: 'bg-sky-100 text-sky-800' },
  revision_requested: { label: 'Revising', style: 'bg-amber-100 text-amber-800' },
  reviewed: { label: 'Reviewed', style: 'bg-emerald-100 text-emerald-800' },
}
const counts = computed(() => {
  const c = { not_started: 0, submitted: 0, revision_requested: 0, reviewed: 0 }
  for (const l of board.value?.learners ?? []) c[l.progress] += 1
  return c
})

function optionText(blockId: string, optionId: unknown): string {
  const q = questions.value.find(b => b.id === blockId)
  const opt = (q?.data as QuestionData | undefined)?.options.find(o => o.id === optionId)
  return opt?.text ?? String(optionId)
}

function toggle(l: Learner) {
  open.value = open.value === l.enrolment_id ? null : l.enrolment_id
  note.value = ''
  url.value = ''
  answers.value = {}
  feedback.value = ''
  nextStep.value = ''
  formError.value = null
}

async function load() {
  try {
    board.value = await $api<Board>(`/api/v1/teacher/assignments/${assignmentId}`, { method: 'GET' })
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Failed to load this assignment.')
  }
}

async function record(l: Learner) {
  busy.value = true
  formError.value = null
  try {
    const clean = Object.fromEntries(Object.entries(answers.value).filter(([, v]) => v && v.trim()))
    board.value = await $api<Board>(`/api/v1/teacher/assignments/${assignmentId}/learners/${l.enrolment_id}/submissions`, {
      method: 'POST',
      body: { evidence_note: note.value || null, evidence_url: url.value || null, answers: clean },
    })
    note.value = ''
    url.value = ''
    answers.value = {}
  } catch (err: unknown) {
    formError.value = apiErrorDetail(err, 'Could not record the work.')
  } finally {
    busy.value = false
  }
}

async function review(submissionId: string, decision: 'reviewed' | 'revision_requested') {
  busy.value = true
  formError.value = null
  try {
    board.value = await $api<Board>(`/api/v1/teacher/submissions/${submissionId}/review`, {
      method: 'POST',
      body: { decision, feedback: feedback.value, next_step: nextStep.value || null },
    })
    feedback.value = ''
    nextStep.value = ''
  } catch (err: unknown) {
    formError.value = apiErrorDetail(err, 'Could not save the review.')
  } finally {
    busy.value = false
  }
}

async function close() {
  try {
    board.value = await $api<Board>(`/api/v1/teacher/assignments/${assignmentId}/close`, { method: 'POST' })
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not close the assignment.')
  }
}

onMounted(load)
useHead({ title: computed(() => `${board.value?.title ?? 'Assignment'} — Jjenga Code Teacher`) })
</script>

<template>
  <div class="space-y-6">
    <NuxtLink :to="board ? `/teacher/assignments?class=${board.class_id}` : '/teacher/assignments'" class="text-xs text-purple-600 hover:text-purple-700 font-semibold inline-flex items-center gap-1">
      <UIcon name="i-lucide-arrow-left" class="w-4 h-4" /> Assignments
    </NuxtLink>
    <p v-if="error" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">{{ error }}</p>

    <template v-if="board">
      <div class="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
        <div>
          <p class="text-[11px] font-bold uppercase tracking-wider text-purple-700">{{ board.class_name }}</p>
          <h1 class="text-2xl font-heading font-bold text-slate-900">{{ board.title }}</h1>
          <p class="text-xs text-slate-500">
            {{ CATEGORY_LABELS[board.category] }} · {{ board.activity_title }} v{{ board.activity_version }}
            <template v-if="board.due_on"> · due {{ formatShortDay(board.due_on) }}</template>
            <template v-if="board.status === 'closed'"> · closed</template>
          </p>
          <p v-if="board.instructions" class="text-sm text-slate-700 mt-1">{{ board.instructions }}</p>
        </div>
        <div class="flex gap-2">
          <UButton color="neutral" variant="outline" class="rounded-lg bg-white" icon="i-lucide-eye" @click="showActivity = !showActivity">{{ showActivity ? 'Hide activity' : 'View activity' }}</UButton>
          <UButton v-if="board.status === 'open'" color="neutral" variant="ghost" class="rounded-lg" @click="close">Close</UButton>
        </div>
      </div>

      <div v-if="showActivity" class="max-w-2xl"><ActivityPlayer :blocks="blocks" :title="board.activity_title" reveal-answers /></div>

      <div class="flex flex-wrap gap-1.5 text-[11px] font-semibold">
        <span v-for="(meta, key) in PROGRESS" :key="key" class="px-2 py-0.5 rounded-full" :class="meta.style">{{ counts[key] }} {{ meta.label.toLowerCase() }}</span>
      </div>

      <div class="bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100" data-testid="submission-board">
        <div v-for="l in board.learners" :key="l.enrolment_id">
          <button type="button" class="w-full flex items-center justify-between gap-3 p-4 text-left hover:bg-slate-50" :data-testid="`learner-${l.enrolment_id}`" @click="toggle(l)">
            <span class="text-sm font-semibold text-slate-900">{{ l.learner_name }}</span>
            <span class="flex items-center gap-2">
              <span v-if="l.attempts.length > 1" class="text-[11px] text-slate-400">attempt {{ l.attempts[0]?.attempt }}</span>
              <span class="px-2 py-0.5 rounded-full text-[11px] font-semibold" :class="PROGRESS[l.progress].style">{{ PROGRESS[l.progress].label }}</span>
              <UIcon :name="open === l.enrolment_id ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'" class="w-4 h-4 text-slate-400" />
            </span>
          </button>

          <div v-if="open === l.enrolment_id" class="px-4 pb-4 space-y-3">
            <!-- Latest attempt waiting for review -->
            <div v-if="l.progress === 'submitted' && l.attempts[0]" class="rounded-xl border border-sky-200 bg-sky-50/50 p-3 space-y-2" data-testid="review-form">
              <p class="text-xs font-semibold text-slate-700">Attempt {{ l.attempts[0].attempt }} · {{ formatShortDay(l.attempts[0].submitted_at.slice(0, 10)) }}</p>
              <p v-if="l.attempts[0].evidence_note" class="text-sm text-slate-800">{{ l.attempts[0].evidence_note }}</p>
              <a v-if="l.attempts[0].evidence_url" :href="l.attempts[0].evidence_url" target="_blank" rel="noopener noreferrer" class="text-xs font-semibold text-purple-700 break-all">{{ l.attempts[0].evidence_url }}</a>
              <ul v-if="Object.keys(l.attempts[0].answers).length" class="space-y-1">
                <li v-for="(given, qid) in l.attempts[0].answers" :key="qid" class="text-xs text-slate-700 flex items-start gap-1.5">
                  <UIcon v-if="l.attempts[0].answer_checks[qid]?.correct === true" name="i-lucide-check" class="w-3.5 h-3.5 text-emerald-600 mt-0.5" />
                  <UIcon v-else-if="l.attempts[0].answer_checks[qid]?.correct === false" name="i-lucide-x" class="w-3.5 h-3.5 text-amber-600 mt-0.5" />
                  <UIcon v-else name="i-lucide-message-square" class="w-3.5 h-3.5 text-slate-400 mt-0.5" />
                  <span><span class="font-semibold">{{ (questions.find(q => q.id === qid)?.data as QuestionData | undefined)?.prompt ?? qid }}</span> — {{ optionText(String(qid), given) }}</span>
                </li>
              </ul>
              <textarea v-model="feedback" rows="2" maxlength="2000" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white" placeholder="Specific feedback: what worked and why, and one concrete improvement" data-testid="review-feedback" />
              <input v-model="nextStep" maxlength="300" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white" placeholder="Next step (optional), e.g. Add a wait block inside the loop">
              <div class="flex flex-wrap justify-end gap-2">
                <UButton size="sm" color="neutral" variant="outline" class="rounded-lg bg-white" :loading="busy" :disabled="feedback.trim().length < 5" data-testid="request-revision" @click="review(l.attempts[0].id, 'revision_requested')">Ask for a revision</UButton>
                <UButton size="sm" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" :loading="busy" :disabled="feedback.trim().length < 5" data-testid="mark-reviewed" @click="review(l.attempts[0].id, 'reviewed')">Save feedback</UButton>
              </div>
            </div>

            <!-- Record work: first attempt, or after a revision request -->
            <form v-if="board.status === 'open' && (l.progress === 'not_started' || l.progress === 'revision_requested')" class="rounded-xl border border-slate-200 p-3 space-y-2" data-testid="record-form" @submit.prevent="record(l)">
              <p class="text-xs font-semibold text-slate-700">{{ l.progress === 'revision_requested' ? `Record attempt ${(l.attempts[0]?.attempt ?? 0) + 1}` : 'Record work' }} <span class="font-normal text-slate-400">(on the learner's behalf)</span></p>
              <textarea v-model="note" rows="2" maxlength="2000" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="What they made or showed you" data-testid="record-note" />
              <input v-model="url" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Link to the work (optional), e.g. a Scratch project">
              <div v-for="q in questions" :key="q.id" class="space-y-1">
                <p class="text-xs font-semibold text-slate-700">{{ (q.data as QuestionData).prompt }}</p>
                <select v-if="(q.data as QuestionData).kind === 'single_choice'" v-model="answers[q.id]" class="w-full px-3 py-1.5 rounded-lg border border-slate-200 text-sm bg-white">
                  <option :value="undefined">— not answered —</option>
                  <option v-for="o in (q.data as QuestionData).options" :key="o.id" :value="o.id">{{ o.text }}</option>
                </select>
                <input v-else v-model="answers[q.id]" class="w-full px-3 py-1.5 rounded-lg border border-slate-200 text-sm" placeholder="Their answer">
              </div>
              <div class="flex justify-end">
                <UButton type="submit" size="sm" :loading="busy" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" data-testid="record-submit">Record</UButton>
              </div>
            </form>

            <p v-if="formError" class="text-xs text-rose-700" role="alert">{{ formError }}</p>

            <!-- History -->
            <ol v-if="l.attempts.some(a => a.status !== 'submitted')" class="space-y-2">
              <li v-for="a in l.attempts.filter(x => x.status !== 'submitted')" :key="a.id" class="rounded-lg bg-slate-50 border border-slate-200 p-3 space-y-1">
                <p class="text-[11px] text-slate-500">Attempt {{ a.attempt }} · {{ a.status === 'revision_requested' ? 'revision requested' : 'reviewed' }}<template v-if="a.reviewed_by"> by {{ a.reviewed_by }}</template></p>
                <p v-if="a.evidence_note" class="text-xs text-slate-600">{{ a.evidence_note }}</p>
                <p class="text-sm text-slate-800"><span class="font-semibold">Feedback:</span> {{ a.feedback }}</p>
                <p v-if="a.next_step" class="text-xs text-slate-700"><span class="font-semibold">Next step:</span> {{ a.next_step }}</p>
              </li>
            </ol>
            <NuxtLink :to="`/teacher/learners/${l.enrolment_id}`" class="inline-block text-xs font-semibold text-purple-700">Open {{ l.learner_name }}'s growth page →</NuxtLink>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>
