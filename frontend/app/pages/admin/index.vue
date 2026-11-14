<!--
  Authoritative Administrator Portal Dashboard — /admin

  Responsibilities:
  1. Displays authoritative metrics: total applications, submitted applications,
     learner profiles, guardian profiles, and admitted enrolments.
  2. Surfaces pending authority verification alerts and recent application inbox items.
  3. Provides quick shortcuts to family management and application review workflows.
  4. Confirms active administrator session posture and AAL2 assurance standing.
-->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { useAuthSessionStore } from '~/stores/authSession'

definePageMeta({
  layout: 'admin',
})

useHead({
  title: 'Dashboard Overview — Jjenga Code Admin',
})

const { $api } = useNuxtApp()
const router = useRouter()
const auth = useAuthSessionStore()

type OverviewMetrics = components['schemas']['AdminOverviewMetricsResponse']

const metrics = ref<OverviewMetrics | null>(null)
const loading = ref(true)
const fetchError = ref<string | null>(null)

async function loadMetrics() {
  loading.value = true
  fetchError.value = null
  try {
    const data = await $api<OverviewMetrics>('/api/v1/admin/overview', { method: 'GET' })
    metrics.value = data
  } catch (err: unknown) {
    const message = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Unable to load dashboard metrics. Persistence may be temporarily unavailable.'
    fetchError.value = message
  } finally {
    loading.value = false
  }
}

async function handleSignOutGlobal() {
  await auth.signOut($api, 'global')
  await router.push('/sign-in')
}

onMounted(async () => {
  if (!auth.currentUser) {
    try {
      await auth.fetchCurrentUser($api)
    } catch {
      // unauthenticated visitor
    }
  }
  if (auth.isActiveAdminWithAal2) {
    if (!auth.adminEntry) {
      try {
        await auth.fetchAdminEntry($api)
      } catch {
        // failed entry
      }
    }
    await loadMetrics()
  }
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
  <div>
    <!-- Fail-closed access denied gate for unauthenticated or non-AAL2 visitors -->
    <div
      v-if="!auth.isActiveAdminWithAal2"
      data-testid="admin-access-denied"
    class="p-8 max-w-lg mx-auto bg-white rounded-2xl border border-rose-200 shadow-sm space-y-4 text-center my-12"
  >
    <div class="w-12 h-12 rounded-full bg-rose-50 text-rose-600 flex items-center justify-center mx-auto">
      <UIcon name="i-lucide-shield-alert" class="w-6 h-6" />
    </div>
    <h2 class="text-lg font-heading font-bold text-slate-900">Administrator access required</h2>
    <p class="text-xs text-slate-600">
      You must be authenticated with verified AAL2 multi-factor credentials to access the administration portal.
    </p>
    <div class="pt-2">
      <NuxtLink to="/sign-in">
        <UButton color="primary" class="bg-purple-600 text-white rounded-lg">Sign in to your account</UButton>
      </NuxtLink>
    </div>
  </div>

  <div v-else data-testid="admin-portal-ready" class="space-y-8 max-w-7xl mx-auto">
    <!-- Welcome Header -->
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        <div class="flex items-center gap-3">
          <h1 class="text-2xl sm:text-3xl font-heading font-bold text-slate-900 tracking-tight">
            Administrator Dashboard
          </h1>
          <span
            data-testid="admin-mfa-badge"
            class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200"
          >
            <UIcon name="i-lucide-shield-check" class="w-3.5 h-3.5" />
            MFA aal2 verified
          </span>
        </div>
        <p class="text-sm text-slate-500 mt-1">
          Real-time institutional metrics, admissions inbox, and family profile workflows.
        </p>
      </div>
      <div class="flex items-center gap-2">
        <UButton
          data-testid="admin-sign-out-global"
          size="sm"
          color="neutral"
          variant="outline"
          icon="i-lucide-log-out"
          class="rounded-lg text-slate-700 bg-white"
          @click="handleSignOutGlobal"
        >
          Sign out
        </UButton>
        <UButton
          size="sm"
          color="neutral"
          variant="outline"
          icon="i-lucide-refresh-cw"
          :loading="loading"
          class="rounded-lg text-slate-700 bg-white"
          @click="loadMetrics"
        >
          Refresh
        </UButton>
        <NuxtLink to="/admin/applications">
          <UButton
            size="sm"
            color="primary"
            icon="i-lucide-inbox"
            class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg shadow-sm"
          >
            Review Applications
          </UButton>
        </NuxtLink>
      </div>
    </div>

    <!-- Milestone Notice -->
    <div
      data-testid="admin-milestone-notice"
      class="p-4 rounded-2xl bg-indigo-50/60 border border-indigo-100 text-xs text-indigo-900 flex items-start gap-3"
    >
      <UIcon name="i-lucide-info" class="w-4 h-4 text-indigo-600 shrink-0 mt-0.5" />
      <p>
        {{ auth.adminEntry?.notice || 'Application review and invitation management workflows are scheduled for the next milestone.' }}
      </p>
    </div>

    <!-- Error state -->
    <div
      v-if="fetchError"
      class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm flex items-start gap-3"
    >
      <UIcon name="i-lucide-alert-circle" class="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
      <div>
        <p class="font-semibold">Metrics Unavailable</p>
        <p class="text-xs text-rose-700 mt-0.5">{{ fetchError }}</p>
      </div>
    </div>

    <!-- Loading skeleton -->
    <div v-if="loading && !metrics" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
      <div v-for="i in 4" :key="i" class="h-32 bg-white rounded-2xl border border-slate-200/80 animate-pulse p-6" />
    </div>

    <!-- ── Key Metrics Cards ──────────────────────────────────────────────── -->
    <div v-else-if="metrics" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
      <!-- Total Applications -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs hover:border-slate-300 transition-colors">
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">Applications</span>
          <div class="w-9 h-9 rounded-xl bg-purple-50 text-purple-600 flex items-center justify-center">
            <UIcon name="i-lucide-inbox" class="w-5 h-5" />
          </div>
        </div>
        <div class="mt-4 flex items-baseline gap-2">
          <span class="text-3xl font-heading font-bold text-slate-900">{{ metrics.applications_count }}</span>
          <span
            v-if="metrics.submitted_applications_count > 0"
            class="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-amber-50 text-amber-800 border border-amber-200"
          >
            {{ metrics.submitted_applications_count }} new
          </span>
        </div>
        <div class="mt-3 text-xs text-slate-500 flex items-center justify-between">
          <span>Submitted & reviewed</span>
          <NuxtLink to="/admin/applications" class="text-purple-600 hover:text-purple-700 font-medium">View inbox →</NuxtLink>
        </div>
      </div>

      <!-- Learner Profiles -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs hover:border-slate-300 transition-colors">
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">Learner profiles</span>
          <div class="w-9 h-9 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
            <UIcon name="i-lucide-graduation-cap" class="w-5 h-5" />
          </div>
        </div>
        <div class="mt-4 flex items-baseline gap-2">
          <span class="text-3xl font-heading font-bold text-slate-900">{{ metrics.learner_profiles_count }}</span>
        </div>
        <div class="mt-3 text-xs text-slate-500 flex items-center justify-between">
          <span>Permanent identity profiles</span>
          <NuxtLink to="/admin/learners" class="text-blue-600 hover:text-blue-700 font-medium">Manage learners →</NuxtLink>
        </div>
      </div>

      <!-- Guardian Profiles -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs hover:border-slate-300 transition-colors">
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">Guardian profiles</span>
          <div class="w-9 h-9 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
            <UIcon name="i-lucide-users" class="w-5 h-5" />
          </div>
        </div>
        <div class="mt-4 flex items-baseline gap-2">
          <span class="text-3xl font-heading font-bold text-slate-900">{{ metrics.guardian_profiles_count }}</span>
        </div>
        <div class="mt-3 text-xs text-slate-500 flex items-center justify-between">
          <span>Permanent parent profiles</span>
          <NuxtLink to="/admin/guardians" class="text-indigo-600 hover:text-indigo-700 font-medium">Manage guardians →</NuxtLink>
        </div>
      </div>

      <!-- Approved applications (Admitted) -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs hover:border-slate-300 transition-colors">
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">Approved applications</span>
          <div class="w-9 h-9 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
            <UIcon name="i-lucide-check-circle" class="w-5 h-5" />
          </div>
        </div>
        <div class="mt-4 flex items-baseline gap-2">
          <span class="text-3xl font-heading font-bold text-slate-900">{{ metrics.enrolments_count }}</span>
        </div>
        <div class="mt-3 text-xs text-slate-500 flex items-center justify-between">
          <span>Approved candidate submissions</span>
          <NuxtLink to="/admin/programs" class="text-emerald-600 hover:text-emerald-700 font-medium">View programs →</NuxtLink>
        </div>
      </div>
    </div>

    <!-- ── Attention Alerts (e.g. Pending Authority Checks) ───────────────── -->
    <div
      v-if="metrics && metrics.pending_verifications_count > 0"
      class="p-4 rounded-2xl bg-amber-50/80 border border-amber-200/80 text-amber-900 flex items-center justify-between gap-4"
    >
      <div class="flex items-center gap-3">
        <div class="w-8 h-8 rounded-lg bg-amber-100 flex items-center justify-center text-amber-700 shrink-0">
          <UIcon name="i-lucide-shield-alert" class="w-5 h-5" />
        </div>
        <div>
          <p class="text-sm font-semibold">
            {{ metrics.pending_verifications_count }} Guardian Relationship(s) Pending Administrative Review
          </p>
          <p class="text-xs text-amber-700">
            Unverified links cannot access minor learner records or authorize pickups until an explicit decision is recorded.
          </p>
        </div>
      </div>
      <NuxtLink to="/admin/guardians">
        <UButton size="xs" color="neutral" class="bg-white hover:bg-amber-100 text-amber-900 border border-amber-300 rounded-lg">
          Review Links
        </UButton>
      </NuxtLink>
    </div>

    <!-- ── Main Grid: Recent Applications & System Posture ───────────────── -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <!-- Recent Applications Table -->
      <div class="lg:col-span-2 bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
        <div class="flex items-center justify-between">
          <div>
            <h2 class="text-base font-heading font-semibold text-slate-900">Recent Applications</h2>
            <p class="text-xs text-slate-500">Latest submissions awaiting admissions review or profile matching.</p>
          </div>
          <NuxtLink to="/admin/applications" class="text-xs font-semibold text-purple-600 hover:text-purple-700">
            View All ({{ metrics?.applications_count ?? 0 }}) →
          </NuxtLink>
        </div>

        <div v-if="!metrics?.recent_applications.length" class="py-12 text-center text-slate-400 text-xs">
          No applications have been submitted yet.
        </div>

        <div v-else>
          <!-- Mobile view: cards ensuring status and review link are immediately visible -->
          <div class="space-y-3 sm:hidden" data-testid="recent-applications-mobile">
            <div
              v-for="app in metrics.recent_applications"
              :key="app.id"
              class="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 space-y-2.5"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="font-mono text-xs font-bold text-slate-900">
                  {{ app.reference }}
                </span>
                <span
                  class="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium capitalize shrink-0"
                  :class="{
                    'bg-amber-50 text-amber-700 border border-amber-200': app.status === 'submitted',
                    'bg-blue-50 text-blue-700 border border-blue-200': app.status === 'under_review',
                    'bg-emerald-50 text-emerald-700 border border-emerald-200': app.status === 'admitted',
                    'bg-slate-100 text-slate-600': app.status === 'waitlisted' || app.status === 'rejected',
                  }"
                >
                  {{ app.status.replace('_', ' ') }}
                </span>
              </div>
              <div class="text-xs text-slate-700">
                <p class="font-semibold text-slate-900">
                  {{ app.learner_name }}
                  <span class="text-slate-400 font-normal">({{ app.learner_age_years }}y)</span>
                </p>
                <p class="text-slate-500 text-[11px] truncate mt-0.5" :title="app.program_title">
                  {{ app.program_title }}
                </p>
              </div>
              <div class="flex items-center justify-between pt-2 border-t border-slate-200/60 text-[11px]">
                <span class="text-slate-400">
                  {{ formatDateTime(app.submitted_at) }}
                </span>
                <NuxtLink :to="`/admin/applications/${app.id}`">
                  <UButton size="xs" color="primary" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg px-2.5 py-1">
                    Review →
                  </UButton>
                </NuxtLink>
              </div>
            </div>
          </div>

          <!-- Desktop view: table -->
          <div class="hidden sm:block overflow-x-auto">
            <table class="w-full text-left text-xs text-slate-600">
              <thead class="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider font-semibold border-b border-slate-200">
                <tr>
                  <th class="py-2.5 px-3">Reference</th>
                  <th class="py-2.5 px-3">Learner</th>
                  <th class="py-2.5 px-3">Program</th>
                  <th class="py-2.5 px-3">Status</th>
                  <th class="py-2.5 px-3">Submitted</th>
                  <th class="py-2.5 px-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                <tr
                  v-for="app in metrics.recent_applications"
                  :key="app.id"
                  class="hover:bg-slate-50/80 transition-colors"
                >
                  <td class="py-3 px-3 font-mono text-[11px] font-semibold text-slate-900">
                    {{ app.reference }}
                  </td>
                  <td class="py-3 px-3 font-medium text-slate-900">
                    {{ app.learner_name }}
                    <span class="text-slate-400 font-normal">({{ app.learner_age_years }}y)</span>
                  </td>
                  <td class="py-3 px-3 truncate max-w-[140px]" :title="app.program_title">
                    {{ app.program_title }}
                  </td>
                  <td class="py-3 px-3">
                    <span
                      class="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium capitalize"
                      :class="{
                        'bg-amber-50 text-amber-700 border border-amber-200': app.status === 'submitted',
                        'bg-blue-50 text-blue-700 border border-blue-200': app.status === 'under_review',
                        'bg-emerald-50 text-emerald-700 border border-emerald-200': app.status === 'admitted',
                        'bg-slate-100 text-slate-600': app.status === 'waitlisted' || app.status === 'rejected',
                      }"
                    >
                      {{ app.status.replace('_', ' ') }}
                    </span>
                  </td>
                  <td class="py-3 px-3 text-slate-500 whitespace-nowrap">
                    {{ formatDateTime(app.submitted_at) }}
                  </td>
                  <td class="py-3 px-3 text-right">
                    <NuxtLink :to="`/admin/applications/${app.id}`">
                      <UButton size="xs" color="neutral" variant="ghost" class="text-purple-600 hover:text-purple-700">
                        Review
                      </UButton>
                    </NuxtLink>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Quick Actions & Session Posture -->
      <div class="space-y-6">
        <!-- Quick Actions Card -->
        <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-3">
          <h2 class="text-sm font-heading font-semibold text-slate-900">Quick Actions</h2>
          <div class="space-y-2">
            <NuxtLink
              to="/admin/guardians"
              class="flex items-center justify-between p-3 rounded-xl bg-slate-50 hover:bg-slate-100 text-slate-700 transition-colors border border-slate-100"
            >
              <div class="flex items-center gap-3">
                <UIcon name="i-lucide-user-plus" class="w-4 h-4 text-purple-600" />
                <span class="text-xs font-medium">Register Guardian</span>
              </div>
              <UIcon name="i-lucide-arrow-right" class="w-3.5 h-3.5 text-slate-400" />
            </NuxtLink>

            <NuxtLink
              to="/admin/learners"
              class="flex items-center justify-between p-3 rounded-xl bg-slate-50 hover:bg-slate-100 text-slate-700 transition-colors border border-slate-100"
            >
              <div class="flex items-center gap-3">
                <UIcon name="i-lucide-graduation-cap" class="w-4 h-4 text-blue-600" />
                <span class="text-xs font-medium">Register Learner</span>
              </div>
              <UIcon name="i-lucide-arrow-right" class="w-3.5 h-3.5 text-slate-400" />
            </NuxtLink>

            <NuxtLink
              to="/admin/programs"
              class="flex items-center justify-between p-3 rounded-xl bg-slate-50 hover:bg-slate-100 text-slate-700 transition-colors border border-slate-100"
            >
              <div class="flex items-center gap-3">
                <UIcon name="i-lucide-book-open" class="w-4 h-4 text-emerald-600" />
                <span class="text-xs font-medium">Browse Program Catalogue</span>
              </div>
              <UIcon name="i-lucide-arrow-right" class="w-3.5 h-3.5 text-slate-400" />
            </NuxtLink>
          </div>
        </div>

        <!-- Security & Standing Card -->
        <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-3">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-heading font-semibold text-slate-900">Security Posture</h2>
            <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800">
              AAL2 Verified
            </span>
          </div>
          <div class="text-xs text-slate-600 space-y-2">
            <div class="flex justify-between py-1 border-b border-slate-100">
              <span class="text-slate-400">Account Standing</span>
              <span class="font-medium text-emerald-700">Active</span>
            </div>
            <div class="flex justify-between py-1 border-b border-slate-100">
              <span class="text-slate-400">Database Role</span>
              <span class="font-mono text-[11px] text-slate-700">lms_portal</span>
            </div>
            <div class="flex justify-between py-1 border-b border-slate-100">
              <span class="text-slate-400">Idle Expiry</span>
              <span class="text-slate-700">{{ formatDateTime(auth.adminEntry?.idle_expires_at) }}</span>
            </div>
            <div class="flex justify-between py-1">
              <span class="text-slate-400">Absolute Expiry</span>
              <span class="text-slate-700">{{ formatDateTime(auth.adminEntry?.absolute_expires_at) }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</div>
</template>
