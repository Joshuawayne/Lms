<!--
  Learners Directory Screen — /admin/learners

  Responsibilities:
  1. Authoritative paginated list of learner profiles from GET /api/v1/admin/learners.
  2. URL-persisted search and filtering (search, has_account, page, page_size).
  3. Create learner profile modal with client-generated idempotency key and safe retry.
  4. Quick links to learner detail, guardian authority links, and consent records.
-->
<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({
  title: 'Learners Directory — Jjenga Code Admin',
})

const { $api } = useNuxtApp()
const route = useRoute()
const router = useRouter()

type LearnerSummary = components['schemas']['LearnerProfileResponse']
type PaginatedLearners = components['schemas']['PaginatedLearnerListResponse']
type GenderType = components['schemas']['LearnerGender']

// URL-persisted filter state
const search = ref(typeof route.query.search === 'string' ? route.query.search : '')
const accountFilter = ref<string>(typeof route.query.has_account === 'string' ? route.query.has_account : 'all')
const page = ref(Number(route.query.page) || 1)
const pageSize = ref(Number(route.query.page_size) || 20)

const learners = ref<LearnerSummary[]>([])
const total = ref(0)
const totalPages = ref(1)
const loading = ref(true)
const fetchError = ref<string | null>(null)

// Create modal state
const createModalOpen = ref(false)
const createSubmitting = ref(false)
const createError = ref<string | null>(null)
const currentIdempotencyKey = ref<string>(crypto.randomUUID())

const createForm = ref({
  first_name: '',
  last_name: '',
  preferred_name: '',
  date_of_birth: '',
  gender: '' as GenderType | '',
  emergency_contact_notes: '',
  support_needs_notes: '',
})

function syncQueryToUrl() {
  const query: Record<string, string> = {}
  if (search.value.trim()) query.search = search.value.trim()
  if (accountFilter.value !== 'all') query.has_account = accountFilter.value
  if (page.value > 1) query.page = String(page.value)
  if (pageSize.value !== 20) query.page_size = String(pageSize.value)

  router.replace({ query })
}

async function fetchLearners() {
  loading.value = true
  fetchError.value = null
  try {
    const params = new URLSearchParams()
    if (search.value.trim()) params.append('search', search.value.trim())
    if (accountFilter.value === 'true') params.append('has_account', 'true')
    if (accountFilter.value === 'false') params.append('has_account', 'false')
    params.append('page', String(page.value))
    params.append('page_size', String(pageSize.value))

    const data = await $api<PaginatedLearners>(`/api/v1/admin/learners?${params.toString()}`, {
      method: 'GET',
    })
    learners.value = data.items
    total.value = data.total
    totalPages.value = data.total_pages
  } catch (err: unknown) {
    fetchError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to load learners directory.'
  } finally {
    loading.value = false
  }
}

watch([search, accountFilter, pageSize], () => {
  page.value = 1
  syncQueryToUrl()
  fetchLearners()
})

watch(page, () => {
  syncQueryToUrl()
  fetchLearners()
})

onMounted(() => {
  fetchLearners()
})

function openCreateModal() {
  currentIdempotencyKey.value = crypto.randomUUID()
  createForm.value = {
    first_name: '',
    last_name: '',
    preferred_name: '',
    date_of_birth: '',
    gender: '',
    emergency_contact_notes: '',
    support_needs_notes: '',
  }
  createError.value = null
  createModalOpen.value = true
}

async function handleCreateLearner() {
  createSubmitting.value = true
  createError.value = null
  try {
    const payload = {
      first_name: createForm.value.first_name.trim(),
      last_name: createForm.value.last_name.trim(),
      preferred_name: createForm.value.preferred_name.trim() || null,
      date_of_birth: createForm.value.date_of_birth || null,
      gender: createForm.value.gender ? (createForm.value.gender as GenderType) : null,
      emergency_contact_notes: createForm.value.emergency_contact_notes.trim() || null,
      support_needs_notes: createForm.value.support_needs_notes.trim() || null,
      idempotency_key: currentIdempotencyKey.value,
    }

    const created = await $api<LearnerSummary>('/api/v1/admin/learners', {
      method: 'POST',
      body: payload,
    })

    createModalOpen.value = false
    await fetchLearners()
    await router.push(`/admin/learners/${created.id}`)
  } catch (err: unknown) {
    createError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to create learner profile.'
  } finally {
    createSubmitting.value = false
  }
}

function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}
</script>

<template>
  <div class="space-y-6 max-w-7xl mx-auto">
    <!-- Page Header -->
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-heading font-bold text-slate-900 tracking-tight">
          Learner Profiles
        </h1>
        <p class="text-xs text-slate-500 mt-1">
          Registered children and adult learners, guardian authority, emergency facts, and consent audit trails.
        </p>
      </div>
      <UButton
        color="primary"
        icon="i-lucide-plus"
        class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg shadow-sm"
        @click="openCreateModal"
      >
        Register Learner
      </UButton>
    </div>

    <!-- Filter Bar -->
    <div class="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-xs space-y-3">
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        <!-- Search Input -->
        <div class="sm:col-span-2">
          <label class="block text-xs font-semibold text-slate-600 mb-1">Search</label>
          <div class="relative">
            <UIcon name="i-lucide-search" class="absolute left-3 top-2.5 w-4 h-4 text-slate-400" />
            <input
              v-model="search"
              type="text"
              placeholder="Search by learner name or preferred name…"
              class="w-full pl-9 pr-3 py-2 text-xs rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
            >
          </div>
        </div>

        <!-- Account Attachment Filter -->
        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1">Account Standing</label>
          <select
            v-model="accountFilter"
            class="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
          >
            <option value="all">All learners</option>
            <option value="true">Attached Account</option>
            <option value="false">No Account Attached</option>
          </select>
        </div>
      </div>
    </div>

    <!-- Error state -->
    <div v-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm">
      {{ fetchError }}
    </div>

    <!-- Learners Directory Table -->
    <div class="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
      <div v-if="loading" class="p-8 text-center text-slate-400 text-xs">
        Loading learners directory…
      </div>

      <div v-else-if="learners.length === 0" class="p-12 text-center text-slate-500 text-xs space-y-2">
        <UIcon name="i-lucide-graduation-cap" class="w-8 h-8 text-slate-300 mx-auto" />
        <p class="font-medium text-slate-700">No learner profiles found.</p>
        <p class="text-slate-400">Try adjusting your search criteria or register a new learner.</p>
      </div>

      <div v-else class="overflow-x-auto">
        <table class="w-full text-left text-xs text-slate-600">
          <thead class="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider font-semibold border-b border-slate-200">
            <tr>
              <th class="py-3 px-4">Learner Name</th>
              <th class="py-3 px-4">Preferred Name</th>
              <th class="py-3 px-4">Date of Birth</th>
              <th class="py-3 px-4">Gender</th>
              <th class="py-3 px-4">LMS Account</th>
              <th class="py-3 px-4">Registered</th>
              <th class="py-3 px-4 text-right">Action</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr
              v-for="l in learners"
              :key="l.id"
              class="hover:bg-slate-50/80 transition-colors"
            >
              <td class="py-3.5 px-4 font-medium text-slate-900">
                <NuxtLink :to="`/admin/learners/${l.id}`" class="hover:text-purple-600">
                  {{ l.first_name }} {{ l.last_name }}
                </NuxtLink>
              </td>
              <td class="py-3.5 px-4 text-slate-600">
                {{ l.preferred_name || '—' }}
              </td>
              <td class="py-3.5 px-4 text-slate-600">
                {{ l.date_of_birth ? formatDate(l.date_of_birth) : 'Uncollected' }}
              </td>
              <td class="py-3.5 px-4 capitalize text-slate-500">
                {{ l.gender ? l.gender.replace('_', ' ') : '—' }}
              </td>
              <td class="py-3.5 px-4">
                <span
                  class="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium"
                  :class="l.account_id
                    ? 'bg-purple-50 text-purple-700 border border-purple-200'
                    : 'bg-slate-100 text-slate-600 border border-slate-200'"
                >
                  <UIcon :name="l.account_id ? 'i-lucide-link' : 'i-lucide-unlink'" class="w-3 h-3" />
                  {{ l.account_id ? 'Attached' : 'Unattached' }}
                </span>
              </td>
              <td class="py-3.5 px-4 text-slate-500 whitespace-nowrap">
                {{ formatDate(l.created_at) }}
              </td>
              <td class="py-3.5 px-4 text-right">
                <NuxtLink :to="`/admin/learners/${l.id}`">
                  <UButton size="xs" color="neutral" variant="outline" class="rounded-lg text-slate-700 bg-white">
                    View
                  </UButton>
                </NuxtLink>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Pagination bar -->
      <div class="px-4 py-3 border-t border-slate-200 flex items-center justify-between text-xs text-slate-500">
        <div>
          Showing {{ learners.length }} of {{ total }} learners (Page {{ page }} of {{ totalPages || 1 }})
        </div>
        <div class="flex items-center gap-2">
          <UButton
            size="xs"
            color="neutral"
            variant="outline"
            :disabled="page <= 1"
            class="rounded-lg bg-white"
            @click="page--"
          >
            Previous
          </UButton>
          <UButton
            size="xs"
            color="neutral"
            variant="outline"
            :disabled="page >= totalPages"
            class="rounded-lg bg-white"
            @click="page++"
          >
            Next
          </UButton>
        </div>
      </div>
    </div>

    <!-- ── Create Learner Modal ──────────────────────────────────────────── -->
    <div
      v-if="createModalOpen"
      class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm"
    >
      <div
        class="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl border border-slate-200 space-y-4 max-h-[90vh] overflow-y-auto"
        role="dialog"
        aria-modal="true"
        aria-labelledby="create-learner-title"
      >
        <div class="flex items-center justify-between pb-3 border-b border-slate-100">
          <div>
            <h2 id="create-learner-title" class="text-base font-heading font-semibold text-slate-900">
              Register New Learner
            </h2>
            <p class="text-xs text-slate-500">Creates permanent learner identity with idempotent mutation key.</p>
          </div>
          <button
            type="button"
            class="text-slate-400 hover:text-slate-600 p-1 rounded-lg"
            @click="createModalOpen = false"
          >
            <UIcon name="i-lucide-x" class="w-5 h-5" />
          </button>
        </div>

        <div v-if="createError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs">
          {{ createError }}
        </div>

        <form class="space-y-4 text-xs" @submit.prevent="handleCreateLearner">
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold text-slate-700 mb-1">First Name *</label>
              <input
                v-model="createForm.first_name"
                type="text"
                required
                class="w-full px-3 py-2 rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
              >
            </div>
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Last Name *</label>
              <input
                v-model="createForm.last_name"
                type="text"
                required
                class="w-full px-3 py-2 rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
              >
            </div>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Preferred Name</label>
              <input
                v-model="createForm.preferred_name"
                type="text"
                placeholder="Nickname or alias"
                class="w-full px-3 py-2 rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
              >
            </div>
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Date of Birth</label>
              <input
                v-model="createForm.date_of_birth"
                type="date"
                class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
              >
            </div>
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Gender</label>
            <select
              v-model="createForm.gender"
              class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
            >
              <option value="">Prefer not to disclose / Unspecified</option>
              <option value="male">Male</option>
              <option value="female">Female</option>
              <option value="non_binary">Non-binary</option>
              <option value="prefer_not_to_say">Prefer not to say</option>
            </select>
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Emergency Contact Information</label>
            <textarea
              v-model="createForm.emergency_contact_notes"
              rows="2"
              placeholder="Emergency numbers, authorized pickup details…"
              class="w-full px-3 py-2 rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
            />
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Support Needs & Accommodations</label>
            <textarea
              v-model="createForm.support_needs_notes"
              rows="2"
              placeholder="Allergies, neurodivergent accommodations, dietary notes…"
              class="w-full px-3 py-2 rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
            />
          </div>

          <div class="pt-3 border-t border-slate-100 flex items-center justify-between">
            <span class="text-[11px] text-slate-400 font-mono">
              Key: {{ currentIdempotencyKey.slice(0, 8) }}…
            </span>
            <div class="flex items-center gap-2">
              <UButton
                type="button"
                color="neutral"
                variant="ghost"
                @click="createModalOpen = false"
              >
                Cancel
              </UButton>
              <UButton
                type="submit"
                color="primary"
                :loading="createSubmitting"
                class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg px-4"
              >
                Create Profile
              </UButton>
            </div>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
