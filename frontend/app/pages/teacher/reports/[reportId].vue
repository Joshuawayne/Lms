<!--
  Report — /teacher/reports/:reportId

  Review and edit a report assembled from records. While it is a draft (or returned with a note)
  the teacher can edit every section, refresh it from current records (their comment is kept) and
  submit it for review. Submitted and released reports are read-only; released ones never change.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import ReportSections from '~/features/reports/components/ReportSections.vue'
import ReportStatusBadge from '~/features/reports/components/ReportStatusBadge.vue'
import { apiErrorDetail, formatShortDay } from '~/features/assessments/composables/useObservationFramework'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type Report = components['schemas']['LearnerReportResponse']

const route = useRoute()
const { $api } = useNuxtApp()
const reportId = String(route.params.reportId)

const report = ref<Report | null>(null)
const bodies = ref<Record<string, string>>({})
const periodStart = ref('')
const periodEnd = ref('')
const busy = ref<'save' | 'refresh' | 'submit' | null>(null)
const error = ref<string | null>(null)
const notice = ref<string | null>(null)

const dirty = computed(() => report.value?.sections.some(s => (bodies.value[s.key] ?? '') !== s.body) ?? false)
const commentReady = computed(() => (bodies.value.teacher_comment ?? '').trim().length >= 10)

function apply(r: Report) {
  report.value = r
  bodies.value = Object.fromEntries(r.sections.map(s => [s.key, s.body]))
  periodStart.value = r.period_start
  periodEnd.value = r.period_end
}

async function load() {
  try {
    apply(await $api<Report>(`/api/v1/teacher/reports/${reportId}`, { method: 'GET' }))
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Failed to load this report.')
  }
}

async function save(): Promise<boolean> {
  if (!report.value) return false
  busy.value = 'save'
  error.value = null
  try {
    apply(await $api<Report>(`/api/v1/teacher/reports/${reportId}/sections`, {
      method: 'PUT',
      body: {
        expected_updated_at: report.value.updated_at,
        sections: report.value.sections.map(s => ({ key: s.key, body: bodies.value[s.key] ?? '' })),
      },
    }))
    notice.value = 'Saved.'
    return true
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not save the report.')
    return false
  } finally {
    busy.value = null
  }
}

async function refresh() {
  if (!report.value) return
  if (dirty.value && !(await save())) return
  busy.value = 'refresh'
  error.value = null
  try {
    apply(await $api<Report>(`/api/v1/teacher/reports/${reportId}/refresh`, {
      method: 'POST',
      body: { expected_updated_at: report.value.updated_at, period_start: periodStart.value, period_end: periodEnd.value },
    }))
    notice.value = 'Rebuilt from current records. Your comment was kept; other edits were replaced.'
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not refresh the report.')
  } finally {
    busy.value = null
  }
}

async function submit() {
  if (!report.value) return
  if (dirty.value && !(await save())) return
  busy.value = 'submit'
  error.value = null
  try {
    apply(await $api<Report>(`/api/v1/teacher/reports/${reportId}/submit`, {
      method: 'POST',
      body: { expected_updated_at: report.value.updated_at },
    }))
    notice.value = 'Submitted for review. An administrator will release it or return it with a note.'
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not submit the report.')
  } finally {
    busy.value = null
  }
}

onMounted(load)
useHead({ title: 'Report — Jjenga Code Teacher' })
</script>

<template>
  <div class="space-y-6">
    <NuxtLink :to="report ? `/teacher/reports?class=${report.class_id}` : '/teacher/reports'" class="text-xs text-purple-600 hover:text-purple-700 font-semibold inline-flex items-center gap-1">
      <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
      Reports
    </NuxtLink>

    <div v-if="error && !report" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">{{ error }}</div>

    <template v-if="report">
      <div class="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
        <div>
          <p class="text-[11px] font-bold uppercase tracking-wider text-purple-700">{{ report.program_title }} · {{ report.class_name }}</p>
          <h1 class="text-2xl font-heading font-bold text-slate-900">
            {{ report.learner_name }} — {{ report.audience === 'parent' ? 'Parent report' : 'Teacher report' }}
          </h1>
          <p class="text-xs text-slate-500 flex flex-wrap items-center gap-2">
            <span>Version {{ report.version }} · {{ formatShortDay(report.period_start) }} – {{ formatShortDay(report.period_end) }}</span>
            <ReportStatusBadge :status="report.status" />
          </p>
        </div>
      </div>

      <div v-if="report.status === 'returned' && report.review_note" class="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-sm" role="status">
        <span class="font-semibold">Returned:</span> {{ report.review_note }}
      </div>
      <p class="text-xs text-slate-500" data-testid="report-sources">
        Built from {{ report.sources.attendance_sessions }} held session{{ report.sources.attendance_sessions === 1 ? '' : 's' }},
        {{ report.sources.observations }} observation{{ report.sources.observations === 1 ? '' : 's' }} and
        {{ report.sources.assessments }} project assessment{{ report.sources.assessments === 1 ? '' : 's' }}. Check every line before submitting.
      </p>
      <div v-if="notice" class="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs" role="status">{{ notice }}</div>
      <p v-if="error" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs" role="alert">{{ error }}</p>

      <section v-if="report.editable" class="bg-white rounded-xl border border-slate-200 p-4 flex flex-wrap items-end gap-3">
        <label class="space-y-1">
          <span class="block text-[11px] font-semibold text-slate-600">From</span>
          <input v-model="periodStart" type="date" class="px-2.5 py-1.5 rounded-lg border border-slate-200 text-sm">
        </label>
        <label class="space-y-1">
          <span class="block text-[11px] font-semibold text-slate-600">To</span>
          <input v-model="periodEnd" type="date" class="px-2.5 py-1.5 rounded-lg border border-slate-200 text-sm">
        </label>
        <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-refresh-cw" class="rounded-lg bg-white" :loading="busy === 'refresh'" :disabled="busy !== null" data-testid="refresh-report" @click="refresh">
          Rebuild from records
        </UButton>
      </section>

      <ReportSections v-model="bodies" :sections="report.sections" :editable="report.editable" />

      <div v-if="report.editable" class="flex flex-wrap items-center justify-end gap-3">
        <p v-if="!commentReady" class="text-[11px] text-slate-500 mr-auto">Add your own comment to submit.</p>
        <UButton color="neutral" variant="outline" class="rounded-lg bg-white" :loading="busy === 'save'" :disabled="busy !== null || !dirty" data-testid="save-report" @click="save">
          Save
        </UButton>
        <UButton class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" :loading="busy === 'submit'" :disabled="busy !== null || !commentReady" data-testid="submit-report" @click="submit">
          Submit for review
        </UButton>
      </div>
    </template>
  </div>
</template>
