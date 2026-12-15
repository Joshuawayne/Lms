<!--
  Assessments — /teacher/assessments

  The shared rubric library (latest version of each rubric, with what to look for per criterion)
  and the teacher's recent project assessments. Projects are assessed from a learner's page so the
  judgment is always about one learner's work; each criterion is judged on its own, never totalled.
-->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { apiErrorDetail, formatShortDay } from '~/features/assessments/composables/useObservationFramework'
import { useRubrics } from '~/features/assessments/composables/useRubrics'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type Summary = components['schemas']['AssessmentSummaryResponse']

const { $api } = useNuxtApp()
const { rubrics, loading: rubricsLoading, error: rubricsError, load: loadRubrics } = useRubrics()
const recent = ref<Summary[]>([])
const recentError = ref<string | null>(null)
const expanded = ref<string | null>(null)

async function loadRecent() {
  try {
    recent.value = (await $api<components['schemas']['AssessmentSummaryListResponse']>('/api/v1/teacher/assessments', { method: 'GET' })).items
  } catch (err: unknown) {
    recentError.value = apiErrorDetail(err, 'Could not load recent assessments.')
  }
}

onMounted(() => Promise.all([loadRubrics(), loadRecent()]))
useHead({ title: 'Assessments — Jjenga Code Teacher' })
</script>

<template>
  <div class="space-y-8">
    <div>
      <h1 class="text-2xl font-heading font-bold text-slate-900">Assessments</h1>
      <p class="text-sm text-slate-500">
        Judge a project one criterion at a time. Skip any criterion you did not see — it stays “not assessed”, never “low”.
        To assess, open a learner from a class or register and choose <strong>Assess a project</strong>.
      </p>
    </div>

    <section class="space-y-3">
      <div class="flex items-center justify-between gap-3">
        <h2 class="text-sm font-semibold text-slate-700">Rubric library</h2>
        <UButton to="/teacher/assessments/rubrics/new" size="sm" icon="i-lucide-plus" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg">
          New rubric
        </UButton>
      </div>
      <p v-if="rubricsLoading" class="text-sm text-slate-400">Loading…</p>
      <p v-else-if="rubricsError" class="text-sm text-rose-700" role="alert">{{ rubricsError }}</p>
      <div v-else class="bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100" data-testid="rubric-library">
        <div v-for="r in rubrics" :key="r.id" class="p-4 space-y-2">
          <div class="flex flex-wrap items-start justify-between gap-2">
            <button type="button" class="text-left" @click="expanded = expanded === r.id ? null : r.id">
              <p class="text-sm font-semibold text-slate-900">{{ r.title }} <span class="text-[11px] font-normal text-slate-400">v{{ r.version }} · {{ r.criteria.length }} criteria</span></p>
              <p v-if="r.description" class="text-xs text-slate-500">{{ r.description }}</p>
            </button>
            <NuxtLink :to="`/teacher/assessments/rubrics/new?based_on=${r.id}`" class="text-xs font-semibold text-purple-700 hover:text-purple-800">
              New version
            </NuxtLink>
          </div>
          <ol v-if="expanded === r.id" class="space-y-1 pl-4 list-decimal text-xs text-slate-600">
            <li v-for="c in r.criteria" :key="c.id"><span class="font-semibold text-slate-700">{{ c.label }}</span> — {{ c.look_for }}</li>
          </ol>
        </div>
      </div>
    </section>

    <section class="space-y-3">
      <h2 class="text-sm font-semibold text-slate-700">Recent assessments</h2>
      <p v-if="recentError" class="text-sm text-rose-700" role="alert">{{ recentError }}</p>
      <p v-else-if="!recent.length" class="bg-white rounded-xl border border-dashed border-slate-300 p-6 text-center text-xs text-slate-500">
        No project assessments yet.
      </p>
      <div v-else class="bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100" data-testid="recent-assessments">
        <NuxtLink
          v-for="a in recent"
          :key="a.id"
          :to="`/teacher/assessments/${a.id}`"
          class="flex flex-wrap items-baseline justify-between gap-2 p-4 hover:bg-slate-50"
        >
          <div>
            <p class="text-sm font-semibold text-slate-900">{{ a.project_title }}</p>
            <p class="text-xs text-slate-500">{{ a.learner_name }} · {{ a.class_name }}</p>
          </div>
          <p class="text-[11px] text-slate-500">
            {{ formatShortDay(a.assessed_on) }} · {{ a.rated }} of {{ a.criteria }} criteria assessed
            <span v-if="a.next_step_status === 'open'" class="ml-1 px-1.5 py-0.5 rounded bg-purple-100 text-purple-800 font-semibold">next step open</span>
          </p>
        </NuxtLink>
      </div>
    </section>
  </div>
</template>
