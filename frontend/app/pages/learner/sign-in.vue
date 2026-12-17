<!--
  Learner sign-in — /learner/sign-in

  Children sign in with the username their parent set up: ages 6–8 tap their four pictures, older
  learners type a password. "Shared device" gives a shorter session that ends when the browser
  closes, so siblings never land in each other's accounts. A paused sign-in says to ask a parent.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { readApiProblem } from '~/api/errors'
import { useAuthSessionStore } from '~/stores/authSession'
import PicturePin from '~/features/identity/components/PicturePin.vue'

definePageMeta({ layout: 'public' })
useHead({ title: 'Learner sign-in — Jjenga Code' })

const { $api } = useNuxtApp()
const auth = useAuthSessionStore()
const username = ref('')
const mode = ref<'pictures' | 'password'>('pictures')
const pictures = ref<string[]>([])
const password = ref('')
const shared = ref(true)
const busy = ref(false)
const error = ref<string | null>(null)

const ready = computed(() =>
  username.value.trim().length >= 3
  && (mode.value === 'pictures' ? pictures.value.length === 4 : password.value.length >= 8),
)

async function submit() {
  if (!ready.value) return
  busy.value = true
  error.value = null
  try {
    const secret = mode.value === 'pictures' ? `pp:${pictures.value.join('-')}` : password.value
    const context = await auth.signIn($api, {
      email: username.value.trim().toLowerCase(),
      password: secret,
      shared_device: shared.value,
    })
    if (context.account_status === 'suspended') {
      error.value = 'Your sign-in is paused. Ask your parent or guardian to switch it back on.'
      await auth.signOut($api, 'local').catch(() => undefined)
      return
    }
    if (auth.isActiveLearner) {
      await navigateTo('/learner')
    } else {
      error.value = 'This page is for learners. Parents and teachers sign in on the main page.'
    }
  } catch (err: unknown) {
    const problem = readApiProblem(err)
    error.value = problem?.status === 401
      ? 'That username and those pictures or password don’t match. Try again, or ask your parent.'
      : (problem?.detail ?? 'Something went wrong. Please try again.')
    pictures.value = []
    password.value = ''
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="min-h-[75vh] bg-gradient-to-b from-amber-50 to-emerald-50 px-4 py-10">
    <form class="max-w-md mx-auto rounded-3xl bg-white border border-stone-200 shadow-sm p-6 sm:p-8 space-y-5" data-testid="learner-sign-in" @submit.prevent="submit">
      <div class="text-center space-y-1">
        <h1 class="text-2xl font-bold text-slate-900">
          Hello, builder!
        </h1>
        <p class="text-sm text-slate-600">
          Sign in with the username your parent set up.
        </p>
      </div>

      <label class="block space-y-1">
        <span class="text-sm font-semibold text-slate-800">Username</span>
        <input
          v-model="username"
          type="text"
          autocomplete="username"
          autocapitalize="none"
          spellcheck="false"
          class="w-full rounded-2xl border border-stone-300 px-4 py-3 text-lg"
          data-testid="learner-username"
        >
      </label>

      <div class="grid grid-cols-2 gap-2 rounded-2xl bg-stone-100 p-1" role="tablist" aria-label="How do you sign in?">
        <button
          type="button"
          role="tab"
          :aria-selected="mode === 'pictures'"
          class="rounded-xl py-2 text-sm font-semibold"
          :class="mode === 'pictures' ? 'bg-white shadow text-slate-900' : 'text-slate-600'"
          @click="mode = 'pictures'"
        >
          My pictures
        </button>
        <button
          type="button"
          role="tab"
          :aria-selected="mode === 'password'"
          class="rounded-xl py-2 text-sm font-semibold"
          :class="mode === 'password' ? 'bg-white shadow text-slate-900' : 'text-slate-600'"
          @click="mode = 'password'"
        >
          My password
        </button>
      </div>

      <PicturePin v-if="mode === 'pictures'" v-model="pictures" />
      <label v-else class="block space-y-1">
        <span class="text-sm font-semibold text-slate-800">Password</span>
        <input v-model="password" type="password" autocomplete="current-password" class="w-full rounded-2xl border border-stone-300 px-4 py-3 text-lg" data-testid="learner-password">
      </label>

      <label class="flex items-start gap-2 text-sm text-slate-700">
        <input v-model="shared" type="checkbox" class="mt-1" data-testid="shared-device">
        <span>This is a shared phone or computer <span class="text-slate-500">(you'll be signed out sooner)</span></span>
      </label>

      <p v-if="error" class="rounded-xl bg-rose-50 border border-rose-200 p-3 text-sm text-rose-800" role="alert">
        {{ error }}
      </p>

      <UButton type="submit" size="xl" block color="primary" class="rounded-full" :loading="busy" :disabled="!ready" data-testid="learner-submit">
        Let's go
      </UButton>
      <NuxtLink to="/sign-in" class="block text-center text-xs text-slate-500 hover:underline">
        Parent or teacher? Sign in here
      </NuxtLink>
    </form>
  </div>
</template>
