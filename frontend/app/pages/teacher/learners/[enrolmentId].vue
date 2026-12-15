<!--
  Learner growth — /teacher/learners/:enrolmentId[?session=<id>&on=<yyyy-mm-dd>]

  One learner in one of the teacher's classes: explainable suggestions, what has (and has not yet)
  been observed across the seven competencies and eight values, attendance as context, and the
  observation timeline with next steps to follow up. Opening it from a register (?session=…) opens
  the observation form for that session.

  Growth model: no scores, ranks or labels. "Not yet observed" is a gap in evidence, never "low".
  Names only — the server returns no contact details, dates of birth or guardian data to teachers.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import AssessmentCard from '~/features/assessments/components/AssessmentCard.vue'
import ObservationForm from '~/features/assessments/components/ObservationForm.vue'
import FollowUpActions from '~/features/guidance/components/FollowUpActions.vue'
import SuggestionList from '~/features/guidance/components/SuggestionList.vue'
import {
  DOMAIN_LABELS,
  apiErrorDetail,
  formatShortDay,
  useObservationFramework,
  type FocusArea,
  type ObservationDomain,
} from '~/features/assessments/composables/useObservationFramework'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type Growth = components['schemas']['LearnerGrowthResponse']
type Recorded = components['schemas']['RecordedObservationResponse']
type Coverage = components['schemas']['CoverageItemResponse']

const route = useRoute()
const { $api } = useNuxtApp()
const { framework, ensure } = useObservationFramework()
const enrolmentId = String(route.params.enrolmentId)
const sessionId = typeof route.query.session === 'string' ? route.query.session : null
const sessionOn = typeof route.query.on === 'string' ? route.query.on : null

const growth = ref<Growth | null>(null)
const loading = ref(true)
const fetchError = ref<string | null>(null)
const formOpen = ref(Boolean(sessionId))
const formArea = ref<FocusArea | null>(null)
const formKey = ref(0)
const notice = ref<string | null>(route.query.saved === 'assessment' ? 'Assessment saved.' : null)
const filter = ref<ObservationDomain | 'all'>('all')

const competencies = computed(() => growth.value?.coverage.filter(c => c.domain === 'competency') ?? [])
const values = computed(() => growth.value?.coverage.filter(c => c.domain === 'value') ?? [])
const observedCount = computed(() => growth.value?.coverage.filter(c => c.observations > 0).length ?? 0)
const timeline = computed(() =>
  (growth.value?.observations ?? []).filter(o => filter.value === 'all' || o.domain === filter.value),
)
const attendanceStrip = computed(() => (growth.value?.attendance ?? []).slice(0, 12).reverse())
const sessionLabel = computed(() => (sessionOn ? `Session ${formatShortDay(sessionOn)}` : null))
const isActive = computed(() => growth.value?.enrolment_status === 'active')
const assessLink = computed(() => {
  const session = sessionId ? `&session=${sessionId}${sessionOn ? `&on=${sessionOn}` : ''}` : ''
  return `/teacher/assessments/new?enrolment=${enrolmentId}${session}`
})

async function load() {
  loading.value = true
  fetchError.value = null
  try {
    growth.value = await $api<Growth>(`/api/v1/teacher/learners/${enrolmentId}/growth`, { method: 'GET' })
    if (formOpen.value && !formArea.value) formArea.value = growth.value.suggested_focus ?? null
  } catch (err: unknown) {
    fetchError.value = apiErrorDetail(err, 'Failed to load this learner.')
  } finally {
    loading.value = false
  }
}

function openForm(area: FocusArea | null = null) {
  formArea.value = area ?? growth.value?.suggested_focus ?? null
  formKey.value += 1
  formOpen.value = true
  notice.value = null
}

function areaFor(c: Coverage): FocusArea | null {
  const f = framework.value
  if (!f) return null
  const list = c.domain === 'competency' ? f.competencies : f.values
  return list.find(a => a.code === c.code) ?? null
}

function onSaved(data: Recorded) {
  growth.value = data.growth
  formOpen.value = false
  notice.value = 'Observation saved.'
}

function onUpdated(g: Growth) {
  growth.value = g
  notice.value = 'Next step updated.'
}

const MARK_STYLE: Record<string, string> = {
  present: 'bg-emerald-500',
  late: 'bg-amber-400',
  absent: 'bg-rose-500',
  excused: 'bg-slate-400',
}

onMounted(() => Promise.all([load(), ensure()]))
useHead({ title: computed(() => growth.value ? `${growth.value.learner_name} — Jjenga Code Teacher` : 'Learner — Jjenga Code Teacher') })
</script>

<template>
  <div class="space-y-6">
    <NuxtLink
      :to="growth ? `/teacher/classes/${growth.class_id}` : '/teacher'"
      class="text-xs text-purple-600 hover:text-purple-700 font-semibold inline-flex items-center gap-1"
    >
      <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
      {{ growth?.class_name || 'My classes' }}
    </NuxtLink>

    <div v-if="loading" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-400">Loading…</div>
    <div v-else-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">{{ fetchError }}</div>

    <template v-else-if="growth">
      <div class="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
        <div>
          <p class="text-[11px] font-bold uppercase tracking-wider text-purple-700">{{ growth.program_title }} · {{ growth.class_name }}</p>
          <h1 class="text-2xl font-heading font-bold text-slate-900">{{ growth.learner_name }}</h1>
          <p class="text-xs text-slate-500">
            In this class since {{ formatShortDay(growth.enrolled_on) }}
            <template v-if="!isActive"> · <span class="capitalize">{{ growth.enrolment_status }}</span></template>
          </p>
        </div>
        <div v-if="isActive" class="flex flex-wrap gap-2 self-start sm:self-auto">
          <UButton
            v-if="!formOpen"
            icon="i-lucide-pencil-line"
            class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg"
            data-testid="open-observation"
            @click="openForm()"
          >
            Note an observation
          </UButton>
          <UButton
            :to="`/teacher/reflection?enrolment=${enrolmentId}&learner=${encodeURIComponent(growth.learner_name)}`"
            icon="i-lucide-lock"
            color="neutral"
            variant="ghost"
            class="rounded-lg"
            data-testid="private-note"
          >
            Private note
          </UButton>
          <UButton
            :to="assessLink"
            icon="i-lucide-clipboard-check"
            color="neutral"
            variant="outline"
            class="rounded-lg bg-white"
            data-testid="assess-project"
          >
            Assess a project
          </UButton>
        </div>
      </div>

      <div v-if="notice" class="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs" role="status">{{ notice }}</div>

      <ObservationForm
        v-if="formOpen && isActive"
        :key="formKey"
        :enrolment-id="enrolmentId"
        :learner-name="growth.learner_name"
        :session-id="sessionId"
        :session-label="sessionLabel"
        :suggested-area="formArea"
        @saved="onSaved"
        @cancel="formOpen = false"
      />

      <section v-if="growth.suggestions.length" class="space-y-2">
        <h2 class="text-sm font-semibold text-slate-700">Suggestions</h2>
        <SuggestionList :suggestions="growth.suggestions" actionable @updated="onUpdated" />
      </section>

      <section class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4" data-testid="coverage">
        <div class="flex items-start justify-between gap-3">
          <div>
            <h2 class="text-base font-heading font-semibold text-slate-900">What you've seen so far</h2>
            <p class="text-xs text-slate-500">
              {{ observedCount }} of 15 areas have evidence. “Not yet observed” means no evidence yet — it is not a low result.
              Tap an area to observe it.
            </p>
          </div>
        </div>
        <div v-for="group in [{ label: 'Competencies', items: competencies }, { label: 'Values', items: values }]" :key="group.label" class="space-y-1.5">
          <h3 class="text-[11px] font-bold uppercase tracking-wider text-slate-500">{{ group.label }}</h3>
          <div class="flex flex-wrap gap-1.5">
            <button
              v-for="c in group.items"
              :key="c.code"
              type="button"
              :disabled="!isActive"
              class="px-2.5 py-1 rounded-full border text-[11px] transition"
              :class="c.observations > 0
                ? 'bg-purple-50 border-purple-300 text-purple-800 font-semibold'
                : 'bg-white border-dashed border-slate-300 text-slate-500 hover:border-purple-300'"
              :title="c.observations > 0 ? `Last observed ${formatShortDay(c.last_observed_on)}` : 'Not yet observed'"
              @click="openForm(areaFor(c))"
            >
              {{ c.label }}
              <span v-if="c.observations > 0" class="ml-1 text-purple-600">×{{ c.observations }}</span>
              <span v-else class="ml-1 text-slate-400">· not yet</span>
            </button>
          </div>
        </div>
      </section>

      <section class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-3">
        <div>
          <h2 class="text-base font-heading font-semibold text-slate-900">Attendance, as context</h2>
          <p class="text-xs text-slate-500">Never a score. Missed sessions suggest a recap or a check-in, not a judgement.</p>
        </div>
        <p class="text-xs text-slate-600">
          {{ growth.attendance_summary.held_sessions }} held ·
          {{ growth.attendance_summary.present }} present ·
          {{ growth.attendance_summary.late }} late ·
          {{ growth.attendance_summary.absent }} absent ·
          {{ growth.attendance_summary.excused }} excused<template v-if="growth.attendance_summary.not_recorded"> · {{ growth.attendance_summary.not_recorded }} not recorded</template>
        </p>
        <div v-if="attendanceStrip.length" class="flex flex-wrap items-end gap-1.5" aria-label="Recent sessions, oldest to newest">
          <div v-for="m in attendanceStrip" :key="m.session_id" class="flex flex-col items-center gap-1" :title="`${formatShortDay(m.on)}: ${m.status ?? 'not recorded'}${m.note ? ' — ' + m.note : ''}`">
            <span class="w-5 h-5 rounded-md" :class="m.status ? MARK_STYLE[m.status] : 'border border-dashed border-slate-300 bg-white'" />
            <span class="text-[9px] text-slate-400">{{ new Date(m.on).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }) }}</span>
          </div>
        </div>
      </section>

      <section class="space-y-3" data-testid="projects">
        <div>
          <h2 class="text-sm font-semibold text-slate-700">Projects</h2>
          <p class="text-[11px] text-slate-500">Judged per criterion against a rubric version. Kept apart from competencies and values.</p>
        </div>
        <p v-if="!growth.assessments.length" class="bg-white rounded-xl border border-dashed border-slate-300 p-4 text-center text-xs text-slate-500">
          No project assessed yet.
        </p>
        <AssessmentCard v-for="a in growth.assessments" :key="a.id" :assessment="a" linked @updated="onUpdated" />
      </section>

      <section class="space-y-3" data-testid="observations">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-sm font-semibold text-slate-700">Observations</h2>
          <div class="flex flex-wrap gap-1">
            <button
              v-for="opt in [['all', 'All'], ...Object.entries(DOMAIN_LABELS)]"
              :key="opt[0]"
              type="button"
              class="px-2.5 py-1 rounded-lg text-[11px] font-semibold border"
              :class="filter === opt[0] ? 'bg-slate-800 text-white border-slate-800' : 'bg-white text-slate-600 border-slate-200'"
              @click="filter = opt[0] as ObservationDomain | 'all'"
            >
              {{ opt[1] }}
            </button>
          </div>
        </div>

        <p v-if="!timeline.length" class="bg-white rounded-xl border border-dashed border-slate-300 p-6 text-center text-xs text-slate-500">
          No observations yet. One short note a session, rotated across the class, builds a real picture over a term.
        </p>

        <article v-for="o in timeline" :key="o.id" class="bg-white rounded-xl border border-slate-200 p-4 space-y-2">
          <div class="flex flex-wrap items-center gap-2 text-[11px]">
            <span class="font-semibold text-slate-700">{{ formatShortDay(o.observed_on) }}</span>
            <span class="px-2 py-0.5 rounded-full bg-purple-50 text-purple-800 border border-purple-200">{{ o.focus_label }}</span>
            <span class="text-slate-400">{{ DOMAIN_LABELS[o.domain] }}</span>
            <span v-if="o.recorded_by" class="ml-auto text-slate-400">by {{ o.recorded_by }}</span>
          </div>
          <p class="text-sm text-slate-800">{{ o.observation }}</p>
          <p v-if="o.feedback_given" class="text-xs text-slate-600"><span class="font-semibold">Feedback:</span> {{ o.feedback_given }}</p>
          <p v-if="o.evidence_note" class="text-xs text-slate-600"><span class="font-semibold">Evidence:</span> {{ o.evidence_note }}</p>
          <div v-if="o.next_step" class="rounded-lg bg-slate-50 border border-slate-200 p-2.5 space-y-1.5">
            <p class="text-xs text-slate-800 flex flex-wrap items-center gap-2">
              <UIcon name="i-lucide-flag" class="w-3.5 h-3.5 text-purple-600" />
              <span class="font-semibold">Next step:</span> {{ o.next_step }}
              <span
                class="px-1.5 py-0.5 rounded text-[10px] font-semibold capitalize"
                :class="o.next_step_status === 'open' ? 'bg-purple-100 text-purple-800' : o.next_step_status === 'done' ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-200 text-slate-600'"
              >{{ o.next_step_status }}</span>
            </p>
            <p v-if="o.follow_up_note" class="text-[11px] text-slate-600">Follow-up: {{ o.follow_up_note }}</p>
            <FollowUpActions v-if="o.next_step_status === 'open'" :item-id="o.id" source="observation" @closed="onUpdated" />
          </div>
        </article>
      </section>
    </template>
  </div>
</template>
