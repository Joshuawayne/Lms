<!--
  Guardian Profile Detail Screen — /admin/guardians/:id

  Responsibilities:
  1. Displays complete guardian profile facts, timestamps and verification status.
  2. Optimistic update form sending expected_updated_at to protect against concurrent edits.
  3. Controlled account association using POST /api/v1/admin/guardians/:id/account-attachment.
  4. Linked learners list and pending relationship creation with idempotency protection.
-->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import GuardianInvitationPanel from '~/features/people/components/GuardianInvitationPanel.vue'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

const route = useRoute()
const { $api } = useNuxtApp()

const guardianId = String(route.params.id)

type GuardianDetail = components['schemas']['GuardianProfileDetailResponse']
type LearnerSummary = components['schemas']['LearnerProfileResponse']
type AccountSummary = components['schemas']['AdminAccountSummaryResponse']
type PreferredChannel = components['schemas']['PreferredContactChannel']
type RelationshipType = components['schemas']['GuardianRelationship']
type AuthorityScope = components['schemas']['GuardianAuthorityScope']

const guardian = ref<GuardianDetail | null>(null)
const loading = ref(true)
const fetchError = ref<string | null>(null)

// Edit modal
const editModalOpen = ref(false)
const editSubmitting = ref(false)
const editError = ref<string | null>(null)
const editForm = ref({
  first_name: '',
  last_name: '',
  phone: '',
  alternative_phone: '',
  preferred_contact_channel: 'email' as PreferredChannel,
  notes: '',
})

// Account attach modal
const attachModalOpen = ref(false)
const attachSubmitting = ref(false)
const attachError = ref<string | null>(null)
const attachAccountId = ref('')
const attachNotes = ref('')
const accountsList = ref<AccountSummary[]>([])
const accountsLoading = ref(false)

// Link learner modal
const linkModalOpen = ref(false)
const linkSubmitting = ref(false)
const linkError = ref<string | null>(null)
const linkIdempotencyKey = ref(crypto.randomUUID())
const availableLearners = ref<LearnerSummary[]>([])
const linkForm = ref({
  learner_profile_id: '',
  relationship: 'parent' as RelationshipType,
  authority_scope: 'full_legal_guardian' as AuthorityScope,
  is_primary_contact: true,
  notes: '',
})

async function fetchGuardian() {
  loading.value = true
  fetchError.value = null
  try {
    const data = await $api<GuardianDetail>(`/api/v1/admin/guardians/${guardianId}`, {
      method: 'GET',
    })
    guardian.value = data
  } catch (err: unknown) {
    fetchError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to load guardian profile.'
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await fetchGuardian()
})

useHead({
  title: computed(() => {
    if (!guardian.value) return 'Guardian Profile — Jjenga Code Admin'
    return `${guardian.value.profile.first_name} ${guardian.value.profile.last_name} — Guardian Profile`
  }),
})

function openEditModal() {
  if (!guardian.value) return
  const p = guardian.value.profile
  editForm.value = {
    first_name: p.first_name,
    last_name: p.last_name,
    phone: p.phone ?? '',
    alternative_phone: p.alternative_phone ?? '',
    preferred_contact_channel: p.preferred_contact_channel,
    notes: p.notes ?? '',
  }
  editError.value = null
  editModalOpen.value = true
}

async function handleUpdateProfile() {
  if (!guardian.value) return
  editSubmitting.value = true
  editError.value = null
  try {
    const payload = {
      first_name: editForm.value.first_name.trim() || undefined,
      last_name: editForm.value.last_name.trim() || undefined,
      phone: editForm.value.phone.trim() || undefined,
      alternative_phone: editForm.value.alternative_phone.trim() || undefined,
      preferred_contact_channel: editForm.value.preferred_contact_channel,
      notes: editForm.value.notes.trim() || undefined,
      audit_notes: 'Updated guardian profile details via admin portal',
      expected_updated_at: guardian.value.profile.updated_at,
    }

    await $api(`/api/v1/admin/guardians/${guardianId}`, {
      method: 'PATCH',
      body: payload,
    })

    editModalOpen.value = false
    await fetchGuardian()
  } catch (err: unknown) {
    editError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to update guardian profile. A concurrent edit may have occurred.'
  } finally {
    editSubmitting.value = false
  }
}

async function openAttachModal() {
  attachError.value = null
  attachAccountId.value = ''
  attachNotes.value = ''
  attachModalOpen.value = true
  accountsLoading.value = true
  try {
    const res = await $api<{ items: AccountSummary[] }>('/api/v1/admin/accounts?page_size=50', { method: 'GET' })
    accountsList.value = res.items
  } catch {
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
    await $api(`/api/v1/admin/guardians/${guardianId}/account-attachment`, {
      method: 'POST',
      body: {
        account_id: attachAccountId.value,
        assignment_notes: attachNotes.value.trim(),
      },
    })
    attachModalOpen.value = false
    await fetchGuardian()
  } catch (err: unknown) {
    attachError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Account attachment failed.'
  } finally {
    attachSubmitting.value = false
  }
}

async function openLinkLearnerModal() {
  linkIdempotencyKey.value = crypto.randomUUID()
  linkError.value = null
  linkForm.value = {
    learner_profile_id: '',
    relationship: 'parent',
    authority_scope: 'full_legal_guardian',
    is_primary_contact: true,
    notes: '',
  }
  linkModalOpen.value = true
  try {
    const res = await $api<{ items: LearnerSummary[] }>('/api/v1/admin/learners?page_size=100', { method: 'GET' })
    availableLearners.value = res.items
  } catch {
    availableLearners.value = []
  }
}

async function handleCreateLink() {
  if (!linkForm.value.learner_profile_id) return
  linkSubmitting.value = true
  linkError.value = null
  try {
    await $api('/api/v1/admin/guardian-learner-links', {
      method: 'POST',
      body: {
        guardian_profile_id: guardianId,
        learner_profile_id: linkForm.value.learner_profile_id,
        relationship: linkForm.value.relationship,
        authority_scope: linkForm.value.authority_scope,
        is_primary_contact: linkForm.value.is_primary_contact,
        notes: linkForm.value.notes.trim() || null,
        idempotency_key: linkIdempotencyKey.value,
      },
    })
    linkModalOpen.value = false
    await fetchGuardian()
  } catch (err: unknown) {
    linkError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to create learner link.'
  } finally {
    linkSubmitting.value = false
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
</script>

<template>
  <AdminPageShell dense>
    <!-- Breadcrumb back link -->
    <div class="flex items-center gap-2 text-xs">
      <NuxtLink to="/admin/guardians" class="text-purple-600 hover:text-purple-700 font-semibold flex items-center gap-1">
        <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
        Back to Guardians Directory
      </NuxtLink>
    </div>

    <!-- Loading State -->
    <div v-if="loading" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-xs text-slate-400">
      Loading guardian profile…
    </div>

    <!-- Error State -->
    <div v-else-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm">
      {{ fetchError }}
    </div>

    <!-- Guardian Detail Content -->
    <div v-else-if="guardian" class="space-y-6">
      <!-- Profile Header Banner -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div class="flex items-start gap-4">
          <div class="w-14 h-14 rounded-2xl bg-indigo-50 border border-indigo-100 text-indigo-600 flex items-center justify-center font-heading font-bold text-xl shrink-0">
            {{ guardian.profile.first_name[0] }}{{ guardian.profile.last_name[0] }}
          </div>
          <div class="space-y-1">
            <div class="flex items-center gap-3">
              <h1 class="text-xl font-heading font-bold text-slate-900">
                {{ guardian.profile.first_name }} {{ guardian.profile.last_name }}
              </h1>
              <span
                class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold"
                :class="guardian.profile.identity_verified
                  ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                  : 'bg-slate-100 text-slate-600 border border-slate-200'"
              >
                {{ guardian.profile.identity_verified ? 'Identity Verified' : 'Unverified' }}
              </span>
            </div>
            <p class="text-xs text-slate-500 font-mono">
              ID: {{ guardian.profile.id }}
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
            v-if="!guardian.profile.account_id"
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

      <!-- Detail Grid: Profile facts & Account Standing -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <!-- Contact & Administrative Facts -->
        <div class="lg:col-span-2 bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
          <h2 class="text-sm font-heading font-semibold text-slate-900">Authoritative Contact Details</h2>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Authoritative Email</span>
              <span class="font-medium text-slate-900">{{ guardian.profile.email }}</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Primary Telephone</span>
              <span class="font-medium text-slate-900">{{ guardian.profile.phone || '—' }}</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Alternative Phone</span>
              <span class="font-medium text-slate-900">{{ guardian.profile.alternative_phone || '—' }}</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Preferred Contact Channel</span>
              <span class="font-semibold uppercase text-slate-900">{{ guardian.profile.preferred_contact_channel }}</span>
            </div>
          </div>

          <div v-if="guardian.profile.notes" class="p-3 rounded-xl bg-slate-50 border border-slate-100 text-xs">
            <span class="text-slate-400 block mb-0.5">Administrative Notes</span>
            <p class="text-slate-700 whitespace-pre-wrap">{{ guardian.profile.notes }}</p>
          </div>
        </div>

        <!-- Standing & Audit Box -->
        <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-3">
          <h2 class="text-sm font-heading font-semibold text-slate-900">Account & Verification</h2>
          <div class="text-xs text-slate-600 space-y-2.5">
            <div class="flex justify-between py-1 border-b border-slate-100">
              <span class="text-slate-400">Attached LMS Account</span>
              <span v-if="guardian.profile.account_id" class="font-mono text-[11px] text-purple-700 font-semibold truncate max-w-[140px]">
                {{ guardian.profile.account_id }}
              </span>
              <span v-else class="text-amber-600 font-medium">None Attached</span>
            </div>
            <div class="flex justify-between py-1 border-b border-slate-100">
              <span class="text-slate-400">Identity Verified At</span>
              <span class="text-slate-700">{{ formatDateTime(guardian.profile.identity_verified_at) }}</span>
            </div>
            <div class="flex justify-between py-1 border-b border-slate-100">
              <span class="text-slate-400">Profile Created</span>
              <span class="text-slate-700">{{ formatDateTime(guardian.profile.created_at) }}</span>
            </div>
            <div class="flex justify-between py-1">
              <span class="text-slate-400">Last Updated</span>
              <span class="text-slate-700">{{ formatDateTime(guardian.profile.updated_at) }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- ── Family portal invitation ────────────────────────────────────── -->
      <GuardianInvitationPanel
        :guardian-id="guardianId"
        :version="`${guardian.profile.updated_at}|${JSON.stringify(guardian.relationships)}`"
      />

      <!-- ── Linked Learners & Authority Relationships ────────────────────── -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
        <div class="flex items-center justify-between">
          <div>
            <h2 class="text-base font-heading font-semibold text-slate-900">
              Linked Learners ({{ guardian.relationships.length }})
            </h2>
            <p class="text-xs text-slate-500">
              Associated child profiles, legal authority scopes, and pickup/record permissions.
            </p>
          </div>
          <UButton
            size="xs"
            color="primary"
            icon="i-lucide-plus"
            class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg"
            @click="openLinkLearnerModal"
          >
            Link New Learner
          </UButton>
        </div>

        <div v-if="guardian.relationships.length === 0" class="py-8 text-center text-slate-400 text-xs">
          No learners are currently linked to this guardian profile.
        </div>

        <div v-else class="overflow-x-auto">
          <table class="w-full text-left text-xs text-slate-600">
            <thead class="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider font-semibold border-b border-slate-200">
              <tr>
                <th class="py-2.5 px-3">Learner ID</th>
                <th class="py-2.5 px-3">Relationship</th>
                <th class="py-2.5 px-3">Authority Scope</th>
                <th class="py-2.5 px-3">Status</th>
                <th class="py-2.5 px-3">Record Access</th>
                <th class="py-2.5 px-3">Pickup</th>
                <th class="py-2.5 px-3">Medical</th>
                <th class="py-2.5 px-3 text-right">Learner Profile</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="rel in guardian.relationships" :key="rel.id" class="hover:bg-slate-50/80">
                <td class="py-3 px-3 font-mono text-[11px] font-semibold text-slate-900">
                  {{ rel.learner_profile_id.slice(0, 8) }}…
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
                <td class="py-3 px-3 text-right">
                  <NuxtLink :to="`/admin/learners/${rel.learner_profile_id}`">
                    <UButton size="xs" color="neutral" variant="ghost" class="text-purple-600 hover:text-purple-700">
                      View Learner →
                    </UButton>
                  </NuxtLink>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- ── Edit Profile Modal ─────────────────────────────────────────────── -->
    <div v-if="editModalOpen" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
      <div class="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-200 space-y-4" role="dialog" aria-modal="true">
        <div class="flex items-center justify-between pb-3 border-b border-slate-100">
          <h2 class="text-base font-heading font-semibold text-slate-900">Edit Guardian Profile</h2>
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
              <input v-model="editForm.first_name" type="text" class="w-full px-3 py-2 rounded-lg border border-slate-200">
            </div>
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Last Name</label>
              <input v-model="editForm.last_name" type="text" class="w-full px-3 py-2 rounded-lg border border-slate-200">
            </div>
          </div>
          <div>
            <label class="block font-semibold text-slate-700 mb-1">Primary Phone</label>
            <input v-model="editForm.phone" type="tel" class="w-full px-3 py-2 rounded-lg border border-slate-200">
          </div>
          <div>
            <label class="block font-semibold text-slate-700 mb-1">Preferred Channel</label>
            <select v-model="editForm.preferred_contact_channel" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white">
              <option value="email">Email</option>
              <option value="sms">SMS</option>
              <option value="whatsapp">WhatsApp</option>
              <option value="phone_call">Phone Call</option>
            </select>
          </div>
          <div>
            <label class="block font-semibold text-slate-700 mb-1">Notes</label>
            <textarea v-model="editForm.notes" rows="2" class="w-full px-3 py-2 rounded-lg border border-slate-200" />
          </div>
          <div class="pt-3 border-t border-slate-100 flex justify-end gap-2">
            <UButton type="button" color="neutral" variant="ghost" @click="editModalOpen = false">Cancel</UButton>
            <UButton type="submit" color="primary" :loading="editSubmitting" class="bg-purple-600 text-white rounded-lg px-4">
              Save Changes
            </UButton>
          </div>
        </form>
      </div>
    </div>

    <!-- ── Account Attachment Modal ───────────────────────────────────────── -->
    <div v-if="attachModalOpen" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
      <div class="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-200 space-y-4" role="dialog" aria-modal="true">
        <div class="flex items-center justify-between pb-3 border-b border-slate-100">
          <div>
            <h2 class="text-base font-heading font-semibold text-slate-900">Attach Active LMS Account</h2>
            <p class="text-xs text-slate-500">Associates an existing portal login with this verified guardian record.</p>
          </div>
          <button type="button" class="text-slate-400 hover:text-slate-600 p-1" @click="attachModalOpen = false">
            <UIcon name="i-lucide-x" class="w-5 h-5" />
          </button>
        </div>

        <div v-if="attachError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs">
          {{ attachError }}
        </div>

        <form class="space-y-4 text-xs" @submit.prevent="handleAttachAccount">
          <div>
            <label class="block font-semibold text-slate-700 mb-1">Select Active Account *</label>
            <select v-model="attachAccountId" required class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white">
              <option value="" disabled>Choose an active LMS account…</option>
              <option v-for="acc in accountsList" :key="acc.id" :value="acc.id">
                {{ acc.email }} ({{ acc.id.slice(0, 8) }}…)
              </option>
            </select>
            <p v-if="accountsLoading" class="text-[11px] text-slate-400 mt-1">Loading active accounts…</p>
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Administrative Assignment Notes *</label>
            <textarea
              v-model="attachNotes"
              rows="3"
              required
              minlength="5"
              placeholder="State the verifiable reason or proof for attaching this portal account…"
              class="w-full px-3 py-2 rounded-lg border border-slate-200"
            />
          </div>

          <div class="pt-3 border-t border-slate-100 flex justify-end gap-2">
            <UButton type="button" color="neutral" variant="ghost" @click="attachModalOpen = false">Cancel</UButton>
            <UButton type="submit" color="primary" :loading="attachSubmitting" class="bg-purple-600 text-white rounded-lg px-4">
              Confirm Attachment
            </UButton>
          </div>
        </form>
      </div>
    </div>

    <!-- ── Link Learner Modal ─────────────────────────────────────────────── -->
    <div v-if="linkModalOpen" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
      <div class="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-200 space-y-4" role="dialog" aria-modal="true">
        <div class="flex items-center justify-between pb-3 border-b border-slate-100">
          <div>
            <h2 class="text-base font-heading font-semibold text-slate-900">Link Child Learner Profile</h2>
            <p class="text-xs text-slate-500">Creates a pending relationship awaiting authority verification.</p>
          </div>
          <button type="button" class="text-slate-400 hover:text-slate-600 p-1" @click="linkModalOpen = false">
            <UIcon name="i-lucide-x" class="w-5 h-5" />
          </button>
        </div>

        <div v-if="linkError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs">
          {{ linkError }}
        </div>

        <form class="space-y-4 text-xs" @submit.prevent="handleCreateLink">
          <div>
            <label class="block font-semibold text-slate-700 mb-1">Select Learner *</label>
            <select v-model="linkForm.learner_profile_id" required class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white">
              <option value="" disabled>Choose a registered learner…</option>
              <option v-for="l in availableLearners" :key="l.id" :value="l.id">
                {{ l.first_name }} {{ l.last_name }} ({{ l.id.slice(0, 8) }}…)
              </option>
            </select>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Relationship</label>
              <select v-model="linkForm.relationship" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white">
                <option value="parent">Parent</option>
                <option value="legal_guardian">Legal Guardian</option>
                <option value="relative_caregiver">Relative Caregiver</option>
                <option value="institutional_sponsor">Institutional Sponsor</option>
                <option value="emergency_contact_only">Emergency Contact Only</option>
              </select>
            </div>
            <div>
              <label class="block font-semibold text-slate-700 mb-1">Authority Scope</label>
              <select v-model="linkForm.authority_scope" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white">
                <option value="full_legal_guardian">Full Legal Guardian</option>
                <option value="joint_custody">Joint Custody</option>
                <option value="emergency_only">Emergency Only</option>
                <option value="adult_learner_authorized">Adult Learner Authorized</option>
              </select>
            </div>
          </div>

          <div>
            <label class="inline-flex items-center gap-2 cursor-pointer">
              <input v-model="linkForm.is_primary_contact" type="checkbox" class="rounded border-slate-300 text-purple-600">
              <span class="font-medium text-slate-700">Primary Contact for Child</span>
            </label>
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Relationship Notes</label>
            <textarea v-model="linkForm.notes" rows="2" placeholder="Custody context, documentation reference…" class="w-full px-3 py-2 rounded-lg border border-slate-200" />
          </div>

          <div class="pt-3 border-t border-slate-100 flex justify-end gap-2">
            <UButton type="button" color="neutral" variant="ghost" @click="linkModalOpen = false">Cancel</UButton>
            <UButton type="submit" color="primary" :loading="linkSubmitting" class="bg-purple-600 text-white rounded-lg px-4">
              Create Pending Link
            </UButton>
          </div>
        </form>
      </div>
    </div>
  </AdminPageShell>
</template>
