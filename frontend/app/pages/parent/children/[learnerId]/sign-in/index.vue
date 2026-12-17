<!--
  Child sign-in — /parent/children/[learnerId]/sign-in

  The parent switches on their child's own sign-in (ages 6–17): a username, and a picture PIN for
  ages 6–8 or a password for 9–17. They can pause it (the child is signed out at once and their
  work is kept), switch it back on, and set a new PIN or password.
-->
<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import ChildHeader from '~/features/people/components/ChildHeader.vue'
import PicturePin from '~/features/identity/components/PicturePin.vue'
import { friendlyDay } from '~/features/people/composables/useChildOverview'

definePageMeta({ layout: 'parent', middleware: 'parent' })

type Listing = components['schemas']['ChildLoginListResponse']
type Login = components['schemas']['ChildLoginResponse']
type Available = components['schemas']['UsernameAvailableResponse']

const route = useRoute()
const { $api } = useNuxtApp()
const learnerId = computed(() => String(route.params.learnerId))
const login = ref<Login | null>(null)
const pictureSet = ref<string[]>([])
const error = ref<string | null>(null)
const busy = ref(false)
const formError = ref<string | null>(null)
const username = ref('')
const nameCheck = ref<Available | null>(null)
const pictures = ref<string[]>([])
const confirmPictures = ref<string[]>([])
const password = ref('')
const resetting = ref(false)
const done = ref<string | null>(null)

useHead(() => ({ title: `Sign-in — ${login.value?.first_name ?? 'Child'}` }))

const usesPictures = computed(() => login.value?.required_kind === 'picture_pin')
const secretReady = computed(() =>
  usesPictures.value
    ? pictures.value.length === 4 && confirmPictures.value.join('-') === pictures.value.join('-')
    : password.value.length >= 8,
)
const pinMismatch = computed(() =>
  usesPictures.value && confirmPictures.value.length === 4 && confirmPictures.value.join('-') !== pictures.value.join('-'),
)

async function load() {
  try {
    const res = await $api<Listing>('/api/v1/parent/learner-logins', { method: 'GET' })
    pictureSet.value = res.pictures
    login.value = res.items.find(i => i.learner_id === learnerId.value) ?? null
    if (!login.value) error.value = 'This child is not linked to your account yet.'
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'We could not load this page.'
  }
}

let timer: ReturnType<typeof setTimeout> | null = null
watch(username, (v) => {
  nameCheck.value = null
  if (timer) clearTimeout(timer)
  if (v.trim().length < 3) return
  timer = setTimeout(async () => {
    try {
      nameCheck.value = await $api<Available>('/api/v1/parent/username-available', { method: 'GET', query: { username: v } })
    } catch {
      nameCheck.value = null
    }
  }, 350)
})

function secretBody() {
  return usesPictures.value ? { pictures: pictures.value } : { password: password.value }
}

function clearSecret() {
  pictures.value = []
  confirmPictures.value = []
  password.value = ''
}

async function create() {
  busy.value = true
  formError.value = null
  try {
    login.value = await $api<Login>(`/api/v1/parent/children/${learnerId.value}/sign-in`, {
      method: 'POST',
      body: { username: username.value.trim(), ...secretBody() },
    })
    done.value = `Sign-in is ready. ${login.value.first_name} signs in at the learner page with the username “${login.value.username}”.`
    clearSecret()
  } catch (err: unknown) {
    formError.value = readApiProblem(err)?.detail ?? 'That did not work. Please try again.'
  } finally {
    busy.value = false
  }
}

async function reset() {
  busy.value = true
  formError.value = null
  try {
    login.value = await $api<Login>(`/api/v1/parent/children/${learnerId.value}/sign-in/secret`, {
      method: 'PUT',
      body: secretBody(),
    })
    done.value = `New ${usesPictures.value ? 'pictures' : 'password'} saved. ${login.value.first_name} has been signed out everywhere.`
    resetting.value = false
    clearSecret()
  } catch (err: unknown) {
    formError.value = readApiProblem(err)?.detail ?? 'That did not work. Please try again.'
  } finally {
    busy.value = false
  }
}

async function setStatus(status: 'active' | 'paused') {
  busy.value = true
  formError.value = null
  try {
    login.value = await $api<Login>(`/api/v1/parent/children/${learnerId.value}/sign-in/status`, {
      method: 'POST',
      body: { status },
    })
    done.value = status === 'paused'
      ? `Sign-in paused. ${login.value.first_name} has been signed out; their work is kept.`
      : 'Sign-in switched back on.'
  } catch (err: unknown) {
    formError.value = readApiProblem(err)?.detail ?? 'That did not work. Please try again.'
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-6">
    <ChildHeader :learner-id="learnerId" :name="login?.first_name ?? null" />
    <UAlert v-if="error" color="warning" variant="subtle" :description="error" />
    <UAlert v-if="done" color="success" variant="subtle" :description="done" data-testid="sign-in-done" />

    <template v-if="login">
      <!-- Not eligible -->
      <section v-if="!login.username && !login.eligible" class="rounded-2xl border border-stone-200 bg-white p-5 text-sm text-slate-700">
        {{ login.reason }}
      </section>

      <!-- Set up -->
      <form
        v-else-if="!login.username"
        class="rounded-2xl border border-stone-200 bg-white p-5 space-y-5"
        data-testid="child-sign-in-form"
        @submit.prevent="create"
      >
        <div class="space-y-1">
          <h2 class="text-lg font-bold text-slate-900">
            Give {{ login.first_name }} their own sign-in
          </h2>
          <p class="text-sm text-slate-600">
            {{ login.first_name }} will see their own classes, work and feedback. You can pause it or reset
            it at any time.
          </p>
        </div>
        <label class="block space-y-1">
          <span class="text-sm font-semibold text-slate-800">Username</span>
          <input v-model="username" type="text" autocapitalize="none" spellcheck="false" maxlength="30" class="w-full rounded-xl border border-stone-300 px-3 py-2" placeholder="e.g. amani.k" data-testid="child-username">
          <span v-if="nameCheck" class="text-xs" :class="nameCheck.available ? 'text-emerald-700' : 'text-rose-700'">
            {{ nameCheck.available ? `“${nameCheck.username}” is free` : nameCheck.reason }}
          </span>
          <span v-else class="text-xs text-slate-500">Start with a letter; letters, numbers, dots and dashes. Avoid the child's full name.</span>
        </label>

        <div v-if="usesPictures" class="space-y-3">
          <p class="text-sm font-semibold text-slate-800">
            Choose 4 pictures with {{ login.first_name }} (ages 6–8 sign in with pictures)
          </p>
          <PicturePin v-model="pictures" :pictures="pictureSet" />
          <template v-if="pictures.length === 4">
            <p class="text-sm font-semibold text-slate-800">
              Now tap them again to check
            </p>
            <PicturePin v-model="confirmPictures" :pictures="pictureSet" />
            <p v-if="pinMismatch" class="text-xs text-rose-700">
              Those don't match. Tap the back arrow and try again.
            </p>
          </template>
        </div>
        <label v-else class="block space-y-1">
          <span class="text-sm font-semibold text-slate-800">Password for {{ login.first_name }}</span>
          <input v-model="password" type="password" autocomplete="new-password" class="w-full rounded-xl border border-stone-300 px-3 py-2" data-testid="child-password">
          <span class="text-xs text-slate-500">At least 8 characters. A short phrase they'll remember works well.</span>
        </label>

        <p v-if="formError" class="text-sm text-rose-700" role="alert">
          {{ formError }}
        </p>
        <UButton type="submit" color="primary" class="rounded-full" :loading="busy" :disabled="!secretReady || username.trim().length < 3 || nameCheck?.available === false" data-testid="child-sign-in-create">
          Switch on sign-in
        </UButton>
      </form>

      <!-- Manage -->
      <section v-else class="rounded-2xl border border-stone-200 bg-white p-5 space-y-4" data-testid="child-sign-in-manage">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p class="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Username
            </p>
            <p class="text-lg font-mono font-bold text-slate-900">
              {{ login.username }}
            </p>
            <p class="text-xs text-slate-500">
              {{ login.credential_kind === 'picture_pin' ? 'Signs in with pictures' : 'Signs in with a password' }}
              · set up {{ friendlyDay(login.created_at) }}
            </p>
          </div>
          <span
            class="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold border"
            :class="login.status === 'active' ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : 'bg-stone-100 text-stone-700 border-stone-200'"
          >{{ login.status === 'active' ? 'On' : 'Paused' }}</span>
        </div>
        <p class="text-sm text-slate-600">
          {{ login.first_name }} signs in at <span class="font-semibold">/learner/sign-in</span>.
          On a shared phone, ask them to tick “shared phone” so they are signed out sooner.
        </p>
        <div class="flex flex-wrap gap-2">
          <UButton v-if="login.status === 'active'" color="neutral" variant="outline" class="rounded-full" :loading="busy" data-testid="pause-sign-in" @click="setStatus('paused')">
            Pause sign-in
          </UButton>
          <UButton v-else color="primary" class="rounded-full" :loading="busy" @click="setStatus('active')">
            Switch back on
          </UButton>
          <UButton color="neutral" variant="ghost" class="rounded-full" @click="resetting = !resetting">
            {{ usesPictures ? 'Choose new pictures' : 'Set a new password' }}
          </UButton>
        </div>
        <form v-if="resetting" class="space-y-3 border-t border-stone-100 pt-4" @submit.prevent="reset">
          <template v-if="usesPictures">
            <PicturePin v-model="pictures" :pictures="pictureSet" />
            <template v-if="pictures.length === 4">
              <p class="text-sm font-semibold text-slate-800">
                Tap them again to check
              </p>
              <PicturePin v-model="confirmPictures" :pictures="pictureSet" />
            </template>
          </template>
          <input v-else v-model="password" type="password" autocomplete="new-password" class="w-full rounded-xl border border-stone-300 px-3 py-2" placeholder="New password (8+ characters)">
          <p v-if="formError" class="text-sm text-rose-700" role="alert">
            {{ formError }}
          </p>
          <UButton type="submit" color="primary" class="rounded-full" :loading="busy" :disabled="!secretReady">
            Save
          </UButton>
        </form>
      </section>
    </template>
  </div>
</template>
