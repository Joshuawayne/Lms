<!--
  Accept a family invitation — /invite#<token>

  The school sends this link after it has verified the parent's relationship to their child.
  The token sits in the URL fragment, so it never reaches server logs or other sites. The page
  shows only first names and a masked email; the parent confirms their email, picks a name and a
  password, and is signed straight into the family portal.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import { useAuthSessionStore } from '~/stores/authSession'

definePageMeta({ layout: 'public' })
useHead({ title: 'Join your family portal — Jjenga Code', meta: [{ name: 'referrer', content: 'no-referrer' }] })

type Preview = components['schemas']['InvitationPreviewResponse']
type Csrf = components['schemas']['CsrfTokenResponse']

const { $api } = useNuxtApp()
const auth = useAuthSessionStore()
const token = ref('')
const preview = ref<Preview | null>(null)
const loadError = ref<string | null>(null)
const email = ref('')
const name = ref('')
const password = ref('')
const confirm = ref('')
const showPassword = ref(false)
const busy = ref(false)
const error = ref<string | null>(null)
const done = ref(false)

const STATE_TEXT: Record<string, string> = {
  used: 'This invitation has already been used. Sign in with the email and password you chose.',
  expired: 'This invitation has expired. Please ask the school to send a new one.',
  revoked: 'A newer invitation was sent. Please use the most recent link from the school.',
  invalid: 'This link is not valid. Check that you opened the whole link from the school.',
}

const children = computed(() => {
  const names = preview.value?.children_first_names ?? []
  if (names.length <= 1) return names[0] ?? 'your child'
  return `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`
})

const problems = computed(() => {
  const out: string[] = []
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value.trim())) out.push('Enter the email the school has for you.')
  if (name.value.trim().length < 2) out.push('Enter your name.')
  if (password.value.length < 12) out.push('Use at least 12 characters — a short sentence works well.')
  if (confirm.value && confirm.value !== password.value) out.push('The two passwords do not match.')
  if (!confirm.value) out.push('Type the password again.')
  return out
})

onMounted(async () => {
  token.value = decodeURIComponent(window.location.hash.replace(/^#/, ''))
  // Drop the token from the address bar so it is not bookmarked or shared by accident.
  history.replaceState(null, '', window.location.pathname)
  try {
    preview.value = await $api<Preview>('/api/v1/invitations/preview', { method: 'POST', body: { token: token.value || 'x' } })
  } catch (err: unknown) {
    loadError.value = readApiProblem(err)?.detail ?? 'We could not check this invitation. Please try again.'
  }
})

async function accept() {
  if (problems.value.length) return
  busy.value = true
  error.value = null
  try {
    const csrf = await $api<Csrf>('/api/v1/auth/csrf', { method: 'GET' })
    await $api('/api/v1/invitations/accept', {
      method: 'POST',
      headers: { 'X-CSRF-Token': csrf.csrf_token },
      body: { token: token.value, email: email.value.trim(), display_name: name.value.trim(), password: password.value },
    })
    done.value = true
    try {
      await auth.signIn($api, { email: email.value.trim(), password: password.value })
      await navigateTo('/parent')
    } catch {
      await navigateTo({ path: '/sign-in', query: { email: email.value.trim() } })
    }
  } catch (err: unknown) {
    const problem = readApiProblem(err)
    error.value = problem?.detail ?? 'Something went wrong. Please try again.'
  } finally {
    busy.value = false
    password.value = ''
    confirm.value = ''
  }
}
</script>

<template>
  <div class="min-h-[70vh] bg-stone-50 px-4 py-12">
    <div class="max-w-md mx-auto rounded-3xl border border-stone-200 bg-white p-6 sm:p-8 space-y-5 shadow-sm">
      <div v-if="!preview && !loadError" class="text-sm text-slate-500">
        Checking your invitation…
      </div>
      <UAlert v-if="loadError" color="error" variant="subtle" :description="loadError" />

      <template v-if="preview && preview.state !== 'valid'">
        <h1 class="text-xl font-bold text-slate-900">
          This link can't be used
        </h1>
        <p class="text-sm text-slate-600">
          {{ STATE_TEXT[preview.state] }}
        </p>
        <UButton to="/sign-in" color="primary" class="rounded-full">
          Go to sign in
        </UButton>
      </template>

      <template v-else-if="preview">
        <div class="space-y-2">
          <p class="text-xs font-semibold uppercase tracking-wide text-emerald-700">
            Family portal invitation
          </p>
          <h1 class="text-2xl font-bold text-slate-900">
            Welcome{{ preview.guardian_first_name ? `, ${preview.guardian_first_name}` : '' }}
          </h1>
          <p class="text-sm text-slate-600">
            The school has confirmed you as {{ children }}'s family. Create your sign-in to see their
            projects, the teacher's feedback and what is coming up.
          </p>
        </div>

        <div v-if="done" class="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-sm text-emerald-900">
          Your account is ready. Opening your family page…
        </div>

        <form v-else class="space-y-4" novalidate data-testid="invite-form" @submit.prevent="accept">
          <label class="block space-y-1">
            <span class="text-sm font-semibold text-slate-800">Your email</span>
            <input v-model="email" type="email" autocomplete="email" required class="w-full rounded-xl border border-stone-300 px-3 py-2 text-sm" :placeholder="preview.masked_email ?? ''" data-testid="invite-email">
            <span class="text-xs text-slate-500">The one the school has for you ({{ preview.masked_email }}).</span>
          </label>
          <label class="block space-y-1">
            <span class="text-sm font-semibold text-slate-800">Your name</span>
            <input v-model="name" type="text" autocomplete="name" maxlength="120" class="w-full rounded-xl border border-stone-300 px-3 py-2 text-sm" placeholder="How the school should address you" data-testid="invite-name">
          </label>
          <label class="block space-y-1">
            <span class="text-sm font-semibold text-slate-800">Choose a password</span>
            <input v-model="password" :type="showPassword ? 'text' : 'password'" autocomplete="new-password" class="w-full rounded-xl border border-stone-300 px-3 py-2 text-sm" data-testid="invite-password">
            <span class="text-xs text-slate-500">At least 12 characters. A short sentence you'll remember works well.</span>
          </label>
          <label class="block space-y-1">
            <span class="text-sm font-semibold text-slate-800">Type it again</span>
            <input v-model="confirm" :type="showPassword ? 'text' : 'password'" autocomplete="new-password" class="w-full rounded-xl border border-stone-300 px-3 py-2 text-sm" data-testid="invite-confirm">
          </label>
          <label class="inline-flex items-center gap-2 text-xs text-slate-600">
            <input v-model="showPassword" type="checkbox"> Show password
          </label>

          <UAlert v-if="error" color="error" variant="subtle" :description="error" />
          <p v-if="password && problems.length" class="text-xs text-slate-500">
            {{ problems[0] }}
          </p>
          <UButton type="submit" color="primary" size="lg" block class="rounded-full" :loading="busy" :disabled="problems.length > 0" data-testid="invite-submit">
            Create my account
          </UButton>
        </form>
      </template>
    </div>
  </div>
</template>
