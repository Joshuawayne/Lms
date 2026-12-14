<!--
  Teacher portal layout — a light, phone-friendly shell (teachers often take the register in class).

  Shows the Jjenga Code mark, "My classes", the signed-in teacher and sign-out. Pages under
  /teacher use the `teacher` middleware; the server enforces the teacher role and class leadership.
-->
<script setup lang="ts">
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
</script>

<template>
  <div class="min-h-screen bg-slate-50 font-sans text-slate-900">
    <header class="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-slate-200">
      <div class="max-w-5xl mx-auto px-4 h-14 flex items-center justify-between gap-3">
        <div class="flex items-center gap-3 min-w-0">
          <NuxtLink to="/teacher" class="flex items-center gap-2 shrink-0" aria-label="My classes">
            <img src="/brand/jenga-code-gradient.svg" alt="Jjenga Code" class="h-6 w-auto">
          </NuxtLink>
          <span class="hidden sm:inline-flex px-2 py-0.5 rounded-md bg-purple-50 text-purple-700 border border-purple-200 text-[11px] font-semibold">
            Teacher
          </span>
          <NuxtLink to="/teacher" class="text-sm font-semibold text-slate-700 hover:text-purple-700">
            My classes
          </NuxtLink>
        </div>
        <div class="flex items-center gap-3 min-w-0">
          <span class="hidden sm:block text-xs text-slate-500 truncate max-w-[14rem]">{{ teacherName }}</span>
          <UButton
            size="xs"
            color="neutral"
            variant="outline"
            icon="i-lucide-log-out"
            :loading="signingOut"
            class="rounded-lg bg-white"
            @click="handleSignOut"
          >
            Sign out
          </UButton>
        </div>
      </div>
    </header>

    <main class="max-w-5xl mx-auto px-4 py-6 space-y-6">
      <slot />
    </main>
  </div>
</template>
