<!--
  Application Review & Profile Matching Screen — /admin/applications/:id

  Responsibilities:
  1. Authoritative review of an individual student enrolment application.
  2. Submission facts inspection: learner demographics, guardian contacts, declaration version.
  3. Profile matching workflow: associates unmatched applications with permanent guardian & learner profiles.
  4. Inspection of signed legal documents, SHA-256 digests, and child-specific consent decisions.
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

const applicationId = String(route.params.id)

type ApplicationDetail = components['schemas']['AdminApplicationDetailResponse']
type GuardianSummary = components['schemas']['GuardianProfileResponse']
type LearnerSummary = components['schemas']['LearnerProfileResponse']
type PaginatedGuardians = components['schemas']['PaginatedGuardianListResponse']
type PaginatedLearners = components['schemas']['PaginatedLearnerListResponse']

const application = ref<ApplicationDetail | null>(null)
const loading = ref(true)
const fetchError = ref<string | null>(null)

// Matching modal & state
const matchModalOpen = ref(false)
const matchSubmitting = ref(false)
const matchError = ref<string | null>(null)
const selectedGuardianId = ref('')
const selectedLearnerId = ref('')
const matchingNotes = ref('')
const guardiansList = ref<GuardianSummary[]>([])
const learnersList = ref<LearnerSummary[]>([])
const loadingProfiles = ref(false)

async function fetchApplication() {
  loading.value = true
  fetchError.value = null
  try {
    const data = await $api<ApplicationDetail>(`/api/v1/admin/applications/${applicationId}`, {
      method: 'GET',
    })
    application.value = data
  } catch (err: unknown) {
    fetchError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to load application details.'
  } finally {
    loading.value = false
  }
}

async function openMatchModal() {
  selectedGuardianId.value = application.value?.matched_guardian_profile_id || ''
  selectedLearnerId.value = application.value?.matched_learner_profile_id || ''
  matchingNotes.value = ''
  matchError.value = null
  matchModalOpen.value = true
  loadingProfiles.value = true

  try {
    const [guardiansData, learnersData] = await Promise.all([
      $api<PaginatedGuardians>('/api/v1/admin/guardians?page_size=100', { method: 'GET' }),
      $api<PaginatedLearners>('/api/v1/admin/learners?page_size=100', { method: 'GET' }),
    ])
    guardiansList.value = guardiansData.items
    learnersList.value = learnersData.items
  } catch {
    matchError.value = 'Failed to load candidate profiles for matching.'
  } finally {
    loadingProfiles.value = false
  }
}

async function handleMatchProfiles() {
  if (!selectedGuardianId.value || !selectedLearnerId.value || !matchingNotes.value.trim()) return
  matchSubmitting.value = true
  matchError.value = null

  try {
    await $api(`/api/v1/admin/applications/${applicationId}/profile-match`, {
      method: 'POST',
      body: {
        guardian_profile_id: selectedGuardianId.value,
        learner_profile_id: selectedLearnerId.value,
        matching_notes: matchingNotes.value.trim(),
      },
    })
    matchModalOpen.value = false
    await fetchApplication()
  } catch (err: unknown) {
    matchError.value = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Failed to match application to profiles.'
  } finally {
    matchSubmitting.value = false
  }
}

onMounted(async () => {
  await fetchApplication()
})

useHead({
  title: computed(() => {
    if (!application.value) return 'Application Review — Jjenga Code Admin'
    return `${application.value.reference} — Application Review`
  }),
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
  <AdminPageShell dense>
    <!-- Breadcrumb back link -->
    <div class="flex items-center gap-2 text-xs">
      <NuxtLink to="/admin/applications" class="text-purple-600 hover:text-purple-700 font-semibold flex items-center gap-1">
        <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
        Back to Applications Inbox
      </NuxtLink>
    </div>

    <!-- Loading State -->
    <div v-if="loading" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-xs text-slate-400">
      Loading application review…
    </div>

    <!-- Error State -->
    <div v-else-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm">
      {{ fetchError }}
    </div>

    <!-- Application Detail Content -->
    <div v-else-if="application" class="space-y-6">
      <p class="text-xs text-slate-600 leading-relaxed rounded-xl border border-purple-100 bg-purple-50/70 px-4 py-3">
        Review this snapshot as evidence, not a ranking. Placement stays a human decision. A receipt confirms the application was recorded; it does not reserve a seat or imply a character score.
      </p>
      <!-- Profile Header Banner -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div class="space-y-1">
          <div class="flex items-center gap-3">
            <h1 class="text-xl font-heading font-bold text-slate-900 font-mono">
              {{ application.reference }}
            </h1>
            <span
              class="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold"
              :class="{
                'bg-indigo-50 text-indigo-700 border border-indigo-200': application.status === 'submitted',
                'bg-amber-50 text-amber-700 border border-amber-200': application.status === 'under_review',
                'bg-emerald-50 text-emerald-700 border border-emerald-200': application.status === 'admitted',
                'bg-slate-100 text-slate-600 border border-slate-200': application.status === 'waitlisted',
                'bg-rose-50 text-rose-700 border border-rose-200': application.status === 'rejected',
              }"
            >
              {{ application.status.replace('_', ' ') }}
            </span>
          </div>
          <p class="text-xs text-slate-500">
            Applying for: <strong class="text-slate-800">{{ application.program_title }}</strong>
          </p>
        </div>

        <div class="flex items-center gap-2 shrink-0">
          <UButton
            size="sm"
            color="primary"
            icon="i-lucide-user-check"
            class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg shadow-sm"
            @click="openMatchModal"
          >
            {{ application.matched_guardian_profile_id ? 'Rematch Profiles' : 'Match to Profiles' }}
          </UButton>
        </div>
      </div>

      <!-- Detail Grid: Candidate Facts & Guardian Contacts -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <!-- Learner Submission Facts -->
        <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
          <div class="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 class="text-sm font-heading font-semibold text-slate-900">Submitted Learner Information</h2>
            <span class="text-xs text-purple-700 bg-purple-50 px-2.5 py-0.5 rounded-full font-semibold">
              Candidate
            </span>
          </div>

          <div class="grid grid-cols-2 gap-3 text-xs">
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Learner Full Name</span>
              <span class="font-semibold text-slate-900">{{ application.learner_name }}</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Calculated Age</span>
              <span class="font-semibold text-slate-900">{{ application.learner_age_years }} years</span>
            </div>
          </div>

          <div v-if="application.notes" class="p-3 rounded-xl bg-slate-50 border border-slate-100 text-xs">
            <span class="text-slate-400 block mb-0.5">Special Notes / Needs</span>
            <p class="text-slate-700 whitespace-pre-wrap">{{ application.notes }}</p>
          </div>
        </div>

        <!-- Guardian Submission Facts -->
        <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
          <div class="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 class="text-sm font-heading font-semibold text-slate-900">Submitted Guardian Contact</h2>
            <span class="text-xs text-slate-600 bg-slate-100 px-2.5 py-0.5 rounded-full font-medium">
              Applicant
            </span>
          </div>

          <div class="grid grid-cols-2 gap-3 text-xs">
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Guardian Name</span>
              <span class="font-semibold text-slate-900">{{ application.guardian_name }}</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Relationship</span>
              <span class="font-semibold capitalize text-slate-900">{{ application.guardian_relationship }}</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Email</span>
              <span class="font-semibold text-slate-900">{{ application.guardian_email }}</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span class="text-slate-400 block mb-0.5">Telephone</span>
              <span class="font-semibold text-slate-900">{{ application.guardian_phone || '—' }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- ── Profile Matching Status Card ──────────────────────────────────── -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
        <div class="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h2 class="text-base font-heading font-semibold text-slate-900">
              Permanent Profile Association
            </h2>
            <p class="text-xs text-slate-500">
              Links this admission submission to verified database identity records.
            </p>
          </div>
          <span
            class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold"
            :class="application.matched_guardian_profile_id && application.matched_learner_profile_id
              ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
              : 'bg-amber-50 text-amber-700 border border-amber-200'"
          >
            {{ application.matched_guardian_profile_id && application.matched_learner_profile_id ? 'Fully Matched' : 'Pending Profile Match' }}
          </span>
        </div>

        <div v-if="application.matched_guardian && application.matched_learner" class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <!-- Matched Guardian Card -->
          <div class="p-4 rounded-xl border border-slate-200 bg-slate-50 flex items-center justify-between">
            <div>
              <span class="text-[10px] font-semibold uppercase text-slate-400 block">Matched Guardian Profile</span>
              <span class="text-sm font-bold text-slate-900 block">{{ application.matched_guardian.full_name }}</span>
              <span class="text-xs text-slate-500">{{ application.matched_guardian.email }}</span>
            </div>
            <NuxtLink :to="`/admin/guardians/${application.matched_guardian.id}`">
              <UButton size="xs" color="neutral" variant="outline" class="bg-white">
                View Guardian →
              </UButton>
            </NuxtLink>
          </div>

          <!-- Matched Learner Card -->
          <div class="p-4 rounded-xl border border-slate-200 bg-slate-50 flex items-center justify-between">
            <div>
              <span class="text-[10px] font-semibold uppercase text-slate-400 block">Matched Learner Profile</span>
              <span class="text-sm font-bold text-slate-900 block">{{ application.matched_learner.full_name }}</span>
              <span class="text-xs text-slate-500">{{ application.matched_learner.preferred_name ? `"${application.matched_learner.preferred_name}"` : 'Learner record' }}</span>
            </div>
            <NuxtLink :to="`/admin/learners/${application.matched_learner.id}`">
              <UButton size="xs" color="neutral" variant="outline" class="bg-white">
                View Learner →
              </UButton>
            </NuxtLink>
          </div>
        </div>

        <div v-else class="p-4 rounded-xl border border-amber-200 bg-amber-50/50 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
          <div class="space-y-0.5">
            <strong class="text-amber-900 block">Application Has Not Been Linked</strong>
            <p class="text-amber-700">
              Match this submission to an existing guardian & learner profile, or create new profiles in the directories first.
            </p>
          </div>
          <UButton size="sm" color="primary" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg shrink-0" @click="openMatchModal">
            Match Now
          </UButton>
        </div>
      </div>

      <!-- ── Legal Documents & Declarations Accepted ──────────────────────── -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
        <div>
          <h2 class="text-base font-heading font-semibold text-slate-900">
            Legal Document Acceptances ({{ application.document_acceptances?.length || 0 }})
          </h2>
          <p class="text-xs text-slate-500">
            Immutable log of terms, privacy notices, and enrolment declarations acknowledged at submission.
          </p>
        </div>

        <div v-if="!application.document_acceptances || application.document_acceptances.length === 0" class="py-6 text-center text-slate-400 text-xs">
          No document acceptances recorded.
        </div>

        <div v-else class="overflow-x-auto">
          <table class="w-full text-left text-xs text-slate-600">
            <thead class="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider font-semibold border-b border-slate-200">
              <tr>
                <th class="py-2.5 px-3">Document Title</th>
                <th class="py-2.5 px-3">Type</th>
                <th class="py-2.5 px-3">Accepted At</th>
                <th class="py-2.5 px-3">Content SHA-256 Digest</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="da in application.document_acceptances" :key="da.id" class="hover:bg-slate-50/80">
                <td class="py-3 px-3 font-semibold text-slate-900">
                  {{ da.document_title || da.document_slug }}
                </td>
                <td class="py-3 px-3 capitalize text-slate-600">
                  {{ da.document_type?.replace(/_/g, ' ') }}
                </td>
                <td class="py-3 px-3 text-slate-600">
                  {{ formatDateTime(da.accepted_at) }}
                </td>
                <td class="py-3 px-3 font-mono text-[11px] text-slate-500 truncate max-w-xs">
                  {{ da.content_sha256 }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- ── Consents Recorded at Submission ──────────────────────────────── -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
        <div>
          <h2 class="text-base font-heading font-semibold text-slate-900">
            Child Consent Decisions ({{ application.consents?.length || 0 }})
          </h2>
          <p class="text-xs text-slate-500">
            Explicit decisions recorded for this child at the time of application submission.
          </p>
        </div>

        <div v-if="!application.consents || application.consents.length === 0" class="py-6 text-center text-slate-400 text-xs">
          No child consent decisions were bound to this application.
        </div>

        <div v-else class="overflow-x-auto">
          <table class="w-full text-left text-xs text-slate-600">
            <thead class="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider font-semibold border-b border-slate-200">
              <tr>
                <th class="py-2.5 px-3">Purpose Code</th>
                <th class="py-2.5 px-3">Status</th>
                <th class="py-2.5 px-3">Recorded At</th>
                <th class="py-2.5 px-3">Document Version ID</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="c in application.consents" :key="c.id" class="hover:bg-slate-50/80">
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
                <td class="py-3 px-3 font-mono text-[10px] text-slate-500">
                  {{ c.document_version_id }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- ── Match Profiles Modal ───────────────────────────────────────────── -->
    <div v-if="matchModalOpen" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
      <div class="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl border border-slate-200 space-y-4" role="dialog" aria-modal="true">
        <div class="flex items-center justify-between pb-3 border-b border-slate-100">
          <div>
            <h2 class="text-base font-heading font-semibold text-slate-900">Match Application to Profiles</h2>
            <p class="text-xs text-slate-500">
              Application: {{ application?.reference }} ({{ application?.learner_name }})
            </p>
          </div>
          <button type="button" class="text-slate-400 hover:text-slate-600 p-1" @click="matchModalOpen = false">
            <UIcon name="i-lucide-x" class="w-5 h-5" />
          </button>
        </div>

        <div v-if="matchError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs">
          {{ matchError }}
        </div>

        <div v-if="loadingProfiles" class="py-6 text-center text-slate-400 text-xs">
          Loading candidate profiles…
        </div>

        <form v-else class="space-y-4 text-xs" @submit.prevent="handleMatchProfiles">
          <div>
            <label class="block font-semibold text-slate-700 mb-1">Select Guardian Profile</label>
            <select v-model="selectedGuardianId" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white" required>
              <option value="" disabled>Choose existing guardian…</option>
              <option v-for="g in guardiansList" :key="g.id" :value="g.id">
                {{ g.full_name }} ({{ g.email }})
              </option>
            </select>
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Select Learner Profile</label>
            <select v-model="selectedLearnerId" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white" required>
              <option value="" disabled>Choose existing learner…</option>
              <option v-for="l in learnersList" :key="l.id" :value="l.id">
                {{ l.full_name }} ({{ l.preferred_name ? `"${l.preferred_name}"` : '' }} {{ l.date_of_birth ? `DOB: ${l.date_of_birth}` : '' }})
              </option>
            </select>
          </div>

          <div>
            <label class="block font-semibold text-slate-700 mb-1">Matching Rationale / Audit Notes</label>
            <textarea
              v-model="matchingNotes"
              rows="2"
              class="w-full px-3 py-2 rounded-lg border border-slate-200"
              placeholder="e.g. Matched verified applicant email and phone with existing family records..."
              required
            />
          </div>

          <div class="flex items-center justify-end gap-2 pt-3 border-t border-slate-100">
            <UButton size="sm" color="neutral" variant="outline" class="rounded-lg" @click="matchModalOpen = false">
              Cancel
            </UButton>
            <UButton size="sm" color="primary" type="submit" :loading="matchSubmitting" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg">
              Confirm Matching
            </UButton>
          </div>
        </form>
      </div>
    </div>
  </AdminPageShell>
</template>
