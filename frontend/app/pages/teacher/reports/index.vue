<!--
  Reports — /teacher/reports[?class=<id>]

  Report status for every learner in one of the teacher's classes: a detailed teacher report and a
  parent report, each assembled from records and released only after administrator review.
-->
<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'
import ReportStatusBadge from '~/features/reports/components/ReportStatusBadge.vue'
import { apiErrorDetail } from '~/features/assessments/composables/useObservationFramework'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type TeacherClass = components['schemas']['TeacherClassResponse']
type Row = components['schemas']['ClassReportRowResponse']
type Report = components['schemas']['LearnerReportResponse']
type Audience = 'teacher' | 'parent'

const route = useRoute()
const router = useRouter()
const { $api } = useNuxtApp()

const classes = ref<TeacherClass[]>([])
const classId = ref<string>(typeof route.query.class === 'string' ? route.query.class : '')
const rows = ref<Row[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
const creating = ref<string | null>(null)

async function loadRows() {
  if (!classId.value) return
  loading.value = true
  error.value = null
  try {
    rows.value = (await $api<components['schemas']['ClassReportOverviewResponse']>(`/api/v1/teacher/classes/${classId.value}/reports`, { method: 'GET' })).items
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not load reports for this class.')
  } finally {
    loading.value = false
  }
}

async function create(row: Row, audience: Audience) {
  creating.value = `${row.enrolment_id}-${audience}`
  error.value = null
  try {
    const report = await $api<Report>(`/api/v1/teacher/learners/${row.enrolment_id}/reports`, {
      method: 'POST',
      body: { audience },
    })
    await router.push(`/teacher/reports/${report.id}`)
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not start the report.')
  } finally {
    creating.value = null
  }
}

watch(classId, (id) => {
  router.replace({ query: id ? { class: id } : {} })
  loadRows()
})

onMounted(async () => {
  try {
    classes.value = (await $api<components['schemas']['TeacherClassListResponse']>('/api/v1/teacher/classes', { method: 'GET' })).items
    if (!classId.value && classes.value[0]) classId.value = classes.value[0].class_id
    else await loadRows()
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not load your classes.')
  }
})
useHead({ title: 'Reports — Jjenga Code Teacher' })
</script>

<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-2xl font-heading font-bold text-slate-900">Reports</h1>
      <p class="text-sm text-slate-500">
        Drafts are assembled from your attendance, observations and assessments. You review every word and add your own comment;
        an administrator releases it. Private reflections are never used.
      </p>
    </div>

    <label class="block max-w-sm space-y-1">
      <span class="text-xs font-semibold text-slate-700">Class</span>
      <select v-model="classId" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white" data-testid="report-class">
        <option v-for="c in classes" :key="c.class_id" :value="c.class_id">{{ c.class_name }} — {{ c.program_title }}</option>
      </select>
    </label>

    <p v-if="error" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs" role="alert">{{ error }}</p>
    <p v-if="loading" class="text-sm text-slate-400">Loading…</p>

    <div v-else-if="rows.length" class="bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100" data-testid="report-rows">
      <div v-for="r in rows" :key="r.enrolment_id" class="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <NuxtLink :to="`/teacher/learners/${r.enrolment_id}`" class="text-sm font-semibold text-slate-900 hover:text-purple-700">{{ r.learner_name }}</NuxtLink>
        <div class="flex flex-wrap gap-4">
          <div v-for="aud in (['teacher', 'parent'] as const)" :key="aud" class="flex items-center gap-2 text-xs">
            <span class="text-slate-500 w-14">{{ aud === 'teacher' ? 'Teacher' : 'Parent' }}</span>
            <template v-if="(aud === 'teacher' ? r.teacher_report : r.parent_report)">
              <NuxtLink :to="`/teacher/reports/${(aud === 'teacher' ? r.teacher_report : r.parent_report)!.id}`" class="flex items-center gap-1.5 hover:underline">
                <span class="text-slate-600">v{{ (aud === 'teacher' ? r.teacher_report : r.parent_report)!.version }}</span>
                <ReportStatusBadge :status="(aud === 'teacher' ? r.teacher_report : r.parent_report)!.status" />
              </NuxtLink>
              <button
                v-if="(aud === 'teacher' ? r.teacher_report : r.parent_report)!.status === 'released'"
                type="button"
                class="text-purple-700 font-semibold"
                :disabled="creating !== null"
                @click="create(r, aud)"
              >
                New version
              </button>
            </template>
            <button
              v-else
              type="button"
              class="px-2 py-1 rounded-lg border border-purple-200 text-purple-700 font-semibold hover:bg-purple-50"
              :disabled="creating !== null"
              :data-testid="`start-${aud}-report`"
              @click="create(r, aud)"
            >
              {{ creating === `${r.enrolment_id}-${aud}` ? 'Assembling…' : 'Start draft' }}
            </button>
          </div>
        </div>
      </div>
    </div>
    <p v-else-if="classId" class="bg-white rounded-xl border border-dashed border-slate-300 p-6 text-center text-xs text-slate-500">No active learners in this class.</p>
  </div>
</template>
