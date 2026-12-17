<!--
  Administrator Program Catalogue Screen — /admin/programs

  Responsibilities:
  1. Authoritative catalogue of all learning programs, pathways, and cohorts.
  2. URL-persisted search, pathway, and status filters.
  3. Displays enrollment metrics: applications count, enrolled learner count, capacity, and application window.
  4. Scoped to administrator assignments (program-scoped admins see their assigned programs).
  5. Links each program to its classes and enrolment screen.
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

type ProgramSummary = components['schemas']['AdminProgramSummaryResponse']
type ProgramListResponse = components['schemas']['PaginatedProgramListResponse']

const programs = ref<ProgramSummary[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const total = ref(0)
const totalPages = ref(1)

// Query parameters from URL
const search = ref(String(route.query.search || ''))
const pathwayFilter = ref(String(route.query.pathway || 'all'))
const statusFilter = ref(String(route.query.status || 'all'))
const page = ref(Number(route.query.page) || 1)
const pageSize = ref(Number(route.query.page_size) || 20)

async function fetchPrograms() {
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
    if (pathwayFilter.value && pathwayFilter.value !== 'all') {
      params.pathway = pathwayFilter.value
    }
    if (statusFilter.value && statusFilter.value !== 'all') {
      params.status = statusFilter.value
    }

    const data = await $api<ProgramListResponse>('/api/v1/admin/programs', {
      method: 'GET',
      params,
    })

    programs.value = data.items
    total.value = data.total
    totalPages.value = data.total_pages || 1
  } catch (err: unknown) {
    error.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to load programs catalogue.'
  } finally {
    loading.value = false
  }
}

function updateQuery() {
  router.replace({
    query: {
      ...(search.value ? { search: search.value } : {}),
      ...(pathwayFilter.value !== 'all' ? { pathway: pathwayFilter.value } : {}),
      ...(statusFilter.value !== 'all' ? { status: statusFilter.value } : {}),
      ...(page.value > 1 ? { page: page.value } : {}),
      ...(pageSize.value !== 20 ? { page_size: pageSize.value } : {}),
    },
  })
}

watch([search, pathwayFilter, statusFilter], () => {
  page.value = 1
  updateQuery()
  fetchPrograms()
})

function changePage(newPage: number) {
  if (newPage < 1 || newPage > totalPages.value) return
  page.value = newPage
  updateQuery()
  fetchPrograms()
}

onMounted(async () => {
  await fetchPrograms()
})

useHead({
  title: 'Program Catalogue — Jjenga Code Admin',
})

function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

function formatPathway(p: string): string {
  switch (p) {
    case 'school_term': return 'School Term'
    case 'saturday_club': return 'Saturday Club'
    case 'holiday': return 'Holiday Camp'
    default: return p.replace('_', ' ')
  }
}
</script>

<template>
  <AdminPageShell dense>
    <AdminPageHeader
      title="Program Catalogue"
      description="School-term, Saturday club, and holiday pathways share one learner history. Availability and ages come from published records only."
    >
      <template #actions>
        <UButton
          size="sm"
          color="neutral"
          variant="outline"
          icon="i-lucide-refresh-cw"
          :loading="loading"
          class="rounded-lg bg-white"
          @click="fetchPrograms"
        >
          Refresh
        </UButton>
      </template>
    </AdminPageHeader>

    <!-- Filter & Search Toolbar -->
    <div class="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-xs flex flex-col md:flex-row gap-3 items-center justify-between">
      <div class="flex flex-col sm:flex-row items-center gap-3 w-full md:w-auto">
        <!-- Search bar -->
        <div class="relative w-full sm:w-80">
          <UIcon name="i-lucide-search" class="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            v-model="search"
            type="search"
            placeholder="Search programs by title or description…"
            class="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200 text-xs focus:ring-2 focus:ring-purple-500 focus:border-transparent outline-none transition"
          >
        </div>

        <!-- Pathway filter -->
        <div class="w-full sm:w-auto">
          <select
            v-model="pathwayFilter"
            class="w-full sm:w-auto px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white text-slate-700 font-medium focus:ring-2 focus:ring-purple-500 outline-none"
          >
            <option value="all">All Pathways</option>
            <option value="school_term">School Term</option>
            <option value="saturday_club">Saturday Club</option>
            <option value="holiday">Holiday Camp</option>
          </select>
        </div>

        <!-- Status filter -->
        <div class="w-full sm:w-auto">
          <select
            v-model="statusFilter"
            class="w-full sm:w-auto px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white text-slate-700 font-medium focus:ring-2 focus:ring-purple-500 outline-none"
          >
            <option value="all">All Statuses</option>
            <option value="published">Published</option>
            <option value="draft">Draft</option>
            <option value="archived">Archived</option>
          </select>
        </div>
      </div>

      <!-- Count -->
      <div class="text-xs text-slate-500 w-full md:w-auto text-right">
        Showing <span class="font-semibold text-slate-900">{{ programs.length }}</span> of <span class="font-semibold text-slate-900">{{ total }}</span> programs
      </div>
    </div>

    <!-- Error Alert -->
    <div v-if="error" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm">
      {{ error }}
    </div>

    <!-- Programs Grid / Cards -->
    <div v-if="loading && programs.length === 0" class="bg-white rounded-2xl border border-slate-200/80 p-12 text-center text-slate-400 text-xs">
      Loading program catalogue…
    </div>

    <div v-else-if="programs.length === 0" class="bg-white rounded-2xl border border-slate-200/80 p-12 text-center text-slate-400 text-xs">
      No learning programs match your selected criteria.
    </div>

    <div v-else class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
      <div
        v-for="prog in programs"
        :key="prog.id"
        class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs flex flex-col justify-between hover:border-purple-200 hover:shadow-md transition space-y-4"
      >
        <div class="space-y-3">
          <div class="flex items-start justify-between gap-2">
            <span
              class="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider"
              :class="{
                'bg-purple-50 text-purple-700 border border-purple-200': prog.pathway === 'school_term',
                'bg-indigo-50 text-indigo-700 border border-indigo-200': prog.pathway === 'saturday_club',
                'bg-amber-50 text-amber-700 border border-amber-200': prog.pathway === 'holiday',
              }"
            >
              {{ formatPathway(prog.pathway) }}
            </span>
            <span
              class="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium"
              :class="{
                'bg-emerald-50 text-emerald-700 border border-emerald-200': prog.status === 'published',
                'bg-slate-100 text-slate-600 border border-slate-200': prog.status === 'draft',
                'bg-rose-50 text-rose-700 border border-rose-200': prog.status === 'archived',
              }"
            >
              {{ prog.status }}
            </span>
          </div>

          <div>
            <h3 class="font-heading font-bold text-slate-900 text-base leading-snug">
              {{ prog.title }}
            </h3>
            <p class="text-xs text-slate-500 mt-1 font-mono">
              /programs/{{ prog.slug }}
            </p>
          </div>

          <div class="grid grid-cols-2 gap-2 text-[11px] pt-1">
            <div class="p-2.5 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block text-[10px]">Age Range</span>
              <span class="font-semibold text-slate-800">
                {{ prog.min_age_years || '—' }} – {{ prog.max_age_years || '—' }} yrs
              </span>
            </div>
            <div class="p-2.5 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block text-[10px]">Capacity</span>
              <span class="font-semibold text-slate-800">
                {{ prog.capacity ? `${prog.capacity} seats` : 'Unlimited' }}
              </span>
            </div>
          </div>
        </div>

        <div class="pt-3 border-t border-slate-100 space-y-3">
          <div class="flex items-center justify-between text-xs">
            <span class="text-slate-500">Applications: <strong class="text-slate-900 font-semibold">{{ prog.applications_count }}</strong></span>
            <span class="text-slate-500">Approved applications: <strong class="text-purple-700 font-semibold">{{ prog.enrolments_count }}</strong></span>
          </div>

          <div class="flex items-center justify-between text-[11px] text-slate-400">
            <span>Window: {{ formatDate(prog.applications_open_at) }} – {{ formatDate(prog.applications_close_at) }}</span>
            <span
              class="inline-flex items-center gap-1 font-semibold"
              :class="prog.applications_enabled ? 'text-emerald-600' : 'text-slate-400'"
            >
              <UIcon :name="prog.applications_enabled ? 'i-lucide-check' : 'i-lucide-x'" class="w-3.5 h-3.5" />
              {{ prog.applications_enabled ? 'Open' : 'Closed' }}
            </span>
          </div>

          <NuxtLink
            :to="`/admin/programs/${prog.id}/classes`"
            class="flex items-center justify-between text-xs font-semibold text-purple-600 hover:text-purple-700"
          >
            <span>Classes &amp; enrolment</span>
            <UIcon name="i-lucide-arrow-right" class="w-4 h-4" />
          </NuxtLink>
          <div class="flex items-center gap-4 text-xs font-semibold">
            <NuxtLink :to="`/admin/programs/${prog.id}/skills`" class="text-purple-600 hover:text-purple-700">Skills</NuxtLink>
            <NuxtLink :to="`/admin/programs/${prog.id}/meeting`" class="text-purple-600 hover:text-purple-700">Meeting view</NuxtLink>
          </div>
        </div>
      </div>
    </div>

    <!-- Pagination Footer -->
    <div v-if="totalPages > 1" class="bg-white rounded-2xl border border-slate-200/80 p-4 flex items-center justify-between text-xs">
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
  </AdminPageShell>
</template>
