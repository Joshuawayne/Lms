<!--
  Portal sign-in and administrator MFA verification page — /sign-in

  Responsibilities:
  1. Authenticates existing accounts via POST /api/v1/auth/sign-in with CSRF protection.
  2. Separates authentication from LMS account approval: accounts in `pending_approval`,
     `unverified_email`, or `suspended` state see their exact standing and `next_action`
     without receiving portal capabilities.
  3. Guides administrators with `aal1` sessions through TOTP enrolment
     (POST /api/v1/auth/mfa/totp/enrol) and 6-digit code verification
     (POST /api/v1/auth/mfa/totp/verify) to reach `aal2` assurance before entering `/admin`.
  4. Provides local (current device) and global (all devices) sign-out controls.
  5. Sends active teachers (password only, no MFA) to the teacher portal at /teacher.
  6. Sends active, verified parents (password only) to the family portal at /parent.
-->
<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { useAuthSessionStore } from '~/stores/authSession'

definePageMeta({ layout: 'public' })

useHead({
  title: 'Portal Sign In — Jjenga Code',
})

const { $api } = useNuxtApp()
const auth = useAuthSessionStore()

const route = useRoute()
// The invitation page sends a new parent here with their email filled in.
const email = ref(typeof route.query.email === 'string' ? route.query.email.slice(0, 254) : '')
const password = ref('')
const totpCode = ref('')
const friendlyName = ref('Jjenga Code Authenticator')
const showValidation = ref(false)
const isSubmitting = ref(false)
const isEnrolling = ref(false)
const isVerifying = ref(false)
const statusBanner = ref<string | null>(null)
const errorBanner = ref<string | null>(null)

const validationErrors = computed(() => {
  const errors: Record<string, string> = {}
  const trimmedEmail = email.value.trim()
  if (!trimmedEmail) {
    errors.email = 'Please enter your email address.'
  } else if (!/^[^\s@]+@[^\s@.]+\.[^\s@]+$/.test(trimmedEmail)) {
    errors.email = 'Please enter a valid email address.'
  }
  if (!password.value) {
    errors.password = 'Please enter your password.'
  }
  return errors
})

const isSignInValid = computed(() => Object.keys(validationErrors.value).length === 0)

const isTotpCodeValid = computed(() => /^\d{6}$/.test(totpCode.value.trim()))

const qrCodeDataUri = computed(() => {
  const raw = auth.mfaEnrollment?.qr_code
  if (!raw) return null
  if (raw.startsWith('data:image/')) return raw
  if (raw.trim().startsWith('<svg')) {
    return `data:image/svg+xml;utf8,${encodeURIComponent(raw)}`
  }
  return null
})

onMounted(async () => {
  try {
    await auth.fetchCurrentUser($api)
  } catch {
    // Unauthenticated or transient probe errors leave the sign-in form ready.
  }
})

async function handleSignIn() {
  if (isSubmitting.value) {
    return
  }

  showValidation.value = true
  statusBanner.value = null
  errorBanner.value = null
  auth.authError = null

  if (!isSignInValid.value) {
    await nextTick()
    document.getElementById('auth-error-summary')?.focus()
    return
  }

  const submittedEmail = email.value.trim()
  const submittedPassword = password.value
  isSubmitting.value = true

  try {
    const context = await auth.signIn($api, {
      email: submittedEmail,
      password: submittedPassword,
    })
    password.value = ''
    showValidation.value = false
    if (
      context.access_state === 'active'
      && context.mfa.assurance_level === 'aal2'
      && context.roles.some(r => r.role === 'administrator')
    ) {
      await navigateTo('/admin')
    } else if (auth.isActiveTeacher && !context.roles.some(r => r.role === 'administrator')) {
      // Teachers sign in with a password only; administrators who also teach go through MFA first.
      await navigateTo('/teacher')
    } else if (auth.isActiveParent && !context.roles.some(r => r.role === 'administrator')) {
      await navigateTo('/parent')
    } else if (auth.isActiveLearner) {
      await navigateTo('/learner')
    }
  } catch {
    // Clear password field on failed attempt so user can re-enter it,
    // but clear showValidation so the programmatically cleared field does
    // not immediately trigger "Please enter your password." before the user retries.
    password.value = ''
    showValidation.value = false
    await nextTick()
    document.getElementById('auth-error-summary')?.focus()
  } finally {
    isSubmitting.value = false
  }
}

async function handleStartTotpEnrol() {
  if (isEnrolling.value) {
    return
  }
  statusBanner.value = null
  errorBanner.value = null
  auth.authError = null
  isEnrolling.value = true
  try {
    await auth.enrolMfaTotp($api, friendlyName.value.trim() || 'Jjenga Code Authenticator')
  } catch {
    await nextTick()
    document.getElementById('auth-error-summary')?.focus()
  } finally {
    isEnrolling.value = false
  }
}

async function handleVerifyTotp() {
  if (isVerifying.value) {
    return
  }
  statusBanner.value = null
  errorBanner.value = null
  auth.authError = null
  const factorId = auth.activeFactorId
  if (!factorId || !isTotpCodeValid.value) {
    auth.authError = 'Enter the 6-digit code from your authenticator app.'
    await nextTick()
    document.getElementById('auth-error-summary')?.focus()
    return
  }

  isVerifying.value = true
  try {
    const context = await auth.verifyMfaTotp($api, factorId, totpCode.value)
    totpCode.value = ''
    if (
      context.access_state === 'active'
      && context.mfa.assurance_level === 'aal2'
      && context.roles.some(r => r.role === 'administrator')
    ) {
      await navigateTo('/admin')
    }
  } catch {
    await nextTick()
    document.getElementById('auth-error-summary')?.focus()
  } finally {
    isVerifying.value = false
  }
}

async function handleSignOut(scope: 'local' | 'global' = 'local') {
  errorBanner.value = null
  try {
    await auth.signOut($api, scope)
    totpCode.value = ''
    password.value = ''
    statusBanner.value = scope === 'global'
      ? 'You have been signed out from all active devices.'
      : 'You have been signed out from this device.'
  } catch (err: unknown) {
    const message = (err as { data?: { detail?: string }; message?: string })?.data?.detail
      || (err as { message?: string })?.message
      || 'Sign out could not be confirmed by the server. Your session remains protected. Please retry.'
    errorBanner.value = message
  }
}
</script>

<template>
  <section class="py-12 lg:py-20 bg-navy-50/50 min-h-[calc(100vh-12rem)]">
    <div class="max-w-xl mx-auto px-5 lg:px-8">
      <div class="bg-white rounded-3xl border border-navy-100 shadow-sm p-6 sm:p-10 space-y-6">
        <!-- Header -->
        <div class="space-y-2">
          <span class="inline-flex items-center gap-1.5 rounded-full bg-purple-50 px-3 py-1 text-xs font-semibold text-purple-700">
            Jjenga Code Portal
          </span>
          <h1 class="text-2xl sm:text-3xl font-bold text-navy-950 font-heading">
            <template v-if="!auth.isAuthenticated">
              Sign in to your account
            </template>
            <template v-else-if="auth.requiresMfa">
              Administrator MFA verification
            </template>
            <template v-else-if="auth.isActiveAdminWithAal2">
              Session verified
            </template>
            <template v-else>
              Account status &amp; approval
            </template>
          </h1>
          <p class="text-sm text-navy-600 leading-relaxed">
            <template v-if="!auth.isAuthenticated">
              Sign in with your Jjenga Code account credentials. Portal access requires an approved LMS account and role assignment.
            </template>
            <template v-else>
              Signed in as <strong class="text-navy-900">{{ auth.currentUser?.email }}</strong>
            </template>
          </p>
        </div>

        <!-- Signed-out confirmation banner -->
        <output
          v-if="statusBanner"
          class="block rounded-2xl border border-emerald-200 bg-emerald-50/80 p-4 text-sm text-emerald-900"
        >
          {{ statusBanner }}
        </output>

        <!-- Sign-out error banner -->
        <output
          v-if="errorBanner"
          class="block rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-900"
        >
          {{ errorBanner }}
        </output>

        <!-- Error summary -->
        <div
          v-if="auth.authError || (showValidation && !isSignInValid && !auth.isAuthenticated)"
          id="auth-error-summary"
          role="alert"
          tabindex="-1"
          class="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 space-y-1 focus:outline-2 focus:outline-red-600"
        >
          <p class="font-semibold">
            There was a problem with your request
          </p>
          <p v-if="auth.authError">
            {{ auth.authError }}
          </p>
          <ul
            v-if="showValidation && !isSignInValid && !auth.isAuthenticated"
            class="list-disc pl-5 space-y-0.5"
          >
            <li v-for="(msg, field) in validationErrors" :key="field">
              {{ msg }}
            </li>
          </ul>
        </div>

        <!-- 1. Unauthenticated Sign-In Form -->
        <form
          v-if="!auth.isAuthenticated"
          class="space-y-5"
          novalidate
          @submit.prevent="handleSignIn"
        >
          <div class="space-y-1.5">
            <label for="sign-in-email" class="block text-sm font-semibold text-navy-900">
              Email address
            </label>
            <input
              id="sign-in-email"
              v-model="email"
              type="email"
              autocomplete="email"
              required
              :aria-invalid="showValidation && !!validationErrors.email"
              aria-describedby="sign-in-email-error"
              class="w-full rounded-xl border border-navy-200 px-4 py-2.5 text-sm text-navy-950 focus:border-purple-600 focus:outline-none focus:ring-2 focus:ring-purple-600/20"
              placeholder="you@example.org"
            >
            <p
              v-if="showValidation && validationErrors.email"
              id="sign-in-email-error"
              class="text-xs text-red-700"
            >
              {{ validationErrors.email }}
            </p>
          </div>

          <div class="space-y-1.5">
            <label for="sign-in-password" class="block text-sm font-semibold text-navy-900">
              Password
            </label>
            <input
              id="sign-in-password"
              v-model="password"
              type="password"
              autocomplete="current-password"
              required
              :aria-invalid="showValidation && !!validationErrors.password"
              aria-describedby="sign-in-password-error"
              class="w-full rounded-xl border border-navy-200 px-4 py-2.5 text-sm text-navy-950 focus:border-purple-600 focus:outline-none focus:ring-2 focus:ring-purple-600/20"
              placeholder="Enter your password"
            >
            <p
              v-if="showValidation && validationErrors.password"
              id="sign-in-password-error"
              class="text-xs text-red-700"
            >
              {{ validationErrors.password }}
            </p>
          </div>

          <button
            type="submit"
            :disabled="isSubmitting || auth.loading"
            class="w-full rounded-full bg-purple-600 hover:bg-purple-700 disabled:opacity-60 text-white font-semibold py-3 px-6 text-sm shadow-sm transition-colors cursor-pointer"
          >
            {{ (isSubmitting || auth.loading) ? 'Signing in…' : 'Sign in' }}
          </button>
        </form>

        <NuxtLink
          v-if="!auth.currentUser"
          to="/learner/sign-in"
          class="block text-center text-sm font-semibold text-emerald-700 hover:underline"
          data-testid="learner-sign-in-link"
        >
          I'm a learner — sign in with my username
        </NuxtLink>

        <!-- 2. Administrator MFA Enrolment & Verification Flow -->
        <div
          v-else-if="auth.requiresMfa"
          data-testid="mfa-step"
          class="space-y-6"
        >
          <div class="rounded-2xl border border-amber-200 bg-amber-50/70 p-4 text-sm text-amber-950 space-y-1">
            <p class="font-semibold">
              Multi-factor authentication required (AAL2)
            </p>
            <p>
              {{ auth.currentUser?.next_action }}
            </p>
          </div>

          <!-- Enrol new TOTP factor when none is enrolled yet -->
          <div
            v-if="!auth.currentUser?.mfa.enrolled && !auth.mfaEnrollment"
            class="space-y-4"
          >
            <div class="space-y-1.5">
              <label for="mfa-friendly-name" class="block text-sm font-semibold text-navy-900">
                Authenticator label
              </label>
              <input
                id="mfa-friendly-name"
                v-model="friendlyName"
                type="text"
                maxlength="100"
                class="w-full rounded-xl border border-navy-200 px-4 py-2.5 text-sm text-navy-950"
              >
            </div>
            <button
              type="button"
              data-testid="enrol-totp-button"
              :disabled="isEnrolling || auth.loading"
              class="w-full rounded-full bg-purple-600 hover:bg-purple-700 disabled:opacity-60 text-white font-semibold py-3 px-6 text-sm transition-colors cursor-pointer"
              @click="handleStartTotpEnrol"
            >
              {{ (isEnrolling || auth.loading) ? 'Preparing authenticator…' : 'Set up authenticator app (TOTP)' }}
            </button>
          </div>

          <!-- Display QR code and secret when enrolling -->
          <div
            v-if="auth.mfaEnrollment"
            data-testid="mfa-enrolment-details"
            class="rounded-2xl border border-navy-100 bg-navy-50/60 p-4 space-y-3"
          >
            <p class="text-sm font-semibold text-navy-900">
              Scan this QR code with your authenticator app
            </p>
            <div v-if="qrCodeDataUri" class="flex justify-center bg-white p-4 rounded-xl border border-navy-100">
              <img
                :src="qrCodeDataUri"
                alt="TOTP Authenticator QR Code"
                class="w-44 h-44 object-contain"
              >
            </div>
            <div class="text-xs text-navy-700 space-y-1">
              <p>
                <span class="font-semibold">Manual setup key:</span>
                <code class="ml-1 rounded bg-white px-2 py-0.5 font-mono text-navy-950 border border-navy-200">
                  {{ auth.mfaEnrollment.secret }}
                </code>
              </p>
              <p class="text-navy-500">
                After scanning or entering the key, enter the 6-digit code below to activate MFA.
              </p>
            </div>
          </div>

          <!-- 6-digit code verification form -->
          <form
            v-if="auth.activeFactorId"
            class="space-y-4"
            novalidate
            @submit.prevent="handleVerifyTotp"
          >
            <div class="space-y-1.5">
              <label for="totp-code" class="block text-sm font-semibold text-navy-900">
                6-digit authenticator code
              </label>
              <input
                id="totp-code"
                v-model="totpCode"
                type="text"
                inputmode="numeric"
                pattern="[0-9]{6}"
                maxlength="6"
                autocomplete="one-time-code"
                required
                class="w-full rounded-xl border border-navy-200 px-4 py-2.5 text-base font-mono tracking-widest text-navy-950 focus:border-purple-600 focus:outline-none focus:ring-2 focus:ring-purple-600/20"
                placeholder="000000"
              >
            </div>

            <button
              type="submit"
              data-testid="verify-totp-button"
              :disabled="isVerifying || auth.loading"
              class="w-full rounded-full bg-purple-600 hover:bg-purple-700 disabled:opacity-60 text-white font-semibold py-3 px-6 text-sm transition-colors cursor-pointer"
            >
              {{ (isVerifying || auth.loading) ? 'Verifying code…' : 'Verify code & continue' }}
            </button>
          </form>
        </div>

        <!-- 3. Active Administrator with AAL2 Ready -->
        <div
          v-else-if="auth.isActiveAdminWithAal2"
          data-testid="admin-ready-panel"
          class="space-y-4"
        >
          <div class="rounded-2xl border border-emerald-200 bg-emerald-50/80 p-4 text-sm text-emerald-950 space-y-1">
            <p class="font-semibold">
              Administrator session verified (AAL2)
            </p>
            <p>
              {{ auth.currentUser?.next_action }}
            </p>
          </div>

          <NuxtLink
            to="/admin"
            class="block w-full text-center rounded-full bg-purple-600 hover:bg-purple-700 text-white font-semibold py-3 px-6 text-sm transition-colors"
          >
            Continue to Administrator Portal
          </NuxtLink>
        </div>

        <!-- 3b. Active Teacher -->
        <div
          v-else-if="auth.isActiveTeacher"
          data-testid="teacher-ready-panel"
          class="space-y-4"
        >
          <div class="rounded-2xl border border-emerald-200 bg-emerald-50/80 p-4 text-sm text-emerald-950 space-y-1">
            <p class="font-semibold">
              Signed in as a teacher
            </p>
            <p>Open your classes to take registers and see who needs a recap.</p>
          </div>

          <NuxtLink
            to="/teacher"
            class="block w-full text-center rounded-full bg-purple-600 hover:bg-purple-700 text-white font-semibold py-3 px-6 text-sm transition-colors"
          >
            Continue to Teacher Portal
          </NuxtLink>
        </div>

        <!-- 3c. Active Parent -->
        <div
          v-else-if="auth.isActiveParent"
          data-testid="parent-ready-panel"
          class="space-y-4"
        >
          <div class="rounded-2xl border border-emerald-200 bg-emerald-50/80 p-4 text-sm text-emerald-950 space-y-1">
            <p class="font-semibold">
              Signed in as a parent
            </p>
            <p>See what your child has been building, what is coming up, and how to support them at home.</p>
          </div>

          <NuxtLink
            to="/parent"
            class="block w-full text-center rounded-full bg-purple-600 hover:bg-purple-700 text-white font-semibold py-3 px-6 text-sm transition-colors"
          >
            Continue to Family Portal
          </NuxtLink>
        </div>

        <!-- 4. Pending Approval / Unverified / Non-Admin Standing Panel -->
        <div
          v-else
          data-testid="account-standing-panel"
          class="space-y-4"
        >
          <div class="rounded-2xl border border-navy-200 bg-navy-50/70 p-5 space-y-3 text-sm text-navy-900">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <span class="font-semibold text-navy-950">Account standing</span>
              <span
                data-testid="account-access-state"
                class="inline-flex items-center rounded-full bg-amber-100 px-3 py-0.5 text-xs font-semibold text-amber-900"
              >
                {{ auth.currentUser?.access_state }}
              </span>
            </div>
            <p class="text-navy-700 leading-relaxed">
              {{ auth.currentUser?.next_action }}
            </p>
            <dl class="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-2 border-t border-navy-200/70 text-xs text-navy-600">
              <div>
                <dt class="font-medium text-navy-500">LMS approval status</dt>
                <dd class="font-semibold text-navy-900">{{ auth.currentUser?.account_status }}</dd>
              </div>
              <div>
                <dt class="font-medium text-navy-500">Email verification</dt>
                <dd class="font-semibold text-navy-900">
                  {{ auth.currentUser?.email_verified ? 'Verified' : 'Unverified' }}
                </dd>
              </div>
              <div>
                <dt class="font-medium text-navy-500">Guardian relationship verification</dt>
                <dd class="font-semibold text-navy-900">
                  {{ auth.currentUser?.guardian_verified ? 'Verified by LMS' : 'Not yet verified' }}
                </dd>
              </div>
              <div>
                <dt class="font-medium text-navy-500">Assigned roles</dt>
                <dd class="font-semibold text-navy-900">
                  {{
                    auth.currentUser?.roles.length
                      ? auth.currentUser.roles.map(r => r.role).join(', ')
                      : 'None assigned'
                  }}
                </dd>
              </div>
            </dl>
          </div>
        </div>

        <!-- Session Sign-Out Controls when signed in -->
        <div
          v-if="auth.isAuthenticated"
          class="pt-4 border-t border-navy-100 flex flex-col sm:flex-row items-center justify-between gap-3"
        >
          <button
            type="button"
            data-testid="sign-out-local"
            class="w-full sm:w-auto rounded-full border border-navy-200 hover:bg-navy-50 px-4 py-2 text-xs font-semibold text-navy-800 transition-colors cursor-pointer"
            @click="handleSignOut('local')"
          >
            Sign out on this device
          </button>
          <button
            type="button"
            data-testid="sign-out-global"
            class="w-full sm:w-auto rounded-full border border-red-200 hover:bg-red-50 px-4 py-2 text-xs font-semibold text-red-700 transition-colors cursor-pointer"
            @click="handleSignOut('global')"
          >
            Sign out of all devices
          </button>
        </div>
      </div>
    </div>
  </section>
</template>

