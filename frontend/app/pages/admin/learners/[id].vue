<!--
  Learner Profile Detail Screen — /admin/learners/:id

  Responsibilities:
  1. Displays complete learner facts, age calculation, emergency contact notes, and support accommodations.
  2. Optimistic update form sending expected_updated_at to protect against concurrent edits.
  3. Controlled account association using POST /api/v1/admin/learners/:id/account-attachment.
  4. Authoritative view of linked guardians, with authority verification and decision modal.
  5. Immutable child-specific consent history audit table.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

const route = useRoute()
const { $api } = useNuxtApp()

const learnerId = String(route.params.id)

type LearnerDetail = components['schemas']['LearnerProfileDetailResponse']
type AccountSummary = components['schemas']['AdminAccountSummaryResponse']
type LearnerGender = components['schemas']['LearnerGender']
type AuthorityScope = components['schemas']['GuardianAuthorityScope']
type AuthorityDecision = components['schemas']['AuthorityCheckDecision']
type GuardianLearnerLink = components['schemas']['GuardianLearnerLinkResponse']

const learner = ref<LearnerDetail | null>(null)
const loading = ref(true)
const fetchError = ref<string | null>(null)

// Edit modal
const editModalOpen = ref(false)
const editSubmitting = ref(false)
const editError = ref<string | null>(null)
const editForm = ref({
  first_name: '',
  last_name: '',
  preferred_name: '',
  date_of_birth: '',
  gender: 'prefer_not_to_say' as LearnerGender,
  emergency_contact_notes: '',
  support_needs_notes: '',
})

// Account attach modal
const attachModalOpen = ref(false)
const attachSubmitting = ref(false)
const attachError = ref<string | null>(null)
const attachAccountId = ref('')
const attachNotes = ref('')
const accountsList = ref<AccountSummary[]>([])
const accountsLoading = ref(false)

// Authority decision modal
const decisionModalOpen = ref(false)
const decisionSubmitting = ref(false)
const decisionError = ref<string | null>(null)
const targetLink = ref<GuardianLearnerLink | null>(null)
const decisionIdempotencyKey = ref(crypto.randomUUID())
const decisionForm = ref({
  decision: 'verified' as AuthorityDecision,
  verification_method: 'birth_certificate',
  evidence_summary: '',
  authority_scope: 'full_legal_guardian' as AuthorityScope,
  can_access_records: true,
  can_pickup: true,
  can_authorize_medical: true,
  expires_at: '',
  adult_authorization_evidence: '',
})

async function fetchLearner() {
  loading.value = true
  fetchError.value = null
  try {
    const data = await $api<LearnerDetail>(`/api/v1/admin/learners/${learnerId}`, {
      method: 'GET',
    })
    learner.value = data
  } catch (err: unknown) {
    fetchError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to load learner profile.'
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await fetchLearner()
})

useHead({
  title: computed(() => {
    if (!learner.value) return 'Learner Profile — Jjenga Code Admin'
    return `${learner.value.profile.first_name} ${learner.value.profile.last_name} — Learner Profile`
  }),
})

const learnerAgeYears = computed(() => {
  if (!learner.value?.profile.date_of_birth) return null
  const dob = new Date(learner.value.profile.date_of_birth)
  const diffMs = Date.now() - dob.getTime()
  const ageDt = new Date(diffMs)
  return Math.abs(ageDt.getUTCFullYear() - 1970)
})

const isAdultOrUnknownAge = computed(() => {
  if (learnerAgeYears.value === null) return true
  return learnerAgeYears.value >= 18
})

function openEditModal() {
  if (!learner.value) return
  const p = learner.value.profile
  editForm.value = {
    first_name: p.first_name,
    last_name: p.last_name,
    preferred_name: p.preferred_name || '',
    date_of_birth: p.date_of_birth || '',
    gender: p.gender || 'prefer_not_to_say',
    emergency_contact_notes: p.emergency_contact_notes || '',
    support_needs_notes: p.support_needs_notes || '',
  }
  editError.value = null
  editModalOpen.value = true
}

async function handleUpdateProfile() {
  if (!learner.value) return
  editSubmitting.value = true
  editError.value = null
  try {
    await $api(`/api/v1/admin/learners/${learnerId}`, {
      method: 'PATCH',
      body: {
        first_name: editForm.value.first_name.trim() || undefined,
        last_name: editForm.value.last_name.trim() || undefined,
        preferred_name: editForm.value.preferred_name.trim() || undefined,
        gender: editForm.value.gender || undefined,
        emergency_contact_notes: editForm.value.emergency_contact_notes.trim() || undefined,
        support_needs_notes: editForm.value.support_needs_notes.trim() || undefined,
        audit_notes: 'Updated learner profile details via admin portal',
        expected_updated_at: learner.value.profile.updated_at,
      },
    })
    editModalOpen.value = false
    await fetchLearner()
  } catch (err: unknown) {
    editError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to update learner profile.'
  } finally {
    editSubmitting.value = false
  }
}

async function openAttachModal() {
  attachAccountId.value = ''
  attachNotes.value = ''
  attachError.value = null
  attachModalOpen.value = true
  accountsLoading.value = true
  try {
    const res = await $api<{ items: AccountSummary[] }>('/api/v1/admin/accounts?page_size=50', {
      method: 'GET',
    })
    accountsList.value = res.items
  } catch {
    attachError.value = 'Could not load unattached accounts.'
    accountsList.value = []
  } finally {
    accountsLoading.value = false
  }
}

async function handleAttachAccount() {
  if (!attachAccountId.value) return
  attachSubmitting.value = true
  attachError.value = null
  try {
    await $api(`/api/v1/admin/learners/${learnerId}/account-attachment`, {
      method: 'POST',
      body: {
        account_id: attachAccountId.value,
        notes: attachNotes.value.trim() || null,
      },
    })
    attachModalOpen.value = false
    await fetchLearner()
  } catch (err: unknown) {
    attachError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to attach LMS account.'
  } finally {
    attachSubmitting.value = false
  }
}

function openDecisionModal(link: GuardianLearnerLink) {
  targetLink.value = link
  decisionIdempotencyKey.value = crypto.randomUUID()
  decisionForm.value = {
    decision: 'verified',
    verification_method: 'birth_certificate',
    evidence_summary: '',
    authority_scope: link.authority_scope,
    can_access_records: link.can_access_records,
    can_pickup: link.can_pickup,
    can_authorize_medical: link.can_authorize_medical,
    expires_at: link.expires_at ? link.expires_at.slice(0, 16) : '',
    adult_authorization_evidence: '',
  }
  decisionError.value = null
  decisionModalOpen.value = true
}

async function handleRecordDecision() {
  if (!targetLink.value) return
  decisionSubmitting.value = true
  decisionError.value = null
  try {
    await $api(`/api/v1/admin/guardian-learner-links/${targetLink.value.id}/decisions`, {
      method: 'POST',
      body: {
        decision: decisionForm.value.decision,
        verification_method: decisionForm.value.verification_method,
        evidence_summary: decisionForm.value.evidence_summary.trim(),
        expected_status: targetLink.value.status,
        authority_scope: decisionForm.value.authority_scope,
        can_access_records: decisionForm.value.can_access_records,
        can_pickup: decisionForm.value.can_pickup,
        can_authorize_medical: decisionForm.value.can_authorize_medical,
        expires_at: decisionForm.value.expires_at ? new Date(decisionForm.value.expires_at).toISOString() : null,
        adult_authorization_evidence: isAdultOrUnknownAge.value ? decisionForm.value.adult_authorization_evidence.trim() || null : null,
        learner_date_of_birth: learner.value?.profile.date_of_birth || null,
        idempotency_key: decisionIdempotencyKey.value,
      },
    })
    decisionModalOpen.value = false
    await fetchLearner()
  } catch (err: unknown) {
    decisionError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to record authority decision.'
  } finally {
    decisionSubmitting.value = false
  }
}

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
  <div class="space-y-6 max-w-6xl mx-auto">
    <!-- Breadcrumb back link -->
    <div class="flex items-center gap-2 text-xs">
      <NuxtLink to="/admin/learners" class="text-purple-600 hover:text-purple-700 font-semibold flex items-center gap-1">
        <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
        Back to Learners Directory
      </NuxtLink>
    </div>

    <!-- Loading State -->
    <div v-if="loading" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-xs text-slate-400">
      Loading learner profile…
    </div>

    <!-- Error State -->
    <div v-else-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm">
      {{ fetchError }}
    </div>

    <!-- Learner Detail Content -->
    <div v-else-if="learner" class="space-y-6">
      <!-- Profile Header Banner -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div class="flex items-start gap-4">
          <div class="w-14 h-14 rounded-2xl bg-purple-50 border border-purple-100 text-purple-600 flex items-center justify-center font-heading font-bold text-xl shrink-0">
            {{ learner.profile.first_name[0] }}{{ learner.profile.last_name[0] }}
          </div>
          <div class="space-y-1">
            <div class="flex items-center gap-3">
              <h1 class="text-xl font-heading font-bold text-slate-900">
                {{ learner.profile.full_name }}
              </h1>
              <span v-if="learner.profile.preferred_name" class="text-xs text-slate-500 font-medium">
                ("{{ learner.profile.preferred_name }}")
              </span>
              <span
                v-if="learnerAgeYears !== null"
                class="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-purple-50 text-purple-700 border border-purple-200"
              >
                {{ learnerAgeYears }} yrs old
              </span>
            </div>
            <p class="text-xs text-slate-500 font-mono">
              ID: {{ learner.profile.id }}
            </p>
          </div>
        </div>

        <div class="flex items-center gap-2 shrink-0">
          <UButton
            size="sm"
            color="neutral"
            variant="outline"
            icon="i-lucide-pencil"
            class="rounded-lg bg-white"
            @click="openEditModal"
          >
            Edit Profile
          </UButton>
          <UButton
            v-if="!learner.profile.account_id"
            size="sm"
            color="primary"
            icon="i-lucide-link"
            class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg shadow-sm"
            @click="openAttachModal"
          >
            Attach Account
          </UButton>
        </div>
      </div>

      <!-- Detail Grid: Personal facts & Care Accommodations -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <!-- Personal Facts -->
        <div class="lg:col-span-2 bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
          <h2 class="text-sm font-heading font-semibold text-slate-900">Personal & Identity Information</h2>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Date of Birth</span>
              <span class="font-medium text-slate-900">{{ formatDate(learner.profile.date_of_birth) }}</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Gender</span>
              <span class="font-medium capitalize text-slate-900">{{ learner.profile.gender?.replace('_', ' ') || 'Not specified' }}</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Emergency Contact Notes</span>
              <span class="font-medium text-slate-900 whitespace-pre-wrap">{{ learner.profile.emergency_contact_notes || '—' }}</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Support & Accommodation Needs</span>
              <span class="font-medium text-slate-900 whitespace-pre-wrap">{{ learner.profile.support_needs_notes || 'None noted' }}</span>
            </div>
          </div>
        </div>

        <!-- Account Standing & System Timestamps -->
        <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-3">
          <h2 class="text-sm font-heading font-semibold text-slate-900">Account & Audit Standing</h2>
          <div class="text-xs text-slate-600 space-y-2.5">
            <div class="flex justify-between py-1 border-b border-slate-100">
              <span class="text-slate-400">Attached LMS Account</span>
              <span v-if="learner.profile.account_id" class="font-mono text-[11px] text-purple-700 font-semibold truncate max-w-[140px]">
                {{ learner.profile.account_id }}
              </span>
              <span v-else class="text-amber-600 font-medium">None Attached</span>
            </div>
            <div class="flex justify-between py-1 border-b border-slate-100">
              <span class="text-slate-400">Profile Created</span>
              <span class="text-slate-700">{{ formatDateTime(learner.profile.created_at) }}</span>
            </div>
            <div class="flex justify-between py-1">
              <span class="text-slate-400">Last Updated</span>
              <span class="text-slate-700">{{ formatDateTime(learner.profile.updated_at) }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- ── Linked Guardians & Legal Authority Relationships ───────────── -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
        <div class="flex items-center justify-between">
          <div>
            <h2 class="text-base font-heading font-semibold text-slate-900">
              Linked Guardians & Legal Authority ({{ learner.relationships.length }})
            </h2>
            <p class="text-xs text-slate-500">
              Verified legal authority, pickup privileges, record access, and decision history.
            </p>
          </div>
        </div>

        <div v-if="learner.relationships.length === 0" class="py-8 text-center text-slate-400 text-xs">
          No guardians are currently linked to this learner profile.
        </div>

        <div v-else class="overflow-x-auto">
          <table class="w-full text-left text-xs text-slate-600">
            <thead class="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider font-semibold border-b border-slate-200">
              <tr>
                <th class="py-2.5 px-3">Guardian ID</th>
                <th class="py-2.5 px-3">Relationship</th>
                <th class="py-2.5 px-3">Authority Scope</th>
                <th class="py-2.5 px-3">Status</th>
                <th class="py-2.5 px-3">Record Access</th>
                <th class="py-2.5 px-3">Pickup</th>
                <th class="py-2.5 px-3">Medical</th>
                <th class="py-2.5 px-3">Expires</th>
                <th class="py-2.5 px-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="rel in learner.relationships" :key="rel.id" class="hover:bg-slate-50/80">
                <td class="py-3 px-3 font-mono text-[11px] font-semibold text-slate-900">
                  <NuxtLink :to="`/admin/guardians/${rel.guardian_profile_id}`" class="text-purple-600 hover:text-purple-700 underline underline-offset-2">
                    {{ rel.guardian_profile_id.slice(0, 8) }}…
                  </NuxtLink>
                </td>
                <td class="py-3 px-3 capitalize font-medium text-slate-900">
                  {{ rel.relationship.replace('_', ' ') }}
                  <span v-if="rel.is_primary_contact" class="text-[10px] text-purple-600 font-bold ml-1">(Primary)</span>
                </td>
                <td class="py-3 px-3 capitalize text-slate-700">
                  {{ rel.authority_scope.replace(/_/g, ' ') }}
                </td>
                <td class="py-3 px-3">
                  <span
                    class="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium"
                    :class="{
                      'bg-emerald-50 text-emerald-700 border border-emerald-200': rel.status === 'verified',
                      'bg-amber-50 text-amber-700 border border-amber-200': rel.status === 'pending_verification',
                      'bg-rose-50 text-rose-700 border border-rose-200': rel.status === 'revoked' || rel.status === 'suspended',
                    }"
                  >
                    {{ rel.status.replace('_', ' ') }}
                  </span>
                </td>
                <td class="py-3 px-3">
                  <UIcon :name="rel.can_access_records ? 'i-lucide-check-circle' : 'i-lucide-x-circle'" :class="rel.can_access_records ? 'text-emerald-600' : 'text-slate-300'" class="w-4 h-4" />
                </td>
                <td class="py-3 px-3">
                  <UIcon :name="rel.can_pickup ? 'i-lucide-check-circle' : 'i-lucide-x-circle'" :class="rel.can_pickup ? 'text-emerald-600' : 'text-slate-300'" class="w-4 h-4" />
                </td>
                <td class="py-3 px-3">
                  <UIcon :name="rel.can_authorize_medical ? 'i-lucide-check-circle' : 'i-lucide-x-circle'" :class="rel.can_authorize_medical ? 'text-emerald-600' : 'text-slate-300'" class="w-4 h-4" />
                </td>
                <td class="py-3 px-3 text-slate-500">
                  {{ formatDate(rel.expires_at) }}
                </td>
                <td class="py-3 px-3 text-right">
                  <div class="flex items-center justify-end gap-1">
                    <UButton
                      size="xs"
                      color="primary"
                      variant="subtle"
                      class="text-purple-700 bg-purple-50 hover:bg-purple-100"
                      @click="openDecisionModal(rel)"
                    >
                      Record Decision
                    </UButton>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- ── Child-Specific Consents ─────────────────────────────────────── -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
        <div>
          <h2 class="text-base font-heading font-semibold text-slate-900">
            Child Consent History ({{ learner.consents.length }})
          </h2>
          <p class="text-xs text-slate-500">
            Immutable log of explicit parental consent decisions for this learner.
          </p>
        </div>

        <div v-if="learner.consents.length === 0" class="py-8 text-center text-slate-400 text-xs">
          No consent decisions have been recorded for this learner.
        </div>

        <div v-else class="overflow-x-auto">
          <table class="w-full text-left text-xs text-slate-600">
            <thead class="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider font-semibold border-b border-slate-200">
              <tr>
                <th class="py-2.5 px-3">Purpose Code</th>
                <th class="py-2.5 px-3">Status</th>
                <th class="py-2.5 px-3">Decision Timestamp</th>
                <th class="py-2.5 px-3">Withdrawal</th>
                <th class="py-2.5 px-3">Document Version</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="c in learner.consents" :key="c.id" class="hover:bg-slate-50/80">
                <td class="py-3 px-3 font-semibold text-slate-900 font-mono text-[11px]">
                  {{ c.purpose_code }}
                </td>
                <td class="py-3 px-3">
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
                <td class="py-3 px-3 text-slate-600">
                  {{ formatDateTime(c.created_at) }}
                </td>
                <td class="py-3 px-3 text-slate-500">
                  <span v-if="c.status === 'withdrawn'">
                    {{ formatDateTime(c.withdrawn_at) }}
                    <span v-if="c.withdrawal_reason" class="block text-[10px] text-slate-400 italic">"{{ c.withdrawal_reason }}"</span>
                  </span>
                  <span v-else class="text-slate-300">—</span>
                </td>
                <td class="py-3 px-3 font-mono text-[10px] text-slate-500">
                  {{ c.document_version_id.slice(0, 8) }}…
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- ── Edit Profile Modal ─────────────────────────────────────────────── -->
    <div v-if="editModalOpen" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
      <div class="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl border border-slate-200 space-y-4" role="dialog" aria-modal="true">
        <div class="flex items-center justify-between pb-3 border-b border-slate-100">
          <h2 class="text-base font-heading font-semibold text-slate-900">Edit Learner Profile</h2>
          <button type="button" class="text-slate-400 hover:text-slate-600 p-1" @click="editModalOpen = false">
            <UIcon name="i-lucide-x" class="w-5 h-5" />
          </button>
        </div>

        <div v-if="editError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs">
          {{ editError }}
        </div>

        <form class="space-y-4 text-xs" @submit.prevent="handleUpdateProfile">
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold text-slate-700 mb-1">First Name</label>
              <input v-model="editForm.first_name" type="text" class="w-full px-3 py-2 rounded-lg border border-slate-200" required>
            </div>
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Last Name</label>
              <input v-model="editForm.last_name" type="text" class="w-full px-3 py-2 rounded-lg border border-slate-200" required>
            </div>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Preferred Name</label>
              <input v-model="editForm.preferred_name" type="text" class="w-full px-3 py-2 rounded-lg border border-slate-200">
            </div>
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Date of Birth</label>
              <input v-model="editForm.date_of_birth" type="date" class="w-full px-3 py-2 rounded-lg border border-slate-200">
            </div>
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Gender</label>
            <select v-model="editForm.gender" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white">
              <option value="prefer_not_to_say">Prefer not to say</option>
              <option value="female">Female</option>
              <option value="male">Male</option>
              <option value="non_binary">Non-binary</option>
            </select>
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Emergency Contact Notes</label>
            <textarea v-model="editForm.emergency_contact_notes" rows="2" class="w-full px-3 py-2 rounded-lg border border-slate-200" placeholder="Alternative contact instructions, local physician details..." />
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Support Needs / Accommodations</label>
            <textarea v-model="editForm.support_needs_notes" rows="2" class="w-full px-3 py-2 rounded-lg border border-slate-200" placeholder="Learning accommodations, dietary requirements, accessibility needs..." />
          </div>

          <div class="flex items-center justify-end gap-2 pt-3 border-t border-slate-100">
            <UButton size="sm" color="neutral" variant="outline" class="rounded-lg" @click="editModalOpen = false">
              Cancel
            </UButton>
            <UButton size="sm" color="primary" type="submit" :loading="editSubmitting" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg">
              Save Changes
            </UButton>
          </div>
        </form>
      </div>
    </div>

    <!-- ── Attach Account Modal ───────────────────────────────────────────── -->
    <div v-if="attachModalOpen" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
      <div class="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-200 space-y-4" role="dialog" aria-modal="true">
        <div class="flex items-center justify-between pb-3 border-b border-slate-100">
          <h2 class="text-base font-heading font-semibold text-slate-900">Attach LMS Account</h2>
          <button type="button" class="text-slate-400 hover:text-slate-600 p-1" @click="attachModalOpen = false">
            <UIcon name="i-lucide-x" class="w-5 h-5" />
          </button>
        </div>

        <div v-if="attachError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs">
          {{ attachError }}
        </div>

        <p class="text-xs text-slate-500">
          Associate this permanent learner record with an active LMS authentication account.
        </p>

        <form class="space-y-4 text-xs" @submit.prevent="handleAttachAccount">
          <div>
            <label class="block font-semibold text-slate-700 mb-1">Select Account</label>
            <div v-if="accountsLoading" class="py-2 text-slate-400">Loading accounts…</div>
            <select v-else v-model="attachAccountId" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white" required>
              <option value="" disabled>Choose an LMS account…</option>
              <option v-for="acct in accountsList" :key="acct.id" :value="acct.id">
                {{ acct.email }} ({{ acct.id.slice(0, 8) }}…)
              </option>
            </select>
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Attachment Notes</label>
            <input v-model="attachNotes" type="text" class="w-full px-3 py-2 rounded-lg border border-slate-200" placeholder="Verification rationale or ticket reference">
          </div>

          <div class="flex items-center justify-end gap-2 pt-3 border-t border-slate-100">
            <UButton size="sm" color="neutral" variant="outline" class="rounded-lg" @click="attachModalOpen = false">
              Cancel
            </UButton>
            <UButton size="sm" color="primary" type="submit" :loading="attachSubmitting" :disabled="!attachAccountId" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg">
              Confirm Attachment
            </UButton>
          </div>
        </form>
      </div>
    </div>

    <!-- ── Record Authority Decision Modal ─────────────────────────────────── -->
    <div v-if="decisionModalOpen && targetLink" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
      <div class="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl border border-slate-200 space-y-4 max-h-[90vh] overflow-y-auto" role="dialog" aria-modal="true">
        <div class="flex items-center justify-between pb-3 border-b border-slate-100">
          <div>
            <h2 class="text-base font-heading font-semibold text-slate-900">Record Authority Decision</h2>
            <p class="text-xs text-slate-500">
              Target Link: {{ targetLink.id.slice(0, 8) }}… (Current: {{ targetLink.status }})
            </p>
          </div>
          <button type="button" class="text-slate-400 hover:text-slate-600 p-1" @click="decisionModalOpen = false">
            <UIcon name="i-lucide-x" class="w-5 h-5" />
          </button>
        </div>

        <div v-if="decisionError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs">
          {{ decisionError }}
        </div>

        <form class="space-y-4 text-xs" @submit.prevent="handleRecordDecision">
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Decision</label>
              <select v-model="decisionForm.decision" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white" required>
                <option value="verified">Verified (Grant Authority)</option>
                <option value="rejected">Rejected (Deny Authority)</option>
                <option value="revoked">Revoked (Cancel Authority)</option>
              </select>
            </div>
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Authority Scope</label>
              <select v-model="decisionForm.authority_scope" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white" required>
                <option value="full_legal_guardian">Full Legal Guardian</option>
                <option value="emergency_only">Emergency Only</option>
                <option value="limited_pickup">Limited Pickup</option>
                <option value="view_only">View Only</option>
              </select>
            </div>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Verification Method</label>
              <select v-model="decisionForm.verification_method" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white" required>
                <option value="birth_certificate">Birth Certificate</option>
                <option value="in_person_id">In-Person Government ID</option>
                <option value="court_order">Court Order / Custody Document</option>
                <option value="school_record">Official School Transfer Record</option>
                <option value="statutory_declaration">Statutory Declaration</option>
                <option value="phone_verification">Telephone Verification</option>
              </select>
            </div>
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Authority Expiry Date</label>
              <input v-model="decisionForm.expires_at" type="datetime-local" class="w-full px-3 py-2 rounded-lg border border-slate-200">
            </div>
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Evidence Summary (Required)</label>
            <textarea v-model="decisionForm.evidence_summary" rows="2" class="w-full px-3 py-2 rounded-lg border border-slate-200" placeholder="Detail documents inspected, reference numbers, or verified statements..." required />
          </div>

          <!-- Explicit Permission Checkboxes -->
          <div class="p-3 rounded-xl bg-slate-50 border border-slate-100 space-y-2">
            <span class="block font-semibold text-slate-900 mb-1 text-xs">Explicit Operational Privileges</span>
            <div class="space-y-1.5">
              <label class="flex items-center gap-2 cursor-pointer">
                <input v-model="decisionForm.can_access_records" type="checkbox" class="rounded border-slate-300 text-purple-600 focus:ring-purple-500">
                <span class="text-slate-700 font-medium">Can Access Academic & Attendance Records</span>
              </label>
              <label class="flex items-center gap-2 cursor-pointer">
                <input v-model="decisionForm.can_pickup" type="checkbox" class="rounded border-slate-300 text-purple-600 focus:ring-purple-500">
                <span class="text-slate-700 font-medium">Can Pickup Learner from Sessions</span>
              </label>
              <label class="flex items-center gap-2 cursor-pointer">
                <input v-model="decisionForm.can_authorize_medical" type="checkbox" class="rounded border-slate-300 text-purple-600 focus:ring-purple-500">
                <span class="text-slate-700 font-medium">Can Authorize Emergency Medical Treatment</span>
              </label>
            </div>
          </div>

          <!-- Adult Authorization Evidence if Learner is Adult / Unknown Age -->
          <div v-if="isAdultOrUnknownAge" class="p-3 rounded-xl bg-amber-50 border border-amber-200 space-y-1">
            <label class="block font-semibold text-amber-900 mb-0.5">
              Adult Authorization Evidence (Required for Learner Age ≥ 18 or Unknown Age)
            </label>
            <p class="text-[11px] text-amber-700 mb-1">
              Under Kenyan Data Protection Act & civil law, adult learners retain exclusive rights unless explicit written delegation or court authority is provided.
            </p>
            <input v-model="decisionForm.adult_authorization_evidence" type="text" class="w-full px-3 py-2 rounded-lg border border-amber-300 bg-white" placeholder="e.g. Signed Adult Delegation Consent Form Ref #ADC-2026-99" required>
          </div>

          <div class="flex items-center justify-end gap-2 pt-3 border-t border-slate-100">
            <UButton size="sm" color="neutral" variant="outline" class="rounded-lg" @click="decisionModalOpen = false">
              Cancel
            </UButton>
            <UButton size="sm" color="primary" type="submit" :loading="decisionSubmitting" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg">
              Record Decision
            </UButton>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
