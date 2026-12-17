<!--
  Family portal layout — calm, phone-first (most parents open it on a phone).

  Shows the Jjenga Code mark, the signed-in parent and sign-out, and three sections: My family,
  Add a child and Consents. Pages under /parent use the `parent` middleware; the server checks the
  verified relationship to each child on every request.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { useAuthSessionStore } from '~/stores/authSession'
import NotificationBell from '~/features/notifications/components/NotificationBell.vue'

const auth = useAuthSessionStore()
const router = useRouter()
const { $api } = useNuxtApp()
const signingOut = ref(false)

const parentName = computed(() =>
  auth.currentUser?.display_name || auth.currentUser?.email || 'Parent',
)

async function handleSignOut() {
  signingOut.value = true
  try {
    await auth.signOut($api, 'local')
  } finally {
    signingOut.value = false
    await router.push('/sign-in')
  }
}

const NAV: { to: string, label: string, exact?: boolean }[] = [
  { to: '/parent', label: 'My family', exact: true },
  { to: '/parent/children/add', label: 'Add a child' },
  { to: '/parent/consents', label: 'Consents' },
]
</script>

<template>
  <div class="min-h-screen bg-stone-50 font-sans text-slate-900">
    <header class="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-stone-200">
      <div class="max-w-4xl mx-auto px-4 h-14 flex items-center justify-between gap-3">
        <div class="flex items-center gap-3 min-w-0">
          <NuxtLink to="/parent" class="flex items-center gap-2 shrink-0" aria-label="My family">
            <img src="/brand/jenga-code-gradient.svg" alt="Jjenga Code" class="h-6 w-auto">
          </NuxtLink>
          <span class="inline-flex px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 border border-emerald-200 text-[11px] font-semibold">
            Family
          </span>
        </div>
        <div class="flex items-center gap-3 min-w-0">
          <span class="hidden sm:block text-xs text-slate-500 truncate max-w-[14rem]">{{ parentName }}</span>
          <NotificationBell all-link="/parent/notifications" />
          <UButton
            size="xs"
            color="neutral"
            variant="outline"
            icon="i-lucide-log-out"
            :loading="signingOut"
            class="rounded-lg bg-white"
            aria-label="Sign out"
            @click="handleSignOut"
          >
            <span class="hidden sm:inline">Sign out</span>
          </UButton>
        </div>
      </div>
      <nav class="max-w-4xl mx-auto px-4 flex gap-5 overflow-x-auto" aria-label="Family sections" data-testid="parent-nav">
        <NuxtLink
          v-for="item in NAV"
          :key="item.to"
          :to="item.to"
          class="py-2.5 text-sm whitespace-nowrap font-semibold text-slate-500 hover:text-slate-800 border-b-2 border-transparent"
          :exact-active-class="item.exact ? '!text-emerald-700 !border-emerald-600' : undefined"
          :active-class="item.exact ? undefined : '!text-emerald-700 !border-emerald-600'"
        >
          {{ item.label }}
        </NuxtLink>
      </nav>
    </header>

    <main class="max-w-4xl mx-auto px-4 py-6 space-y-6">
      <slot />
    </main>
  </div>
</template>
