<!--
  Teacher portal layout — a light, phone-friendly shell (teachers often take the register in class).

  Shows the Jjenga Code mark, the signed-in teacher and sign-out, and a section row (My classes,
  Follow-ups, Assessments, …) that scrolls sideways on phones. Pages under
  /teacher use the `teacher` middleware; the server enforces the teacher role and class leadership.
-->
<script setup lang="ts">
import NotificationBell from '~/features/notifications/components/NotificationBell.vue'
import { computed, ref } from 'vue'
import { useAuthSessionStore } from '~/stores/authSession'

const auth = useAuthSessionStore()
const router = useRouter()
const { $api } = useNuxtApp()
const signingOut = ref(false)

const teacherName = computed(() =>
  auth.currentUser?.display_name || auth.currentUser?.email || 'Teacher',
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

// Teacher sections, in the order teachers use them. The row scrolls sideways on phones.
const NAV: { to: string, label: string, exact?: boolean }[] = [
  { to: '/teacher', label: 'My classes', exact: true },
  { to: '/teacher/observations', label: 'Follow-ups' },
  { to: '/teacher/live-classes', label: 'Live' },
  { to: '/teacher/assignments', label: 'Assignments' },
  { to: '/teacher/content', label: 'Content' },
  { to: '/teacher/assessments', label: 'Assessments' },
  { to: '/teacher/reports', label: 'Reports' },
  { to: '/teacher/reflection', label: 'Reflection' },
]
</script>

<template>
  <div class="min-h-screen bg-slate-50 font-sans text-slate-900">
    <header class="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-slate-200">
      <div class="max-w-5xl mx-auto px-4 h-14 flex items-center justify-between gap-3">
        <div class="flex items-center gap-3 min-w-0">
          <NuxtLink to="/teacher" class="flex items-center gap-2 shrink-0" aria-label="My classes">
            <img src="/brand/jenga-code-gradient.svg" alt="Jjenga Code" class="h-6 w-auto">
          </NuxtLink>
          <span class="inline-flex px-2 py-0.5 rounded-md bg-purple-50 text-purple-700 border border-purple-200 text-[11px] font-semibold">
            Teacher
          </span>
        </div>
        <div class="flex items-center gap-3 min-w-0">
          <span class="hidden sm:block text-xs text-slate-500 truncate max-w-[14rem]">{{ teacherName }}</span>
          <NotificationBell />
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
      <nav class="max-w-5xl mx-auto px-4 flex gap-5 overflow-x-auto" aria-label="Teacher sections" data-testid="teacher-nav">
        <NuxtLink
          v-for="item in NAV"
          :key="item.to"
          :to="item.to"
          class="py-2.5 text-sm whitespace-nowrap font-semibold text-slate-500 hover:text-slate-800 border-b-2 border-transparent"
          :exact-active-class="item.exact ? '!text-purple-700 !border-purple-600' : undefined"
          :active-class="item.exact ? undefined : '!text-purple-700 !border-purple-600'"
        >
          {{ item.label }}
        </NuxtLink>
      </nav>
    </header>

    <main class="max-w-5xl mx-auto px-4 py-6 space-y-6">
      <slot />
    </main>
  </div>
</template>
