<!--
  Administrator Legal Compliance & Consent Audit Screen — /admin/consents

  Responsibilities:
  1. Authoritative compliance audit view of child-specific consents and legal document acceptances.
  2. Tabbed navigation between Guardian Consents and Institutional Document Acceptances.
  3. Strict immutable audit evidence display: SHA-256 digests, purpose codes, and withdrawal trails.
  4. URL-persisted pagination and status filters.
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

type GuardianConsent = components['schemas']['GuardianConsentResponse']
type DocumentAcceptance = components['schemas']['DocumentAcceptanceResponse']
type PaginatedConsents = components['schemas']['PaginatedConsentListResponse']
type PaginatedAcceptances = components['schemas']['PaginatedDocumentAcceptanceListResponse']

const activeTab = ref<'consents' | 'acceptances'>((route.query.tab as 'consents' | 'acceptances') || 'consents')

// Consents state
const consents = ref<GuardianConsent[]>([])
const consentsLoading = ref(false)
const consentsError = ref<string | null>(null)
const consentsTotal = ref(0)
const consentsPages = ref(1)
const consentPage = ref(Number(route.query.c_page) || 1)
const consentStatus = ref(String(route.query.c_status || 'all'))

// Acceptances state
const acceptances = ref<DocumentAcceptance[]>([])
const acceptancesLoading = ref(false)
const acceptancesError = ref<string | null>(null)
const acceptancesTotal = ref(0)
const acceptancesPages = ref(1)
const acceptancePage = ref(Number(route.query.a_page) || 1)

async function fetchConsents() {
  consentsLoading.value = true
  consentsError.value = null
  try {
    const params: Record<string, string | number> = {
      page: consentPage.value,
      page_size: 20,
    }
    if (consentStatus.value && consentStatus.value !== 'all') {
      params.status = consentStatus.value
    }
    const data = await $api<PaginatedConsents>('/api/v1/admin/consents', {
      method: 'GET',
      params,
    })
    consents.value = data.items
    consentsTotal.value = data.total
    consentsPages.value = data.total_pages || 1
  } catch (err: unknown) {
    consentsError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to load consents.'
  } finally {
    consentsLoading.value = false
  }
}

async function fetchAcceptances() {
  acceptancesLoading.value = true
  acceptancesError.value = null
  try {
    const data = await $api<PaginatedAcceptances>('/api/v1/admin/document-acceptances', {
      method: 'GET',
      params: {
        page: acceptancePage.value,
        page_size: 20,
      },
    })
    acceptances.value = data.items
    acceptancesTotal.value = data.total
    acceptancesPages.value = data.total_pages || 1
  } catch (err: unknown) {
    acceptancesError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to load document acceptances.'
  } finally {
    acceptancesLoading.value = false
  }
}

function updateQuery() {
  router.replace({
    query: {
      tab: activeTab.value,
      ...(consentPage.value > 1 ? { c_page: consentPage.value } : {}),
      ...(consentStatus.value !== 'all' ? { c_status: consentStatus.value } : {}),
      ...(acceptancePage.value > 1 ? { a_page: acceptancePage.value } : {}),
    },
  })
}

watch(activeTab, (tab) => {
  updateQuery()
  if (tab === 'consents' && consents.value.length === 0) {
    fetchConsents()
  } else if (tab === 'acceptances' && acceptances.value.length === 0) {
    fetchAcceptances()
  }
})

watch(consentStatus, () => {
  consentPage.value = 1
  updateQuery()
  fetchConsents()
})

onMounted(async () => {
  if (activeTab.value === 'consents') {
    await fetchConsents()
  } else {
    await fetchAcceptances()
  }
})

useHead({
  title: 'Consents & Legal Audit — Jjenga Code Admin',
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
          Consents & Legal Compliance
        </h1>
        <p class="text-sm text-slate-500 mt-1">
          Cryptographically grounded audit log of institutional agreements, data protection disclosures, and parental consents.
        </p>
      </div>

      <div class="flex items-center gap-2">
        <UButton
          size="sm"
          color="neutral"
          variant="outline"
          icon="i-lucide-refresh-cw"
          :loading="consentsLoading || acceptancesLoading"
          class="rounded-lg bg-white"
          @click="activeTab === 'consents' ? fetchConsents() : fetchAcceptances()"
        >
          Refresh
        </UButton>
      </div>
    </div>

    <!-- Navigation Tabs -->
    <div class="flex items-center gap-3 border-b border-slate-200 text-sm">
      <button
        type="button"
        class="pb-3 font-semibold transition border-b-2 flex items-center gap-2"
        :class="activeTab === 'consents'
          ? 'border-purple-600 text-purple-700'
          : 'border-transparent text-slate-500 hover:text-slate-800'"
        @click="activeTab = 'consents'"
      >
        <UIcon name="i-lucide-shield-check" class="w-4 h-4" />
        Guardian Consents ({{ consentsTotal }})
      </button>

      <button
        type="button"
        class="pb-3 font-semibold transition border-b-2 flex items-center gap-2"
        :class="activeTab === 'acceptances'
          ? 'border-purple-600 text-purple-700'
          : 'border-transparent text-slate-500 hover:text-slate-800'"
        @click="activeTab = 'acceptances'"
      >
        <UIcon name="i-lucide-file-text" class="w-4 h-4" />
        Legal Document Acceptances ({{ acceptancesTotal }})
      </button>
    </div>

    <!-- ── Tab 1: Guardian Consents ──────────────────────────────────────── -->
    <div v-if="activeTab === 'consents'" class="space-y-4">
      <!-- Toolbar -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-xs flex flex-col sm:flex-row gap-3 items-center justify-between">
        <div class="flex items-center gap-3 w-full sm:w-auto">
          <label class="text-xs font-semibold text-slate-500">Filter Status:</label>
          <select
            v-model="consentStatus"
            class="px-3 py-1.5 rounded-xl border border-slate-200 text-xs bg-white text-slate-700 font-medium focus:ring-2 focus:ring-purple-500 outline-none"
          >
            <option value="all">All Statuses</option>
            <option value="granted">Granted</option>
            <option value="denied">Denied</option>
            <option value="withdrawn">Withdrawn</option>
          </select>
        </div>

        <div class="text-xs text-slate-500">
          Showing <span class="font-semibold text-slate-900">{{ consents.length }}</span> of <span class="font-semibold text-slate-900">{{ consentsTotal }}</span> decisions
        </div>
      </div>

      <!-- Error alert -->
      <div v-if="consentsError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm">
        {{ consentsError }}
      </div>

      <!-- Table -->
      <div class="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs text-slate-600">
            <thead class="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider font-semibold border-b border-slate-200">
              <tr>
                <th class="py-3 px-4">Purpose Code</th>
                <th class="py-3 px-4">Status</th>
                <th class="py-3 px-4">Learner Profile</th>
                <th class="py-3 px-4">Guardian Profile</th>
                <th class="py-3 px-4">Application</th>
                <th class="py-3 px-4">Recorded At</th>
                <th class="py-3 px-4">Withdrawal Details</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-if="consentsLoading && consents.length === 0">
                <td colspan="7" class="py-12 text-center text-slate-400">
                  Loading consents audit log…
                </td>
              </tr>
              <tr v-else-if="consents.length === 0">
                <td colspan="7" class="py-12 text-center text-slate-400">
                  No consent decisions recorded.
                </td>
              </tr>
              <tr v-for="c in consents" :key="c.id" class="hover:bg-slate-50/80">
                <td class="py-3.5 px-4 font-mono font-bold text-slate-900 text-[11px]">
                  {{ c.purpose_code }}
                </td>
                <td class="py-3.5 px-4">
                  <span
                    class="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium"
                    :class="{
                      'bg-emerald-50 text-emerald-700 border border-emerald-200': c.status === 'granted',
                      'bg-slate-100 text-slate-600 border border-slate-200': c.status === 'denied',
                      'bg-rose-50 text-rose-700 border border-rose-200': c.status === 'withdrawn',
                    }"
                  >
                    {{ c.status }}
                  </span>
                </td>
                <td class="py-3.5 px-4 font-mono text-[11px]">
                  <NuxtLink v-if="c.learner_profile_id" :to="`/admin/learners/${c.learner_profile_id}`" class="text-purple-600 hover:text-purple-700 underline underline-offset-2">
                    {{ c.learner_profile_id.slice(0, 8) }}…
                  </NuxtLink>
                  <span v-else class="text-slate-300">—</span>
                </td>
                <td class="py-3.5 px-4 font-mono text-[11px]">
                  <NuxtLink v-if="c.guardian_profile_id" :to="`/admin/guardians/${c.guardian_profile_id}`" class="text-purple-600 hover:text-purple-700 underline underline-offset-2">
                    {{ c.guardian_profile_id.slice(0, 8) }}…
                  </NuxtLink>
                  <span v-else class="text-slate-300">—</span>
                </td>
                <td class="py-3.5 px-4 font-mono text-[11px]">
                  <NuxtLink v-if="c.application_id" :to="`/admin/applications/${c.application_id}`" class="text-purple-600 hover:text-purple-700 underline underline-offset-2">
                    {{ c.application_id.slice(0, 8) }}…
                  </NuxtLink>
                  <span v-else class="text-slate-300">—</span>
                </td>
                <td class="py-3.5 px-4 text-slate-500 text-[11px]">
                  {{ formatDateTime(c.created_at) }}
                </td>
                <td class="py-3.5 px-4 text-[11px]">
                  <span v-if="c.status === 'withdrawn'" class="text-rose-700">
                    Withdrawn {{ formatDateTime(c.withdrawn_at) }}
                    <span v-if="c.withdrawal_reason" class="block text-[10px] text-slate-500 italic">"{{ c.withdrawal_reason }}"</span>
                  </span>
                  <span v-else class="text-slate-300">—</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- Pagination -->
        <div v-if="consentsPages > 1" class="p-4 border-t border-slate-100 flex items-center justify-between text-xs">
          <span class="text-slate-500">
            Page <strong class="text-slate-900">{{ consentPage }}</strong> of <strong class="text-slate-900">{{ consentsPages }}</strong>
          </span>
          <div class="flex items-center gap-1">
            <UButton
              size="xs"
              color="neutral"
              variant="outline"
              :disabled="consentPage <= 1"
              class="rounded-lg bg-white"
              @click="consentPage--; updateQuery(); fetchConsents()"
            >
              Previous
            </UButton>
            <UButton
              size="xs"
              color="neutral"
              variant="outline"
              :disabled="consentPage >= consentsPages"
              class="rounded-lg bg-white"
              @click="consentPage++; updateQuery(); fetchConsents()"
            >
              Next
            </UButton>
          </div>
        </div>
      </div>
    </div>

    <!-- ── Tab 2: Legal Document Acceptances ─────────────────────────────── -->
    <div v-else-if="activeTab === 'acceptances'" class="space-y-4">
      <div v-if="acceptancesError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm">
        {{ acceptancesError }}
      </div>

      <div class="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs text-slate-600">
            <thead class="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider font-semibold border-b border-slate-200">
              <tr>
                <th class="py-3 px-4">Document Title / Slug</th>
                <th class="py-3 px-4">Document Type</th>
                <th class="py-3 px-4">Accepted Timestamp</th>
                <th class="py-3 px-4">Account ID</th>
                <th class="py-3 px-4">Application ID</th>
                <th class="py-3 px-4">Content SHA-256 Digest</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-if="acceptancesLoading && acceptances.length === 0">
                <td colspan="6" class="py-12 text-center text-slate-400">
                  Loading legal document acceptances…
                </td>
              </tr>
              <tr v-else-if="acceptances.length === 0">
                <td colspan="6" class="py-12 text-center text-slate-400">
                  No legal document acceptances found.
                </td>
              </tr>
              <tr v-for="da in acceptances" :key="da.id" class="hover:bg-slate-50/80">
                <td class="py-3.5 px-4 font-semibold text-slate-900">
                  {{ da.document_title || da.document_slug }}
                </td>
                <td class="py-3.5 px-4 capitalize text-slate-600">
                  {{ da.document_type?.replace(/_/g, ' ') }}
                </td>
                <td class="py-3.5 px-4 text-slate-600 text-[11px]">
                  {{ formatDateTime(da.accepted_at) }}
                </td>
                <td class="py-3.5 px-4 font-mono text-[11px]">
                  {{ da.account_id ? da.account_id.slice(0, 8) + '…' : '—' }}
                </td>
                <td class="py-3.5 px-4 font-mono text-[11px]">
                  <NuxtLink v-if="da.application_id" :to="`/admin/applications/${da.application_id}`" class="text-purple-600 hover:text-purple-700 underline underline-offset-2">
                    {{ da.application_id.slice(0, 8) }}…
                  </NuxtLink>
                  <span v-else class="text-slate-300">—</span>
                </td>
                <td class="py-3.5 px-4 font-mono text-[11px] text-slate-500 truncate max-w-xs">
                  {{ da.content_sha256 }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- Pagination -->
        <div v-if="acceptancesPages > 1" class="p-4 border-t border-slate-100 flex items-center justify-between text-xs">
          <span class="text-slate-500">
            Page <strong class="text-slate-900">{{ acceptancePage }}</strong> of <strong class="text-slate-900">{{ acceptancesPages }}</strong>
          </span>
          <div class="flex items-center gap-1">
            <UButton
              size="xs"
              color="neutral"
              variant="outline"
              :disabled="acceptancePage <= 1"
              class="rounded-lg bg-white"
              @click="acceptancePage--; updateQuery(); fetchAcceptances()"
            >
              Previous
            </UButton>
            <UButton
              size="xs"
              color="neutral"
              variant="outline"
              :disabled="acceptancePage >= acceptancesPages"
              class="rounded-lg bg-white"
              @click="acceptancePage++; updateQuery(); fetchAcceptances()"
            >
              Next
            </UButton>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
