<!--
  Reports review queue — /admin/reports

  Reports teachers have submitted, waiting for release or return. Released reports never change;
  a later report is a new version. Other tabs show returned and released reports.
-->
<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'
import ReportStatusBadge from '~/features/reports/components/ReportStatusBadge.vue'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

type Summary = components['schemas']['ReportSummaryResponse']
type Status = Summary['status']

const { $api } = useNuxtApp()
const tab = ref<Status>('submitted')
const items = ref<Summary[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

const TABS: [Status, string][] = [
  ['submitted', 'Waiting for review'],
  ['returned', 'Returned'],
  ['released', 'Released'],
]

async function load() {
  loading.value = true
  error.value = null
  try {
    items.value = (await $api<components['schemas']['ReportSummaryListResponse']>('/api/v1/admin/reports', {
      method: 'GET',
      query: { status_filter: tab.value },
    })).items
  } catch (err: unknown) {
    error.value = (err as { data?: { detail?: string } })?.data?.detail || 'Failed to load reports.'
  } finally {
    loading.value = false
  }
}

watch(tab, load)
onMounted(load)
useHead({ title: 'Reports — Jjenga Code Admin' })
</script>

<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-2xl font-heading font-bold text-slate-900">Reports</h1>
      <p class="text-sm text-slate-500">Teacher-reviewed reports waiting for release. Read each one, then release it or return it with a note.</p>
    </div>
    <div class="flex flex-wrap gap-1">
      <button
        v-for="[value, label] in TABS"
        :key="value"
        type="button"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold border"
        :class="tab === value ? 'bg-slate-800 text-white border-slate-800' : 'bg-white text-slate-600 border-slate-200'"
        @click="tab = value"
      >
        {{ label }}
      </button>
    </div>
    <p v-if="error" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">{{ error }}</p>
    <p v-else-if="loading" class="text-sm text-slate-400">Loading…</p>
    <p v-else-if="!items.length" class="bg-white rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">Nothing here.</p>
    <div v-else class="bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100" data-testid="admin-report-queue">
      <NuxtLink v-for="r in items" :key="r.id" :to="`/admin/reports/${r.id}`" class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-4 hover:bg-slate-50">
        <div>
          <p class="text-sm font-semibold text-slate-900">{{ r.learner_name }} — {{ r.audience === 'parent' ? 'Parent report' : 'Teacher report' }} v{{ r.version }}</p>
          <p class="text-xs text-slate-500">{{ r.program_title }} · {{ r.class_name }}<template v-if="r.submitted_by"> · submitted by {{ r.submitted_by }}</template></p>
        </div>
        <ReportStatusBadge :status="r.status" />
      </NuxtLink>
    </div>
  </div>
</template>
