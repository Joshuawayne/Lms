<!--
  Administrator Application Inbox Screen — /admin/applications

  Responsibilities:
  1. Authoritative inbox of enrolment applications submitted through the public portal.
  2. URL-persisted search and status filters (submitted, under_review, admitted, waitlisted, rejected).
  3. Clear visibility into profile matching status (unmatched vs linked to guardian/learner).
  4. Bounded pagination (max 100 per page) with responsive tables and keyboard accessibility.
-->
<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

const route = useRoute()
const router = useRouter()
const { $api } = useNuxtApp()

type ApplicationSummary = components['schemas']['AdminApplicationSummaryResponse']
type ApplicationListResponse = components['schemas']['PaginatedApplicationListResponse']

const applications = ref<ApplicationSummary[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const total = ref(0)
const totalPages = ref(1)

// Query parameters from URL
const search = ref(String(route.query.search || ''))
const statusFilter = ref(String(route.query.status || 'all'))
const page = ref(Number(route.query.page) || 1)
const pageSize = ref(Number(route.query.page_size) || 20)

async function fetchApplications() {
  loading.value = true
  error.value = null
  try {
    const params: Record<string, string | number> = {
      page: page.value,
      page_size: pageSize.value,
    }
    if (search.value.trim()) {
      params.search = search.value.trim()
    }
    if (statusFilter.value && statusFilter.value !== 'all') {
      params.status = statusFilter.value
    }

    const data = await $api<ApplicationListResponse>('/api/v1/admin/applications', {
      method: 'GET',
      params,
    })

    applications.value = data.items
    total.value = data.total
    totalPages.value = data.total_pages || 1
  } catch (err: unknown) {
    error.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to load enrolment applications.'
  } finally {
    loading.value = false
  }
}

function updateQuery() {
  router.replace({
    query: {
      ...(search.value ? { search: search.value } : {}),
      ...(statusFilter.value !== 'all' ? { status: statusFilter.value } : {}),
      ...(page.value > 1 ? { page: page.value } : {}),
      ...(pageSize.value !== 20 ? { page_size: pageSize.value } : {}),
    },
  })
}

watch([search, statusFilter], () => {
  page.value = 1
  updateQuery()
  fetchApplications()
})

function changePage(newPage: number) {
  if (newPage < 1 || newPage > totalPages.value) return
  page.value = newPage
  updateQuery()
  fetchApplications()
}

onMounted(async () => {
  await fetchApplications()
})

useHead({
  title: 'Enrolment Applications Inbox — Jjenga Code Admin',
})

function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}
</script>

<template>
  <div class="space-y-6">
    <!-- Header banner -->
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-heading font-bold text-slate-900 tracking-tight">
          Application Inbox
        </h1>
        <p class="text-sm text-slate-500 mt-1">
          Review candidate admissions, examine submitted declarations, and match to family records.
        </p>
      </div>

      <div class="flex items-center gap-2">
        <UButton
          size="sm"
          color="neutral"
          variant="outline"
          icon="i-lucide-refresh-cw"
          :loading="loading"
          class="rounded-lg bg-white"
          @click="fetchApplications"
        >
          Refresh
        </UButton>
      </div>
    </div>

    <!-- Filter & Search Toolbar -->
    <div class="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-xs flex flex-col md:flex-row gap-3 items-center justify-between">
      <div class="flex flex-col sm:flex-row items-center gap-3 w-full md:w-auto">
        <!-- Search bar -->
        <div class="relative w-full sm:w-80">
          <UIcon name="i-lucide-search" class="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            v-model="search"
            type="search"
            placeholder="Search by reference, learner, guardian…"
            class="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200 text-xs focus:ring-2 focus:ring-purple-500 focus:border-transparent outline-none transition"
          >
        </div>

        <!-- Status filter -->
        <div class="w-full sm:w-auto">
          <select
            v-model="statusFilter"
            class="w-full sm:w-auto px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white text-slate-700 font-medium focus:ring-2 focus:ring-purple-500 outline-none"
          >
            <option value="all">All Application Statuses</option>
            <option value="submitted">Submitted</option>
            <option value="under_review">Under Review</option>
            <option value="admitted">Admitted</option>
            <option value="waitlisted">Waitlisted</option>
            <option value="rejected">Rejected</option>
          </select>
        </div>
      </div>

      <!-- Pagination count -->
      <div class="text-xs text-slate-500 w-full md:w-auto text-right">
        Showing <span class="font-semibold text-slate-900">{{ applications.length }}</span> of <span class="font-semibold text-slate-900">{{ total }}</span> applications
      </div>
    </div>

    <!-- Error Alert -->
    <div v-if="error" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm">
      {{ error }}
    </div>

    <!-- Applications Table -->
    <div class="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs text-slate-600">
          <thead class="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider font-semibold border-b border-slate-200">
            <tr>
              <th class="py-3 px-4">Reference</th>
              <th class="py-3 px-4">Program</th>
              <th class="py-3 px-4">Learner</th>
              <th class="py-3 px-4">Guardian Contact</th>
              <th class="py-3 px-4">Status</th>
              <th class="py-3 px-4">Profile Match</th>
              <th class="py-3 px-4">Submitted</th>
              <th class="py-3 px-4 text-right">Review</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-if="loading && applications.length === 0">
              <td colspan="8" class="py-12 text-center text-slate-400">
                Loading enrolment applications…
              </td>
            </tr>
            <tr v-else-if="applications.length === 0">
              <td colspan="8" class="py-12 text-center text-slate-400">
                No enrolment applications match your current filters.
              </td>
            </tr>
            <tr v-for="app in applications" :key="app.id" class="hover:bg-slate-50/80 transition-colors">
              <td class="py-3.5 px-4 font-mono font-bold text-slate-900 text-[11px]">
                <NuxtLink :to="`/admin/applications/${app.id}`" class="text-purple-600 hover:text-purple-700 underline underline-offset-2">
                  {{ app.reference }}
                </NuxtLink>
              </td>
              <td class="py-3.5 px-4 font-medium text-slate-900 max-w-[180px] truncate">
                {{ app.program_title }}
              </td>
              <td class="py-3.5 px-4">
                <div class="font-semibold text-slate-900">{{ app.learner_name }}</div>
                <div class="text-[11px] text-slate-400">{{ app.learner_age_years }} years old</div>
              </td>
              <td class="py-3.5 px-4">
                <div class="font-medium text-slate-900">{{ app.guardian_name }}</div>
                <div class="text-[11px] text-slate-500">{{ app.guardian_email }}</div>
              </td>
              <td class="py-3.5 px-4">
                <span
                  class="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium"
                  :class="{
                    'bg-indigo-50 text-indigo-700 border border-indigo-200': app.status === 'submitted',
                    'bg-amber-50 text-amber-700 border border-amber-200': app.status === 'under_review',
                    'bg-emerald-50 text-emerald-700 border border-emerald-200': app.status === 'admitted',
                    'bg-slate-100 text-slate-600 border border-slate-200': app.status === 'waitlisted',
                    'bg-rose-50 text-rose-700 border border-rose-200': app.status === 'rejected',
                  }"
                >
                  {{ app.status.replace('_', ' ') }}
                </span>
              </td>
              <td class="py-3.5 px-4">
                <span
                  v-if="app.matched_guardian_profile_id && app.matched_learner_profile_id"
                  class="inline-flex items-center gap-1 text-[11px] text-emerald-700 font-semibold"
                >
                  <UIcon name="i-lucide-check-circle" class="w-3.5 h-3.5 text-emerald-600" />
                  Matched
                </span>
                <span
                  v-else
                  class="inline-flex items-center gap-1 text-[11px] text-amber-600 font-medium"
                >
                  <UIcon name="i-lucide-clock" class="w-3.5 h-3.5 text-amber-500" />
                  Pending Match
                </span>
              </td>
              <td class="py-3.5 px-4 text-slate-500 text-[11px]">
                {{ formatDateTime(app.submitted_at) }}
              </td>
              <td class="py-3.5 px-4 text-right">
                <NuxtLink :to="`/admin/applications/${app.id}`">
                  <UButton size="xs" color="neutral" variant="ghost" class="text-purple-600 hover:text-purple-700 font-semibold">
                    Review →
                  </UButton>
                </NuxtLink>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Pagination Footer -->
      <div v-if="totalPages > 1" class="p-4 border-t border-slate-100 flex items-center justify-between text-xs">
        <span class="text-slate-500">
          Page <strong class="text-slate-900">{{ page }}</strong> of <strong class="text-slate-900">{{ totalPages }}</strong>
        </span>
        <div class="flex items-center gap-1">
          <UButton
            size="xs"
            color="neutral"
            variant="outline"
            :disabled="page <= 1"
            class="rounded-lg bg-white"
            @click="changePage(page - 1)"
          >
            Previous
          </UButton>
          <UButton
            size="xs"
            color="neutral"
            variant="outline"
            :disabled="page >= totalPages"
            class="rounded-lg bg-white"
            @click="changePage(page + 1)"
          >
            Next
          </UButton>
        </div>
      </div>
    </div>
  </div>
</template>
