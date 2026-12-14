<!--
  Application Review & Profile Matching Screen — /admin/applications/:id

  Responsibilities:
  1. Authoritative review of an individual student enrolment application.
  2. Submission facts inspection: learner demographics, guardian contacts, declaration version.
  3. Profile matching workflow: associates unmatched applications with permanent guardian & learner profiles.
  4. Inspection of signed legal documents, SHA-256 digests, and child-specific consent decisions.
  5. Admissions review decision (under review, approved, rejected, withdrawn) with audit notes.
     Approval records the admission only; it never creates a class enrolment.
  6. Class placement: once approved, enrol the learner in a class of the program. Over class or
     program capacity, the administrator must record a reason before the enrolment is accepted.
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
type ReviewDecisionResponse = components['schemas']['ApplicationReviewDecisionResponse']
type ReviewDecision = components['schemas']['RecordApplicationReviewDecisionRequest']['decision']
type ClassListing = components['schemas']['ProgramClassListResponse']
type Enrolment = components['schemas']['EnrolmentResponse']
type EnrolmentList = components['schemas']['EnrolmentListResponse']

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

// Admissions review decision state
const REVIEW_OPTIONS: { value: ReviewDecision; label: string; hint: string }[] = [
  { value: 'under_review', label: 'Under review', hint: 'Mark that a reviewer has picked this application up.' },
  { value: 'approved', label: 'Approve admission', hint: 'Records the admission. It does not create a class enrolment.' },
  { value: 'rejected', label: 'Reject', hint: 'Declines placement for this application.' },
  { value: 'withdrawn', label: 'Withdraw', hint: 'Closes the application. No further decisions can be recorded on it.' },
]
const reviewDecision = ref<ReviewDecision | ''>('')
const reviewNotes = ref('')
const reviewSubmitting = ref(false)
const reviewError = ref<string | null>(null)
const reviewNotice = ref<string | null>(null)

const isFullyMatched = computed(() =>
  Boolean(application.value?.matched_guardian_profile_id && application.value?.matched_learner_profile_id),
)
const isClosed = computed(() => application.value?.status === 'withdrawn')
const availableReviewOptions = computed(() =>
  REVIEW_OPTIONS.filter(option => option.value !== application.value?.status),
)
const selectedReviewHint = computed(() =>
  REVIEW_OPTIONS.find(option => option.value === reviewDecision.value)?.hint ?? '',
)
const approvalBlocked = computed(() => reviewDecision.value === 'approved' && !isFullyMatched.value)
const canSubmitReview = computed(() =>
  Boolean(reviewDecision.value)
  && reviewNotes.value.trim().length >= 5
  && !approvalBlocked.value
  && !reviewSubmitting.value,
)

function errorDetail(err: unknown, fallback: string): string {
  return (err as { data?: { detail?: string }; message?: string })?.data?.detail
    || (err as { message?: string })?.message
    || fallback
}

async function handleReviewDecision() {
  if (!application.value || !reviewDecision.value || !canSubmitReview.value) return
  reviewSubmitting.value = true
  reviewError.value = null
  reviewNotice.value = null
  try {
    const result = await $api<ReviewDecisionResponse>(
      `/api/v1/admin/applications/${applicationId}/review-decision`,
      {
        method: 'POST',
        body: {
          decision: reviewDecision.value,
          expected_status: application.value.status,
          decision_notes: reviewNotes.value.trim(),
        },
      },
    )
    reviewNotice.value = result.status === 'approved'
      ? 'Admission approved. No enrolment was created; enrolment is a separate step.'
      : `Decision recorded: ${result.status.replace('_', ' ')}.`
    reviewDecision.value = ''
    reviewNotes.value = ''
    await fetchApplication()
  } catch (err: unknown) {
    const statusCode = (err as { statusCode?: number; status?: number })?.statusCode
      ?? (err as { status?: number })?.status
    if (statusCode === 409) {
      reviewError.value = 'Someone else changed this application while you were reviewing it. The latest status has been reloaded; check it and decide again.'
      await fetchApplication()
    } else {
      reviewError.value = errorDetail(err, 'Failed to record the review decision.')
    }
  } finally {
    reviewSubmitting.value = false
  }
}

// Class placement state
const classListing = ref<ClassListing | null>(null)
const placement = ref<Enrolment | null>(null)
const placementLoading = ref(false)
const placementError = ref<string | null>(null)
const placementNotice = ref<string | null>(null)
const selectedClassId = ref('')
const placementNotes = ref('')
const capacityWarning = ref<string | null>(null)
const overrideReason = ref('')
const enrolling = ref(false)

const enrollableClasses = computed(() => classListing.value?.items.filter(c => c.accepts_enrolments) ?? [])
const selectedClass = computed(() => enrollableClasses.value.find(c => c.id === selectedClassId.value) ?? null)
const selectedIsFull = computed(() => Boolean(selectedClass.value?.is_full || classListing.value?.program_is_full))
const canEnrol = computed(() =>
  Boolean(selectedClassId.value)
  && !enrolling.value
  && (!capacityWarning.value || overrideReason.value.trim().length >= 5),
)

async function fetchPlacement() {
  if (!application.value || application.value.status !== 'approved') {
    classListing.value = null
    placement.value = null
    return
  }
  placementLoading.value = true
  placementError.value = null
  try {
    const [classes, enrolments] = await Promise.all([
      $api<ClassListing>(`/api/v1/admin/programs/${application.value.program_id}/classes`, { method: 'GET' }),
      $api<EnrolmentList>('/api/v1/admin/enrolments', { method: 'GET', params: { application_id: applicationId } }),
    ])
    classListing.value = classes
    placement.value = enrolments.items[0] ?? null
  } catch (err: unknown) {
    placementError.value = errorDetail(err, 'Failed to load classes for this program.')
  } finally {
    placementLoading.value = false
  }
}

function onClassChange() {
  capacityWarning.value = null
  overrideReason.value = ''
  placementError.value = null
}

async function handleEnrol() {
  if (!canEnrol.value) return
  enrolling.value = true
  placementError.value = null
  placementNotice.value = null
  try {
    const result = await $api<Enrolment>(`/api/v1/admin/applications/${applicationId}/enrolment`, {
      method: 'POST',
      body: {
        class_id: selectedClassId.value,
        notes: placementNotes.value.trim() || null,
        capacity_override_reason: capacityWarning.value ? overrideReason.value.trim() : null,
      },
    })
    placement.value = result
    placementNotice.value = `${result.learner_name ?? 'The learner'} is enrolled in ${result.class_name ?? 'the class'}.`
    capacityWarning.value = null
    overrideReason.value = ''
    placementNotes.value = ''
    await fetchPlacement()
  } catch (err: unknown) {
    const data = (err as { data?: { title?: string; detail?: string } })?.data
    if (data?.title === 'Capacity Reached') {
      capacityWarning.value = data.detail ?? 'This class or program is full.'
    } else {
      placementError.value = errorDetail(err, 'Failed to enrol the learner.')
    }
  } finally {
    enrolling.value = false
  }
}

async function fetchApplication() {
  loading.value = true
  fetchError.value = null
  try {
    const data = await $api<ApplicationDetail>(`/api/v1/admin/applications/${applicationId}`, {
      method: 'GET',
    })
    application.value = data
    void fetchPlacement()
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
                'bg-emerald-50 text-emerald-700 border border-emerald-200': application.status === 'approved',
                'bg-slate-100 text-slate-600 border border-slate-200': application.status === 'withdrawn',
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

      <!-- ── Admissions Review Decision ───────────────────────────────────── -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4" data-testid="admissions-review">
        <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2 border-b border-slate-100 pb-3">
          <div>
            <h2 class="text-base font-heading font-semibold text-slate-900">
              Admissions Review Decision
            </h2>
            <p class="text-xs text-slate-500">
              A person records the decision. Approving admits the learner to this program but does not create a class enrolment.
            </p>
          </div>
          <dl class="text-[11px] text-slate-500 sm:text-right shrink-0 space-y-0.5">
            <div><dt class="inline">Last reviewed:</dt> <dd class="inline font-semibold text-slate-700">{{ formatDateTime(application.reviewed_at) }}</dd></div>
            <div v-if="application.admitted_at">
              <dt class="inline">Admitted:</dt> <dd class="inline font-semibold text-emerald-700">{{ formatDateTime(application.admitted_at) }}</dd>
            </div>
          </dl>
        </div>

        <div v-if="reviewNotice" class="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs" role="status">
          {{ reviewNotice }}
        </div>
        <div v-if="reviewError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs" role="alert">
          {{ reviewError }}
        </div>

        <div v-if="isClosed" class="p-3 rounded-lg bg-slate-50 border border-slate-200 text-slate-600 text-xs">
          This application was withdrawn and is closed. If the family returns, they submit a new application.
        </div>

        <form v-else class="space-y-3 text-xs" data-testid="review-decision-form" @submit.prevent="handleReviewDecision">
          <fieldset>
            <legend class="block font-semibold text-slate-700 mb-1.5">Decision</legend>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
              <label
                v-for="option in availableReviewOptions"
                :key="option.value"
                class="flex items-center gap-2 px-3 py-2 rounded-lg border cursor-pointer"
                :class="reviewDecision === option.value
                  ? 'border-purple-500 bg-purple-50 text-purple-900'
                  : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300'"
              >
                <input
                  v-model="reviewDecision"
                  type="radio"
                  name="review-decision"
                  :value="option.value"
                  class="accent-purple-600"
                >
                <span class="font-semibold">{{ option.label }}</span>
              </label>
            </div>
            <p v-if="selectedReviewHint" class="mt-1.5 text-slate-500">{{ selectedReviewHint }}</p>
          </fieldset>

          <div v-if="approvalBlocked" class="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-800">
            Match this application to a guardian and a learner profile before approving it.
            <button type="button" class="font-semibold underline ml-1" @click="openMatchModal">Match now</button>
          </div>

          <div>
            <label for="review-notes" class="block font-semibold text-slate-700 mb-1">Decision notes (kept in the audit trail)</label>
            <textarea
              id="review-notes"
              v-model="reviewNotes"
              rows="3"
              maxlength="1000"
              class="w-full px-3 py-2 rounded-lg border border-slate-200"
              placeholder="What you checked and why you reached this decision (at least 5 characters)."
            />
          </div>

          <div class="flex items-center justify-end pt-1">
            <UButton
              size="sm"
              color="primary"
              type="submit"
              :loading="reviewSubmitting"
              :disabled="!canSubmitReview"
              class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg"
            >
              Record Decision
            </UButton>
          </div>
        </form>

        <div class="pt-2">
          <h3 class="text-xs font-semibold text-slate-700 mb-2">Review history ({{ application.review_history?.length || 0 }})</h3>
          <p v-if="!application.review_history || application.review_history.length === 0" class="text-xs text-slate-400">
            No review decisions recorded yet.
          </p>
          <ol v-else class="space-y-2" data-testid="review-history">
            <li
              v-for="(event, index) in application.review_history"
              :key="`${event.occurred_at}-${index}`"
              class="p-3 rounded-xl bg-slate-50 border border-slate-100 text-xs"
            >
              <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
                <span class="font-semibold text-slate-900 capitalize">{{ event.from_status.replace('_', ' ') }}</span>
                <UIcon name="i-lucide-arrow-right" class="w-3 h-3 text-slate-400" />
                <span class="font-semibold text-slate-900 capitalize">{{ event.to_status.replace('_', ' ') }}</span>
                <span class="text-slate-400 ml-auto">{{ formatDateTime(event.occurred_at) }}</span>
              </div>
              <p class="mt-1 text-slate-600 whitespace-pre-wrap">{{ event.notes }}</p>
            </li>
          </ol>
        </div>
      </div>

      <!-- ── Class Placement ──────────────────────────────────────────────── -->
      <div
        v-if="application.status === 'approved' || placement"
        class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4"
        data-testid="class-placement"
      >
        <div class="border-b border-slate-100 pb-3">
          <h2 class="text-base font-heading font-semibold text-slate-900">Class Placement</h2>
          <p class="text-xs text-slate-500">
            Enrol the admitted learner in a class of {{ application.program_title }}. This gives them a seat; the admission decision above stays as it is.
          </p>
        </div>

        <div v-if="placementNotice" class="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs" role="status">
          {{ placementNotice }}
        </div>
        <div v-if="placementError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs" role="alert">
          {{ placementError }}
        </div>

        <p v-if="placementLoading" class="text-xs text-slate-400">Loading classes…</p>

        <div v-else-if="placement" class="p-4 rounded-xl border border-slate-200 bg-slate-50 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
          <div class="space-y-0.5">
            <span class="text-[10px] font-semibold uppercase text-slate-400 block">Enrolled in</span>
            <span class="text-sm font-bold text-slate-900 block">{{ placement.class_name }}</span>
            <span class="text-slate-500 capitalize">Status: {{ placement.status }} · since {{ formatDateTime(placement.enrolled_at) }}</span>
            <span v-if="placement.capacity_override_reason" class="block text-amber-700">Enrolled over capacity: {{ placement.capacity_override_reason }}</span>
            <span v-if="placement.withdrawal_reason" class="block text-slate-500">Withdrawn: {{ placement.withdrawal_reason }}</span>
          </div>
          <NuxtLink :to="`/admin/classes/${placement.class_id}`">
            <UButton size="xs" color="neutral" variant="outline" class="bg-white">View class →</UButton>
          </NuxtLink>
        </div>

        <div v-else-if="classListing && enrollableClasses.length === 0" class="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-xs">
          This program has no open classes yet.
          <NuxtLink :to="`/admin/programs/${application.program_id}/classes`" class="font-semibold underline ml-1">Create a class</NuxtLink>
        </div>

        <form v-else-if="classListing" class="space-y-3 text-xs" data-testid="enrol-form" @submit.prevent="handleEnrol">
          <div>
            <label for="placement-class" class="block font-semibold text-slate-700 mb-1">Class</label>
            <select id="placement-class" v-model="selectedClassId" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white" @change="onClassChange">
              <option value="" disabled>Choose a class…</option>
              <option v-for="c in enrollableClasses" :key="c.id" :value="c.id">
                {{ c.name }} — {{ c.capacity ? `${c.active_enrolment_count}/${c.capacity} seats` : `${c.active_enrolment_count} enrolled` }}{{ c.is_full ? ' (full)' : '' }}
              </option>
            </select>
            <p v-if="selectedClass && selectedIsFull && !capacityWarning" class="mt-1 text-amber-700">
              {{ selectedClass.is_full ? 'This class is full.' : 'The program is full.' }} You'll be asked for a reason to enrol over capacity.
            </p>
          </div>

          <div>
            <label for="placement-notes" class="block font-semibold text-slate-700 mb-1">Notes for the class (optional)</label>
            <input id="placement-notes" v-model="placementNotes" maxlength="1000" class="w-full px-3 py-2 rounded-lg border border-slate-200" placeholder="e.g. Bring own laptop">
          </div>

          <div v-if="capacityWarning" class="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 space-y-2" role="alert">
            <p class="font-semibold">{{ capacityWarning }}</p>
            <label for="override-reason" class="block font-semibold">Reason for enrolling over capacity (kept in the audit trail)</label>
            <textarea id="override-reason" v-model="overrideReason" rows="2" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-amber-300 bg-white" placeholder="At least 5 characters, e.g. sibling already in this group" />
          </div>

          <div class="flex justify-end">
            <UButton size="sm" color="primary" type="submit" :loading="enrolling" :disabled="!canEnrol" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg">
              {{ capacityWarning ? 'Enrol over capacity' : 'Enrol in class' }}
            </UButton>
          </div>
        </form>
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
