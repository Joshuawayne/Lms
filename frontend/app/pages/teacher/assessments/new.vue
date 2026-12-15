<!--
  Assess a project — /teacher/assessments/new?enrolment=<id>[&session=<id>&on=<yyyy-mm-dd>]

  Pick a rubric version, name the project and judge each criterion on its own. Criteria left
  blank stay "not assessed". Group work needs this learner's own contribution, so each learner is
  judged on what they did. Feedback and an optional next step follow the same prompts as
  observations; the next step comes back as a follow-up.
-->
<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'
import { apiErrorDetail, formatShortDay } from '~/features/assessments/composables/useObservationFramework'
import { LEVELS, LEVEL_LABELS, useRubrics, type RubricLevel } from '~/features/assessments/composables/useRubrics'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type Growth = components['schemas']['LearnerGrowthResponse']
type Recorded = components['schemas']['RecordedAssessmentResponse']

const route = useRoute()
const router = useRouter()
const { $api } = useNuxtApp()
const enrolmentId = typeof route.query.enrolment === 'string' ? route.query.enrolment : ''
const sessionId = typeof route.query.session === 'string' ? route.query.session : null
const sessionOn = typeof route.query.on === 'string' ? route.query.on : null

const { rubrics, error: rubricsError, load: loadRubrics } = useRubrics()
const learner = ref<Growth | null>(null)
const learnerError = ref<string | null>(null)

const rubricId = ref('')
const projectTitle = ref('')
const levels = ref<Record<string, RubricLevel | null>>({})
const comments = ref<Record<string, string>>({})
const groupProject = ref(false)
const contribution = ref('')
const feedback = ref('')
const evidence = ref('')
const nextStep = ref('')
const saving = ref(false)
const saveError = ref<string | null>(null)

const rubric = computed(() => rubrics.value.find(r => r.id === rubricId.value) ?? null)
const rated = computed(() => rubric.value?.criteria.filter(c => levels.value[c.id]).length ?? 0)
const canSave = computed(() =>
  Boolean(rubric.value) && projectTitle.value.trim().length >= 3 && rated.value > 0
  && (!groupProject.value || contribution.value.trim().length >= 5) && !saving.value,
)

watch(rubricId, () => {
  levels.value = {}
  comments.value = {}
})

function toggle(criterionId: string, level: RubricLevel) {
  levels.value = { ...levels.value, [criterionId]: levels.value[criterionId] === level ? null : level }
}

async function save() {
  if (!canSave.value || !rubric.value) return
  saving.value = true
  saveError.value = null
  try {
    await $api<Recorded>(`/api/v1/teacher/learners/${enrolmentId}/assessments`, {
      method: 'POST',
      body: {
        rubric_id: rubric.value.id,
        session_id: sessionId,
        project_title: projectTitle.value,
        ratings: rubric.value.criteria
          .filter(c => levels.value[c.id])
          .map(c => ({ criterion_id: c.id, level: levels.value[c.id], comment: comments.value[c.id] || null })),
        group_project: groupProject.value,
        contribution: groupProject.value ? contribution.value : null,
        overall_feedback: feedback.value || null,
        evidence_note: evidence.value || null,
        next_step: nextStep.value || null,
      },
    })
    await router.push(`/teacher/learners/${enrolmentId}?saved=assessment`)
  } catch (err: unknown) {
    saveError.value = apiErrorDetail(err, 'The assessment could not be saved.')
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  if (!enrolmentId) {
    learnerError.value = 'Open a learner first, then choose “Assess a project”.'
    return
  }
  try {
    const [growth] = await Promise.all([
      $api<Growth>(`/api/v1/teacher/learners/${enrolmentId}/growth`, { method: 'GET' }),
      loadRubrics(),
    ])
    learner.value = growth
    const builtIn = rubrics.value.find(r => r.title === 'Practical project') ?? rubrics.value[0]
    if (builtIn) rubricId.value = builtIn.id
  } catch (err: unknown) {
    learnerError.value = apiErrorDetail(err, 'This learner is not in one of your classes.')
  }
})
useHead({ title: 'Assess a project — Jjenga Code Teacher' })
</script>

<template>
  <div class="space-y-6">
    <NuxtLink :to="enrolmentId ? `/teacher/learners/${enrolmentId}` : '/teacher/assessments'" class="text-xs text-purple-600 hover:text-purple-700 font-semibold inline-flex items-center gap-1">
      <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
      {{ learner?.learner_name || 'Back' }}
    </NuxtLink>

    <div v-if="learnerError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">{{ learnerError }}</div>

    <form v-else-if="learner" class="space-y-5" data-testid="assessment-form" @submit.prevent="save">
      <div>
        <p class="text-[11px] font-bold uppercase tracking-wider text-purple-700">{{ learner.class_name }}<template v-if="sessionOn"> · Session {{ formatShortDay(sessionOn) }}</template></p>
        <h1 class="text-2xl font-heading font-bold text-slate-900">Assess {{ learner.learner_name }}'s project</h1>
        <p class="text-xs text-slate-500">Judge only what you saw. Each criterion stands alone — nothing is added up into a grade.</p>
      </div>

      <section class="bg-white rounded-2xl border border-slate-200 p-5 space-y-4">
        <div class="grid sm:grid-cols-2 gap-4">
          <label class="block space-y-1">
            <span class="text-xs font-semibold text-slate-700">Project</span>
            <input v-model="projectTitle" maxlength="120" required data-testid="project-title" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="e.g. Arduino traffic light">
          </label>
          <label class="block space-y-1">
            <span class="text-xs font-semibold text-slate-700">Rubric</span>
            <select v-model="rubricId" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white" data-testid="rubric-select">
              <option v-for="r in rubrics" :key="r.id" :value="r.id">{{ r.title }} (v{{ r.version }})</option>
            </select>
          </label>
        </div>
        <p v-if="rubricsError" class="text-xs text-rose-700">{{ rubricsError }}</p>
        <label class="flex items-center gap-2 text-xs text-slate-700">
          <input v-model="groupProject" type="checkbox" class="rounded border-slate-300" data-testid="group-project">
          Group project — judge this learner on their own part
        </label>
        <label v-if="groupProject" class="block space-y-1">
          <span class="text-xs font-semibold text-slate-700">Their contribution</span>
          <input v-model="contribution" maxlength="500" data-testid="contribution" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="e.g. Wrote the timing code and tested each LED.">
        </label>
      </section>

      <section v-if="rubric" class="space-y-2" data-testid="criteria">
        <div class="flex items-baseline justify-between">
          <h2 class="text-sm font-semibold text-slate-700">Criteria</h2>
          <span class="text-[11px] text-slate-500">{{ rated }} of {{ rubric.criteria.length }} assessed</span>
        </div>
        <div v-for="c in rubric.criteria" :key="c.id" class="bg-white rounded-xl border border-slate-200 p-4 space-y-2">
          <div>
            <p class="text-sm font-semibold text-slate-900">{{ c.label }}</p>
            <p class="text-[11px] text-slate-500"><span class="font-semibold text-slate-600">Look for:</span> {{ c.look_for }}</p>
          </div>
          <div class="flex flex-wrap gap-1.5" role="radiogroup" :aria-label="c.label">
            <button
              v-for="lv in LEVELS"
              :key="lv"
              type="button"
              role="radio"
              :aria-checked="levels[c.id] === lv"
              :data-testid="`level-${c.position}-${lv}`"
              class="px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition"
              :class="levels[c.id] === lv ? 'bg-purple-600 text-white border-purple-600' : 'bg-white text-slate-600 border-slate-200 hover:border-slate-300'"
              @click="toggle(c.id, lv)"
            >
              {{ LEVEL_LABELS[lv] }}
            </button>
            <span v-if="!levels[c.id]" class="self-center text-[11px] text-slate-400">Not assessed</span>
          </div>
          <input v-if="levels[c.id]" v-model="comments[c.id]" maxlength="300" class="w-full px-3 py-1.5 rounded-lg border border-slate-200 text-xs" placeholder="What did you see? (optional)">
        </div>
      </section>

      <section class="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
        <label class="block space-y-1">
          <span class="text-xs font-semibold text-slate-700">Feedback you gave</span>
          <textarea v-model="feedback" rows="2" maxlength="1000" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Name what worked and why: “Testing each LED separately is how you found the fault.”" />
        </label>
        <label class="block space-y-1">
          <span class="text-xs font-semibold text-slate-700">Next step agreed <span class="font-normal text-slate-400">(optional — comes back as a follow-up)</span></span>
          <input v-model="nextStep" maxlength="300" data-testid="assessment-next-step" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Small and concrete, e.g. Add a pedestrian button">
        </label>
        <label class="block space-y-1">
          <span class="text-xs font-semibold text-slate-700">Evidence <span class="font-normal text-slate-400">(file, photo or demo)</span></span>
          <input v-model="evidence" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm">
        </label>
      </section>

      <p v-if="saveError" class="text-xs text-rose-700" role="alert">{{ saveError }}</p>
      <div class="flex justify-end">
        <UButton type="submit" :loading="saving" :disabled="!canSave" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" data-testid="save-assessment">
          Save assessment
        </UButton>
      </div>
    </form>
  </div>
</template>
