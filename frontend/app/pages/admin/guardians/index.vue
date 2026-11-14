<!--
  Guardian Directory Screen — /admin/guardians

  Responsibilities:
  1. Authoritative paginated list of guardian profiles from GET /api/v1/admin/guardians.
  2. URL-persisted search and filtering (search, identity_verified, has_account, page, page_size).
  3. Create guardian profile modal with client-generated idempotency key and safe retry.
  4. Quick links to detail and relationship inspection.
-->
<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({
  title: 'Guardians Directory — Jjenga Code Admin',
})

const { $api } = useNuxtApp()
const route = useRoute()
const router = useRouter()

type GuardianSummary = components['schemas']['GuardianProfileResponse']
type PaginatedGuardians = components['schemas']['PaginatedGuardianListResponse']
type PreferredChannel = components['schemas']['PreferredContactChannel']

// URL-persisted filter state
const search = ref(typeof route.query.search === 'string' ? route.query.search : '')
const verifiedFilter = ref<string>(typeof route.query.identity_verified === 'string' ? route.query.identity_verified : 'all')
const accountFilter = ref<string>(typeof route.query.has_account === 'string' ? route.query.has_account : 'all')
const page = ref(Number(route.query.page) || 1)
const pageSize = ref(Number(route.query.page_size) || 20)

const guardians = ref<GuardianSummary[]>([])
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
  email: '',
  phone: '',
  alternative_phone: '',
  preferred_contact_channel: 'email' as PreferredChannel,
  identity_verified: false,
  notes: '',
})

function syncQueryToUrl() {
  const query: Record<string, string> = {}
  if (search.value.trim()) query.search = search.value.trim()
  if (verifiedFilter.value !== 'all') query.identity_verified = verifiedFilter.value
  if (accountFilter.value !== 'all') query.has_account = accountFilter.value
  if (page.value > 1) query.page = String(page.value)
  if (pageSize.value !== 20) query.page_size = String(pageSize.value)

  router.replace({ query })
}

async function fetchGuardians() {
  loading.value = true
  fetchError.value = null
  try {
    const params = new URLSearchParams()
    if (search.value.trim()) params.append('search', search.value.trim())
    if (verifiedFilter.value === 'true') params.append('identity_verified', 'true')
    if (verifiedFilter.value === 'false') params.append('identity_verified', 'false')
    if (accountFilter.value === 'true') params.append('has_account', 'true')
    if (accountFilter.value === 'false') params.append('has_account', 'false')
    params.append('page', String(page.value))
    params.append('page_size', String(pageSize.value))

    const data = await $api<PaginatedGuardians>(`/api/v1/admin/guardians?${params.toString()}`, {
      method: 'GET',
    })
    guardians.value = data.items
    total.value = data.total
    totalPages.value = data.total_pages
  } catch (err: unknown) {
    fetchError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to load guardians directory.'
  } finally {
    loading.value = false
  }
}

watch([search, verifiedFilter, accountFilter, pageSize], () => {
  page.value = 1
  syncQueryToUrl()
  fetchGuardians()
})

watch(page, () => {
  syncQueryToUrl()
  fetchGuardians()
})

onMounted(() => {
  fetchGuardians()
})

function openCreateModal() {
  currentIdempotencyKey.value = crypto.randomUUID()
  createForm.value = {
    first_name: '',
    last_name: '',
    email: '',
    phone: '',
    alternative_phone: '',
    preferred_contact_channel: 'email',
    identity_verified: false,
    notes: '',
  }
  createError.value = null
  createModalOpen.value = true
}

async function handleCreateGuardian() {
  createSubmitting.value = true
  createError.value = null
  try {
    const payload = {
      first_name: createForm.value.first_name.trim(),
      last_name: createForm.value.last_name.trim(),
      email: createForm.value.email.trim().toLowerCase(),
      phone: createForm.value.phone.trim() || null,
      alternative_phone: createForm.value.alternative_phone.trim() || null,
      preferred_contact_channel: createForm.value.preferred_contact_channel,
      identity_verified: createForm.value.identity_verified,
      notes: createForm.value.notes.trim() || null,
      idempotency_key: currentIdempotencyKey.value,
    }

    const created = await $api<GuardianSummary>('/api/v1/admin/guardians', {
      method: 'POST',
      body: payload,
    })

    createModalOpen.value = false
    await fetchGuardians()
    await router.push(`/admin/guardians/${created.id}`)
  } catch (err: unknown) {
    createError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to create guardian profile.'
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
          Guardian Profiles
        </h1>
        <p class="text-xs text-slate-500 mt-1">
          Permanent authoritative family records, verification standing, and linked learner authority.
        </p>
      </div>
      <UButton
        color="primary"
        icon="i-lucide-user-plus"
        class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg shadow-sm"
        @click="openCreateModal"
      >
        Register Guardian
      </UButton>
    </div>

    <!-- Filter Bar -->
    <div class="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-xs space-y-3">
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <!-- Search Input -->
        <div class="sm:col-span-2">
          <label class="block text-xs font-semibold text-slate-600 mb-1">Search</label>
          <div class="relative">
            <UIcon name="i-lucide-search" class="absolute left-3 top-2.5 w-4 h-4 text-slate-400" />
            <input
              v-model="search"
              type="text"
              placeholder="Search by name, email or phone…"
              class="w-full pl-9 pr-3 py-2 text-xs rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
            >
          </div>
        </div>

        <!-- Verification Filter -->
        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1">ID Verification</label>
          <select
            v-model="verifiedFilter"
            class="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
          >
            <option value="all">All statuses</option>
            <option value="true">Identity Verified</option>
            <option value="false">Unverified</option>
          </select>
        </div>

        <!-- Account Attachment Filter -->
        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1">Account Standing</label>
          <select
            v-model="accountFilter"
            class="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
          >
            <option value="all">All accounts</option>
            <option value="true">Attached Account</option>
            <option value="false">No Account Attached</option>
          </select>
        </div>
      </div>
    </div>

    <!-- Error state -->
    <div
      v-if="fetchError"
      class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm"
    >
      {{ fetchError }}
    </div>

    <!-- Guardians Directory Table -->
    <div class="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
      <div v-if="loading" class="p-8 text-center text-slate-400 text-xs">
        Loading guardians directory…
      </div>

      <div v-else-if="guardians.length === 0" class="p-12 text-center text-slate-500 text-xs space-y-2">
        <UIcon name="i-lucide-users" class="w-8 h-8 text-slate-300 mx-auto" />
        <p class="font-medium text-slate-700">No guardian profiles found.</p>
        <p class="text-slate-400">Try adjusting your filters or register a new guardian.</p>
      </div>

      <div v-else class="overflow-x-auto">
        <table class="w-full text-left text-xs text-slate-600">
          <thead class="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider font-semibold border-b border-slate-200">
            <tr>
              <th class="py-3 px-4">Guardian Name</th>
              <th class="py-3 px-4">Contact Info</th>
              <th class="py-3 px-4">Channel</th>
              <th class="py-3 px-4">Identity Status</th>
              <th class="py-3 px-4">LMS Account</th>
              <th class="py-3 px-4">Registered</th>
              <th class="py-3 px-4 text-right">Action</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr
              v-for="g in guardians"
              :key="g.id"
              class="hover:bg-slate-50/80 transition-colors"
            >
              <td class="py-3.5 px-4 font-medium text-slate-900">
                <NuxtLink :to="`/admin/guardians/${g.id}`" class="hover:text-purple-600">
                  {{ g.first_name }} {{ g.last_name }}
                </NuxtLink>
              </td>
              <td class="py-3.5 px-4 space-y-0.5">
                <div class="text-slate-900">{{ g.email }}</div>
                <div v-if="g.phone" class="text-slate-400 font-mono text-[11px]">{{ g.phone }}</div>
              </td>
              <td class="py-3.5 px-4 uppercase text-[11px] font-semibold text-slate-500">
                {{ g.preferred_contact_channel }}
              </td>
              <td class="py-3.5 px-4">
                <span
                  class="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium"
                  :class="g.identity_verified
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : 'bg-slate-100 text-slate-600 border border-slate-200'"
                >
                  <UIcon :name="g.identity_verified ? 'i-lucide-check' : 'i-lucide-clock'" class="w-3 h-3" />
                  {{ g.identity_verified ? 'Verified' : 'Unverified' }}
                </span>
              </td>
              <td class="py-3.5 px-4">
                <span
                  class="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium"
                  :class="g.account_id
                    ? 'bg-purple-50 text-purple-700 border border-purple-200'
                    : 'bg-amber-50 text-amber-700 border border-amber-200'"
                >
                  <UIcon :name="g.account_id ? 'i-lucide-link' : 'i-lucide-unlink'" class="w-3 h-3" />
                  {{ g.account_id ? 'Attached' : 'Unattached' }}
                </span>
              </td>
              <td class="py-3.5 px-4 text-slate-500 whitespace-nowrap">
                {{ formatDate(g.created_at) }}
              </td>
              <td class="py-3.5 px-4 text-right">
                <NuxtLink :to="`/admin/guardians/${g.id}`">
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
          Showing {{ guardians.length }} of {{ total }} guardians (Page {{ page }} of {{ totalPages || 1 }})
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

    <!-- ── Create Guardian Modal ─────────────────────────────────────────── -->
    <div
      v-if="createModalOpen"
      class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm"
    >
      <div
        class="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl border border-slate-200 space-y-4 max-h-[90vh] overflow-y-auto"
        role="dialog"
        aria-modal="true"
        aria-labelledby="create-guardian-title"
      >
        <div class="flex items-center justify-between pb-3 border-b border-slate-100">
          <div>
            <h2 id="create-guardian-title" class="text-base font-heading font-semibold text-slate-900">
              Register New Guardian
            </h2>
            <p class="text-xs text-slate-500">Creates permanent guardian identity with idempotent mutation key.</p>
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

        <form class="space-y-4 text-xs" @submit.prevent="handleCreateGuardian">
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

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Authoritative Email *</label>
            <input
              v-model="createForm.email"
              type="email"
              required
              class="w-full px-3 py-2 rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
            >
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Primary Phone</label>
              <input
                v-model="createForm.phone"
                type="tel"
                placeholder="+254700000000"
                class="w-full px-3 py-2 rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
              >
            </div>
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Alternative Phone</label>
              <input
                v-model="createForm.alternative_phone"
                type="tel"
                class="w-full px-3 py-2 rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
              >
            </div>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Preferred Channel</label>
              <select
                v-model="createForm.preferred_contact_channel"
                class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-purple-600/30 focus:border-purple-600"
              >
                <option value="email">Email</option>
                <option value="sms">SMS</option>
                <option value="whatsapp">WhatsApp</option>
                <option value="phone_call">Phone Call</option>
              </select>
            </div>
            <div class="flex items-center pt-5">
              <label class="inline-flex items-center gap-2 cursor-pointer">
                <input
                  v-model="createForm.identity_verified"
                  type="checkbox"
                  class="rounded border-slate-300 text-purple-600 focus:ring-purple-500"
                >
                <span class="font-medium text-slate-700">Identity Verified</span>
              </label>
            </div>
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Administrative Notes</label>
            <textarea
              v-model="createForm.notes"
              rows="2"
              placeholder="Verification evidence summary or notes…"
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
