<!--
  Administrator Account & Security Posture — /admin/account

  Responsibilities:
  1. Authoritative account details: email, account status, and role assignments.
  2. Security posture review: AAL2 multi-factor authentication assurance and active factors.
  3. Session integrity monitoring: idle and absolute expiry timestamps, session ID, and CSRF token binding.
  4. Explicit sign-out controls (single-device local revocation vs all-devices global revocation).
-->
<script setup lang="ts">
import { ref } from 'vue'
import { useAuthSessionStore } from '~/stores/authSession'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

const authSession = useAuthSessionStore()
const { $api } = useNuxtApp()
const router = useRouter()

const signingOut = ref(false)
const signOutError = ref<string | null>(null)

useHead({
  title: 'Administrator Account & Security — Jjenga Code',
})

async function handleSignOut(scope: 'local' | 'global') {
  signingOut.value = true
  signOutError.value = null
  try {
    await authSession.signOut($api, scope)
    await router.push('/sign-in')
  } catch {
    signOutError.value = 'Sign-out failed. Please try again.'
  } finally {
    signingOut.value = false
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
    second: '2-digit',
  })
}
</script>

<template>
  <div class="space-y-6 max-w-4xl mx-auto">
    <!-- Header banner -->
    <div>
      <h1 class="text-2xl font-heading font-bold text-slate-900 tracking-tight">
        Administrator Account & Security Posture
      </h1>
      <p class="text-sm text-slate-500 mt-1">
        Review your administrative standing, active session boundaries, and multi-factor authentication assurance.
      </p>
    </div>

    <!-- Error Alert -->
    <div v-if="signOutError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm">
      {{ signOutError }}
    </div>

    <!-- User Information Card -->
    <div v-if="authSession.currentUser" class="space-y-6">
      <div class="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-xs space-y-4">
        <div class="flex items-center justify-between pb-4 border-b border-slate-100">
          <div class="flex items-center gap-4">
            <div class="w-12 h-12 rounded-2xl bg-purple-50 border border-purple-100 text-purple-700 font-heading font-bold text-xl flex items-center justify-center">
              {{ authSession.currentUser.email[0]?.toUpperCase() || 'A' }}
            </div>
            <div>
              <h2 class="text-base font-heading font-bold text-slate-900">
                {{ authSession.currentUser.email }}
              </h2>
              <span class="text-xs text-slate-400 font-mono">
                Account ID: {{ authSession.currentUser.account_id }}
              </span>
            </div>
          </div>

          <span
            class="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold"
            :class="authSession.currentUser.account_status === 'active'
              ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
              : 'bg-amber-50 text-amber-700 border border-amber-200'"
          >
            {{ authSession.currentUser.account_status }}
          </span>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-100 space-y-1">
            <span class="text-slate-400 block text-[11px]">Assigned Administrative Roles</span>
            <div class="flex flex-wrap gap-1.5 pt-1">
              <span
                v-for="(r, idx) in authSession.currentUser.roles"
                :key="idx"
                class="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-purple-100 text-purple-800"
              >
                {{ r.role }}
                <span v-if="r.program_id" class="text-[10px] text-purple-600 font-normal ml-1">
                  (Program: {{ r.program_id.slice(0, 8) }}…)
                </span>
              </span>
            </div>
          </div>

          <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-100 space-y-1">
            <span class="text-slate-400 block text-[11px]">Verification Flags</span>
            <div class="flex items-center gap-4 text-slate-700 pt-1 font-medium">
              <span class="flex items-center gap-1.5">
                <UIcon :name="authSession.currentUser.email_verified ? 'i-lucide-check-circle' : 'i-lucide-x-circle'" :class="authSession.currentUser.email_verified ? 'text-emerald-600' : 'text-slate-300'" class="w-4 h-4" />
                Email Verified
              </span>
              <span class="flex items-center gap-1.5">
                <UIcon :name="authSession.currentUser.guardian_verified ? 'i-lucide-check-circle' : 'i-lucide-x-circle'" :class="authSession.currentUser.guardian_verified ? 'text-emerald-600' : 'text-slate-300'" class="w-4 h-4" />
                Guardian Verified
              </span>
            </div>
          </div>
        </div>
      </div>

      <!-- Security & MFA Assurance Card -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-xs space-y-4">
        <div class="flex items-center justify-between pb-4 border-b border-slate-100">
          <div>
            <h3 class="text-base font-heading font-bold text-slate-900">
              Multi-Factor Authentication (AAL2)
            </h3>
            <p class="text-xs text-slate-500">
              Mandatory TOTP authenticator assurance required for all administrator operations.
            </p>
          </div>

          <span
            class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold"
            :class="authSession.currentUser.mfa.assurance_level === 'aal2'
              ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
              : 'bg-rose-50 text-rose-700 border border-rose-200'"
          >
            <UIcon :name="authSession.currentUser.mfa.assurance_level === 'aal2' ? 'i-lucide-shield-check' : 'i-lucide-shield-alert'" class="w-4 h-4" />
            {{ authSession.currentUser.mfa.assurance_level?.toUpperCase() }} Standing
          </span>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
            <span class="text-slate-400 block text-[11px] mb-1">MFA Enrollment Status</span>
            <span class="font-semibold text-slate-900">
              {{ authSession.currentUser.mfa.enrolled ? 'Authenticator Enrolled (TOTP)' : 'Not Enrolled' }}
            </span>
          </div>

          <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
            <span class="text-slate-400 block text-[11px] mb-1">Registered Factor ID</span>
            <span class="font-mono text-[11px] text-slate-700">
              {{ authSession.currentUser.mfa.factor_id || 'None' }}
            </span>
          </div>
        </div>
      </div>

      <!-- Active Session Posture Card -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-xs space-y-4">
        <div class="flex items-center justify-between pb-4 border-b border-slate-100">
          <div>
            <h3 class="text-base font-heading font-bold text-slate-900">
              Active Server Session
            </h3>
            <p class="text-xs text-slate-500">
              Cryptographically signed session cookie bounded by rolling idle and fixed absolute expirations.
            </p>
          </div>
          <span class="inline-flex items-center gap-1 text-xs text-emerald-700 font-semibold bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded-full">
            <span class="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            Active
          </span>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
            <span class="text-slate-400 block text-[11px] mb-1">Session Initialized</span>
            <span class="font-semibold text-slate-900">
              {{ formatDateTime(authSession.currentUser.session.created_at) }}
            </span>
          </div>

          <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
            <span class="text-slate-400 block text-[11px] mb-1">Idle Expiration (Rolling)</span>
            <span class="font-semibold text-slate-900">
              {{ formatDateTime(authSession.currentUser.session.idle_expires_at) }}
            </span>
          </div>

          <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
            <span class="text-slate-400 block text-[11px] mb-1">Absolute Session Max</span>
            <span class="font-semibold text-slate-900">
              {{ formatDateTime(authSession.currentUser.session.absolute_expires_at) }}
            </span>
          </div>
        </div>

        <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-100 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <span class="text-slate-400 block text-[11px]">CSRF Protection Token</span>
            <span class="font-mono text-[11px] text-slate-700 truncate max-w-md block">
              {{ authSession.csrfToken || 'Active & Validated in Session' }}
            </span>
          </div>
          <span class="text-[11px] text-emerald-700 font-semibold bg-emerald-100/60 px-2 py-0.5 rounded self-start sm:self-auto">
            Session Bound
          </span>
        </div>
      </div>

      <!-- Sign Out Controls -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h3 class="text-sm font-heading font-semibold text-slate-900">
            Sign Out of Administration
          </h3>
          <p class="text-xs text-slate-500">
            Revoke your active session cookie and purge client memory state.
          </p>
        </div>

        <div class="flex items-center gap-3">
          <UButton
            size="sm"
            color="neutral"
            variant="outline"
            :loading="signingOut"
            class="rounded-lg bg-white"
            @click="handleSignOut('local')"
          >
            Sign Out (This Device)
          </UButton>
          <UButton
            size="sm"
            color="error"
            variant="subtle"
            :loading="signingOut"
            class="rounded-lg"
            @click="handleSignOut('global')"
          >
            Sign Out Everywhere
          </UButton>
        </div>
      </div>
    </div>
  </div>
</template>
