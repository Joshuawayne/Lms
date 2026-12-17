<!--
  Learner portal layout — bright, simple, phone-first. Shows the learner's first name, the bell,
  and a big Sign out (important on shared devices). Pages under /learner use the `learner`
  middleware.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { useAuthSessionStore } from '~/stores/authSession'
import NotificationBell from '~/features/notifications/components/NotificationBell.vue'

const auth = useAuthSessionStore()
const { $api } = useNuxtApp()
const signingOut = ref(false)
const name = computed(() => auth.currentUser?.display_name ?? 'Learner')
const NAV = [
  { to: '/learner', label: 'Home', icon: 'i-lucide-house', exact: true },
  { to: '/learner/lessons', label: 'Lessons', icon: 'i-lucide-book-open' },
  { to: '/learner/activities', label: 'Activities', icon: 'i-lucide-puzzle' },
  { to: '/learner/submissions', label: 'My work', icon: 'i-lucide-inbox' },
  { to: '/learner/feedback', label: 'Feedback', icon: 'i-lucide-message-circle-heart' },
  { to: '/learner/goals', label: 'Goals', icon: 'i-lucide-target' },
  { to: '/learner/portfolio', label: 'Portfolio', icon: 'i-lucide-star' },
]

async function signOut() {
  signingOut.value = true
  try {
    await auth.signOut($api, 'local')
  } finally {
    signingOut.value = false
    await navigateTo('/learner/sign-in')
  }
}
</script>

<template>
  <div class="min-h-screen bg-gradient-to-b from-amber-50 via-white to-emerald-50 font-sans text-slate-900">
    <header class="sticky top-0 z-30 bg-white/90 backdrop-blur border-b border-amber-100">
      <div class="max-w-3xl mx-auto px-4 h-14 flex items-center justify-between gap-3">
        <NuxtLink to="/learner" class="flex items-center gap-2" aria-label="Home">
          <img src="/brand/jenga-code-gradient.svg" alt="Jjenga Code" class="h-6 w-auto">
        </NuxtLink>
        <div class="flex items-center gap-2">
          <span class="hidden sm:inline text-sm font-semibold text-slate-700">{{ name }}</span>
          <NotificationBell />
          <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-log-out" class="rounded-full bg-white" :loading="signingOut" data-testid="learner-sign-out" @click="signOut">
            Sign out
          </UButton>
        </div>
      </div>
      <nav class="max-w-3xl mx-auto px-2 pb-2 flex gap-1 overflow-x-auto" aria-label="Learner">
        <NuxtLink
          v-for="item in NAV"
          :key="item.to"
          :to="item.to"
          class="shrink-0 inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm font-semibold text-slate-600 hover:bg-amber-100"
          :exact-active-class="item.exact ? '!bg-emerald-600 !text-white' : undefined"
          :active-class="item.exact ? undefined : '!bg-emerald-600 !text-white'"
        >
          <UIcon :name="item.icon" class="size-4" /> {{ item.label }}
        </NuxtLink>
      </nav>
    </header>
    <main class="max-w-3xl mx-auto px-4 py-6 space-y-6">
      <slot />
    </main>
  </div>
</template>
