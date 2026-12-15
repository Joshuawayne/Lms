<!--
  Report review — /admin/reports/:reportId

  Read a submitted report and release it, or return it to the teacher with a note saying what to
  change. Release is final: the report never changes afterwards.
-->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import ReportSections from '~/features/reports/components/ReportSections.vue'
import ReportStatusBadge from '~/features/reports/components/ReportStatusBadge.vue'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

type Report = components['schemas']['LearnerReportResponse']

const route = useRoute()
const { $api } = useNuxtApp()
const reportId = String(route.params.reportId)
const report = ref<Report | null>(null)
const bodies = ref<Record<string, string>>({})
const note = ref('')
const busy = ref(false)
const error = ref<string | null>(null)
const confirmRelease = ref(false)

function fmt(iso: string) {
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}

function apply(r: Report) {
  report.value = r
  bodies.value = Object.fromEntries(r.sections.map(s => [s.key, s.body]))
}

async function load() {
  try {
    apply(await $api<Report>(`/api/v1/admin/reports/${reportId}`, { method: 'GET' }))
  } catch (err: unknown) {
    error.value = (err as { data?: { detail?: string } })?.data?.detail || 'Failed to load this report.'
  }
}

async function review(decision: 'release' | 'return') {
  busy.value = true
  error.value = null
  try {
    apply(await $api<Report>(`/api/v1/admin/reports/${reportId}/review`, {
      method: 'POST',
      body: { decision, note: note.value || null },
    }))
    note.value = ''
    confirmRelease.value = false
  } catch (err: unknown) {
    error.value = (err as { data?: { detail?: string } })?.data?.detail || 'The decision could not be saved.'
  } finally {
    busy.value = false
  }
}

onMounted(load)
useHead({ title: 'Review report — Jjenga Code Admin' })
</script>

<template>
  <div class="space-y-6 max-w-3xl">
    <p v-if="error" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">{{ error }}</p>
    <template v-if="report">
      <div>
        <p class="text-[11px] font-bold uppercase tracking-wider text-purple-700">{{ report.program_title }} · {{ report.class_name }}</p>
        <h1 class="text-2xl font-heading font-bold text-slate-900">{{ report.learner_name }} — {{ report.audience === 'parent' ? 'Parent report' : 'Teacher report' }}</h1>
        <p class="text-xs text-slate-500 flex flex-wrap items-center gap-2">
          <span>Version {{ report.version }} · {{ fmt(report.period_start) }} – {{ fmt(report.period_end) }}<template v-if="report.submitted_by"> · submitted by {{ report.submitted_by }}</template></span>
          <ReportStatusBadge :status="report.status" />
        </p>
        <p class="text-xs text-slate-500 mt-1">
          Built from {{ report.sources.attendance_sessions }} sessions, {{ report.sources.observations }} observations and {{ report.sources.assessments }} project assessments.
        </p>
      </div>

      <ReportSections v-model="bodies" :sections="report.sections" :editable="false" />

      <section v-if="report.status === 'submitted'" class="bg-white rounded-2xl border border-slate-200 p-5 space-y-3" data-testid="review-panel">
        <h2 class="text-base font-heading font-semibold text-slate-900">Decision</h2>
        <label class="block space-y-1">
          <span class="text-xs font-semibold text-slate-700">Note to the teacher <span class="font-normal text-slate-400">(required to return)</span></span>
          <textarea v-model="note" rows="2" maxlength="1000" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" data-testid="review-note" />
        </label>
        <div class="flex flex-wrap justify-end gap-2">
          <UButton color="neutral" variant="outline" class="rounded-lg bg-white" :loading="busy" :disabled="note.trim().length < 5" data-testid="return-report" @click="review('return')">
            Return to teacher
          </UButton>
          <UButton v-if="!confirmRelease" class="bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg" :disabled="busy" data-testid="release-report" @click="confirmRelease = true">
            Release
          </UButton>
          <UButton v-else class="bg-emerald-700 hover:bg-emerald-800 text-white rounded-lg" :loading="busy" data-testid="confirm-release" @click="review('release')">
            Confirm release — this cannot be changed
          </UButton>
        </div>
      </section>
      <p v-else-if="report.status === 'released'" class="text-xs text-emerald-700">Released {{ report.released_at ? fmt(report.released_at) : '' }}. This version will not change.</p>
      <p v-else-if="report.status === 'returned'" class="text-xs text-amber-700">Returned to the teacher: {{ report.review_note }}</p>
    </template>
  </div>
</template>
