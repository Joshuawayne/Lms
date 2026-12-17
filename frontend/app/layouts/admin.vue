<!--
  Administrator workspace layout — /admin/*

  Responsibilities:
  1. Authoritative administrator navigation with responsive navy sidebar.
  2. Clear visual hierarchy with Sora (headings), DM Sans (body), and purple actions.
  3. Real-time session expiry posture, AAL2 assurance indicator, and sign-out controls.
  4. Accessible mobile navigation drawer with keyboard ESC handling and focus containment.
-->
<script setup lang="ts">
import NotificationBell from '~/features/notifications/components/NotificationBell.vue'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useAuthSessionStore } from '~/stores/authSession'

const auth = useAuthSessionStore()
const route = useRoute()
const router = useRouter()
const { $api } = useNuxtApp()

const mobileOpen = ref(false)
const signingOut = ref(false)

// Close mobile drawer on route transition
watch(() => route.path, () => {
  mobileOpen.value = false
})

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && mobileOpen.value) {
    mobileOpen.value = false
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown)
})

const isNearExpiry = computed(() => {
  const idleIso = auth.adminEntry?.idle_expires_at ?? auth.currentUser?.session.idle_expires_at
  if (!idleIso) return false
  const remainingMs = new Date(idleIso).getTime() - Date.now()
  return remainingMs > 0 && remainingMs <= 10 * 60 * 1000
})

const adminEmail = computed(() => {
  return auth.currentUser?.email ?? auth.adminEntry?.account_id ?? 'Administrator'
})

const isGlobalAdmin = computed(() => {
  return auth.currentUser?.roles.some(r => r.role === 'administrator' && !r.program_id) ?? true
})

const navLinks: { label: string; to: string; icon: string; exact?: boolean }[] = [
  { label: 'Overview', to: '/admin', icon: 'i-lucide-layout-dashboard', exact: true },
  { label: 'Guardians', to: '/admin/guardians', icon: 'i-lucide-users' },
  { label: 'Learners', to: '/admin/learners', icon: 'i-lucide-graduation-cap' },
  { label: 'Applications', to: '/admin/applications', icon: 'i-lucide-inbox' },
  { label: 'Programs', to: '/admin/programs', icon: 'i-lucide-book-open' },
  { label: 'Reports', to: '/admin/reports', icon: 'i-lucide-file-check' },
  { label: 'Consents & Legal', to: '/admin/consents', icon: 'i-lucide-file-text' },
  { label: 'Email delivery', to: '/admin/settings/email-deliveries', icon: 'i-lucide-mail' },
  { label: 'My Account', to: '/admin/account', icon: 'i-lucide-shield-check', exact: true },
]

const routeLabels: Record<string, string> = {
  admin: 'Overview',
  guardians: 'Guardians',
  learners: 'Learners',
  applications: 'Applications',
  programs: 'Programs',
  consents: 'Consents & Legal',
  account: 'My Account',
  classes: 'Classes',
  schedules: 'Sessions',
  reports: 'Reports',
  settings: 'Settings',
  'email-deliveries': 'Email delivery',
}

// Intermediate paths that have no page of their own: shown as text, not links.
const UNLINKED_CRUMBS = [/^\/admin\/settings$/, /^\/admin\/classes$/, /^\/admin\/schedules$/, /^\/admin\/programs\/[0-9a-f-]{36}$/i]

function isNavActive(to: string, exact = false): boolean {
  if (exact || to === '/admin') {
    return route.path === to
  }
  return route.path === to || route.path.startsWith(`${to}/`)
}

const breadcrumbs = computed(() => {
  const parts = route.path.split('/').filter(Boolean)
  const crumbs: { label: string; to?: string }[] = []
  let acc = ''
  for (let i = 0; i < parts.length; i += 1) {
    acc += `/${parts[i]}`
    const segment = parts[i] ?? ''
    const isLast = i === parts.length - 1
    const isUuid = /^[0-9a-f-]{36}$/i.test(segment)
    const label = isUuid
      ? 'Detail'
      : (routeLabels[segment] ?? segment.replace(/-/g, ' '))
    const linkable = !isLast && !UNLINKED_CRUMBS.some(pattern => pattern.test(acc))
    crumbs.push(linkable ? { label, to: acc } : { label })
  }
  return crumbs
})

async function handleSignOut(scope: 'local' | 'global' = 'local') {
  signingOut.value = true
  try {
    await auth.signOut($api, scope)
    await router.push('/sign-in')
  } catch {
    // Session state cleared even on network interruption
    await router.push('/sign-in')
  } finally {
    signingOut.value = false
  }
}
</script>

<template>
  <div v-if="!auth.isActiveAdminWithAal2" class="min-h-screen bg-slate-50 flex items-center justify-center p-4">
    <slot />
  </div>

  <div v-else class="min-h-screen flex bg-slate-50 text-slate-900 font-sans antialiased">
    <!-- ── Desktop Sidebar ────────────────────────────────────────────────── -->
    <aside
      class="hidden lg:flex flex-col w-64 bg-slate-950 text-slate-200 border-r border-slate-800 shrink-0 select-none z-30"
      aria-label="Admin Navigation"
    >
      <!-- Logo / Portal Brand -->
      <div class="p-5 border-b border-slate-800/80">
        <NuxtLink to="/admin" class="flex items-center gap-3 group focus-visible:outline-2 focus-visible:outline-purple-500 rounded-lg">
          <img
            src="/brand/jenga-code-gradient.svg"
            alt="Jjenga Code"
            class="h-7 w-auto object-contain brightness-110"
          >
          <span class="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-purple-900/60 text-purple-300 border border-purple-700/50">
            Admin
          </span>
        </NuxtLink>
      </div>

      <!-- Navigation links -->
      <nav class="flex-1 px-3 py-5 space-y-1 overflow-y-auto" aria-label="Portal Modules">
        <NuxtLink
          v-for="item in navLinks"
          :key="item.to"
          :to="item.to"
          class="flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium text-slate-300 hover:text-white hover:bg-slate-900/90 transition-colors focus-visible:outline-2 focus-visible:outline-purple-500"
          :class="isNavActive(item.to, item.exact) ? '!bg-purple-600 !text-white font-semibold shadow-sm' : ''"
        >
          <UIcon :name="item.icon" class="w-5 h-5 shrink-0" />
          <span>{{ item.label }}</span>
        </NuxtLink>
      </nav>

      <!-- Sidebar footer / Identity & MFA standing -->
      <div class="p-3 border-t border-slate-800/80 bg-slate-950/60">
        <div class="px-3 py-2 rounded-lg bg-slate-900/70 border border-slate-800 text-xs space-y-1.5 mb-2">
          <div class="flex items-center justify-between">
            <span class="text-slate-400 truncate max-w-[140px]">{{ adminEmail }}</span>
            <span class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-bold bg-emerald-950 text-emerald-400 border border-emerald-800">
              <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
              AAL2
            </span>
          </div>
          <div class="text-[11px] text-slate-500">
            {{ isGlobalAdmin ? 'Global Administrator' : 'Program Administrator' }}
          </div>
        </div>

        <button
          type="button"
          :disabled="signingOut"
          class="w-full flex items-center justify-center gap-2 px-3 py-2 text-xs font-medium text-slate-300 hover:text-white hover:bg-slate-900 rounded-lg transition-colors border border-slate-800 disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-purple-500"
          @click="handleSignOut('local')"
        >
          <UIcon name="i-lucide-log-out" class="w-4 h-4 text-slate-400" />
          <span>{{ signingOut ? 'Signing out…' : 'Sign out' }}</span>
        </button>
      </div>
    </aside>

    <!-- ── Mobile Drawer Backdrop ─────────────────────────────────────────── -->
    <Transition
      enter-active-class="transition-opacity duration-200"
      leave-active-class="transition-opacity duration-150"
      enter-from-class="opacity-0"
      leave-to-class="opacity-0"
    >
      <div
        v-if="mobileOpen"
        class="fixed inset-0 bg-slate-950/70 backdrop-blur-sm z-40 lg:hidden"
        @click="mobileOpen = false"
      />
    </Transition>

    <!-- ── Mobile Drawer Content ──────────────────────────────────────────── -->
    <Transition
      enter-active-class="transition-transform duration-250 ease-out"
      leave-active-class="transition-transform duration-200 ease-in"
      enter-from-class="-translate-x-full"
      leave-to-class="-translate-x-full"
    >
      <aside
        v-if="mobileOpen"
        class="fixed inset-y-0 left-0 w-72 max-w-[85vw] bg-slate-950 text-slate-200 z-50 flex flex-col border-r border-slate-800 lg:hidden shadow-2xl"
        aria-label="Mobile Admin Navigation"
      >
        <div class="p-4 border-b border-slate-800 flex items-center justify-between">
          <div class="flex items-center gap-2">
            <img src="/brand/jenga-code-gradient.svg" alt="Jjenga Code" class="h-6 w-auto">
            <span class="px-2 py-0.5 rounded text-[11px] font-semibold bg-purple-900/60 text-purple-300 border border-purple-700/50">Admin</span>
          </div>
          <button
            type="button"
            class="p-1.5 text-slate-400 hover:text-white rounded-lg hover:bg-slate-900 focus-visible:outline-2 focus-visible:outline-purple-500"
            aria-label="Close navigation"
            @click="mobileOpen = false"
          >
            <UIcon name="i-lucide-x" class="w-5 h-5" />
          </button>
        </div>

        <nav class="flex-1 px-3 py-5 space-y-1 overflow-y-auto">
          <NuxtLink
            v-for="item in navLinks"
            :key="item.to"
            :to="item.to"
            class="flex items-center gap-3 px-3 py-3 rounded-lg text-sm font-medium text-slate-300 hover:text-white hover:bg-slate-900 transition-colors"
            :class="isNavActive(item.to, item.exact) ? '!bg-purple-600 !text-white font-semibold' : ''"
          >
            <UIcon :name="item.icon" class="w-5 h-5" />
            <span>{{ item.label }}</span>
          </NuxtLink>
        </nav>

        <div class="p-4 border-t border-slate-800 space-y-3 bg-slate-950/80">
          <div class="text-xs text-slate-400 truncate">{{ adminEmail }}</div>
          <button
            type="button"
            :disabled="signingOut"
            class="w-full flex items-center justify-center gap-2 px-3 py-2 text-xs font-medium text-slate-200 bg-slate-900 hover:bg-slate-800 rounded-lg border border-slate-700"
            @click="handleSignOut('local')"
          >
            <UIcon name="i-lucide-log-out" class="w-4 h-4" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>
    </Transition>

    <!-- ── Main Workspace ─────────────────────────────────────────────────── -->
    <div class="flex-1 flex flex-col min-w-0">
      <!-- Top header toolbar -->
      <header class="sticky top-0 z-20 bg-white/95 backdrop-blur-md border-b border-slate-200 px-4 sm:px-6 lg:px-10 py-3.5 flex items-center justify-between gap-4">
        <div class="flex items-center gap-3 min-w-0">
          <!-- Mobile Hamburger -->
          <button
            type="button"
            class="lg:hidden p-2 text-slate-600 hover:text-slate-900 hover:bg-slate-100 rounded-lg focus-visible:outline-2 focus-visible:outline-purple-600"
            :aria-expanded="mobileOpen"
            aria-label="Toggle navigation drawer"
            @click="mobileOpen = !mobileOpen"
          >
            <UIcon name="i-lucide-menu" class="w-5 h-5" />
          </button>

          <!-- Breadcrumb trail with nested route awareness -->
          <nav class="flex items-center gap-1.5 text-sm min-w-0 overflow-x-auto" aria-label="Breadcrumb">
            <template v-for="(crumb, index) in breadcrumbs" :key="`${crumb.label}-${index}`">
              <UIcon
                v-if="index > 0"
                name="i-lucide-chevron-right"
                class="w-4 h-4 text-slate-300 shrink-0"
              />
              <NuxtLink
                v-if="crumb.to"
                :to="crumb.to"
                class="text-slate-500 hover:text-purple-600 font-medium whitespace-nowrap"
              >
                {{ crumb.label }}
              </NuxtLink>
              <span
                v-else
                class="font-heading font-semibold text-slate-900 capitalize truncate"
                aria-current="page"
              >
                {{ crumb.label }}
              </span>
            </template>
          </nav>
        </div>

        <!-- Expiry alert & Profile shortcuts -->
        <div class="flex items-center gap-3">
          <NotificationBell />
          <!-- Idle timeout warning badge -->
          <div
            v-if="isNearExpiry"
            class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-50 text-amber-800 border border-amber-200"
          >
            <UIcon name="i-lucide-alert-triangle" class="w-3.5 h-3.5 text-amber-600" />
            <span>Session expiring soon</span>
          </div>

          <NuxtLink
            to="/admin/account"
            class="hidden sm:inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 border border-slate-200 transition-colors"
          >
            <UIcon name="i-lucide-shield-check" class="w-4 h-4 text-purple-600" />
            <span>Assurance AAL2</span>
          </NuxtLink>

          <NuxtLink
            to="/"
            target="_blank"
            class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-slate-600 hover:text-purple-600 hover:bg-slate-100 transition-colors"
            title="Open public website in a new tab"
          >
            <span>Public Site</span>
            <UIcon name="i-lucide-external-link" class="w-3.5 h-3.5" />
          </NuxtLink>
        </div>
      </header>

      <!-- Main Page Content — generous padding for a professional workspace -->
      <main class="flex-1 px-4 py-6 sm:px-6 sm:py-8 lg:px-10 lg:py-10 overflow-y-auto">
        <slot />
      </main>
    </div>
  </div>
</template>
