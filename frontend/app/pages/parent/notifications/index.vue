<!--
  Notifications — /parent/notifications

  Everything the school has told this family, newest first, and which updates also come by email.
  The inbox always keeps every message; switching email off never hides anything here. Messages
  about the account itself (like an invitation) are always emailed.
-->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import { timeAgo, useNotifications, type NotificationItem } from '~/features/notifications/composables/useNotifications'

definePageMeta({ layout: 'parent', middleware: 'parent' })
useHead({ title: 'Notifications — Jjenga Code' })

type Prefs = components['schemas']['PreferenceListResponse']
type Pref = components['schemas']['PreferenceResponse']

const { $api } = useNuxtApp()
const { items, unread, error, markRead } = useNotifications({ limit: 50 })
const prefs = ref<Pref[]>([])
const prefError = ref<string | null>(null)
const saving = ref<string | null>(null)

const LABELS: Record<Pref['category'], { title: string, help: string }> = {
  applications: { title: 'Applications and records', help: 'Application received, a place offered, records opened.' },
  live_classes: { title: 'Live classes', help: 'When the teacher starts an online class, with the link to join.' },
}

async function loadPrefs() {
  try {
    prefs.value = (await $api<Prefs>('/api/v1/me/notification-preferences', { method: 'GET' })).items
  } catch (err: unknown) {
    prefError.value = readApiProblem(err)?.detail ?? 'Could not load email settings.'
  }
}

async function toggle(p: Pref) {
  saving.value = p.category
  prefError.value = null
  try {
    prefs.value = (await $api<Prefs>(`/api/v1/me/notification-preferences/${p.category}`, {
      method: 'PUT',
      body: { email_enabled: !p.email_enabled },
    })).items
  } catch (err: unknown) {
    prefError.value = readApiProblem(err)?.detail ?? 'Could not save. Please try again.'
  } finally {
    saving.value = null
  }
}

async function follow(n: NotificationItem) {
  if (!n.read_at) await markRead([n.id])
  if (!n.link_url) return
  if (n.link_is_external) {
    const win = window.open(n.link_url, '_blank', 'noopener,noreferrer')
    if (win) win.opener = null
  } else {
    await navigateTo(n.link_url)
  }
}

onMounted(loadPrefs)
</script>

<template>
  <div class="space-y-6">
    <section class="flex flex-wrap items-end justify-between gap-3">
      <div class="space-y-1">
        <h1 class="text-2xl font-bold text-slate-900">
          Notifications
        </h1>
        <p class="text-sm text-slate-600">
          Updates from the school about your children.
        </p>
      </div>
      <UButton v-if="unread" size="sm" color="neutral" variant="outline" class="rounded-full" @click="markRead()">
        Mark all as read
      </UButton>
    </section>

    <UAlert v-if="error" color="error" variant="subtle" :description="error" />

    <ul v-if="items.length" class="space-y-2">
      <li v-for="n in items" :key="n.id">
        <button
          type="button"
          class="w-full text-left rounded-2xl border bg-white p-4 flex gap-3 hover:border-emerald-300"
          :class="n.read_at ? 'border-stone-200' : 'border-emerald-200 bg-emerald-50/40'"
          data-testid="notification-row"
          @click="follow(n)"
        >
          <span class="mt-1.5 size-2 rounded-full shrink-0" :class="n.read_at ? 'bg-stone-200' : 'bg-emerald-500'" aria-hidden="true" />
          <span class="min-w-0 space-y-1">
            <span class="block font-semibold text-slate-900">{{ n.title }}</span>
            <span class="block text-sm text-slate-700">{{ n.body }}</span>
            <span class="block text-xs text-slate-500">
              {{ timeAgo(n.created_at) }}<template v-if="n.link_label">
                · <span class="font-semibold text-emerald-700">{{ n.link_label }}</span>
              </template>
            </span>
          </span>
        </button>
      </li>
    </ul>
    <p v-else-if="!error" class="rounded-2xl border border-dashed border-stone-300 bg-white p-5 text-sm text-slate-600">
      No notifications yet.
    </p>

    <section class="rounded-2xl border border-stone-200 bg-white p-4 space-y-3" aria-labelledby="email-heading" data-testid="email-preferences">
      <div>
        <h2 id="email-heading" class="font-semibold text-slate-900">
          Also send by email
        </h2>
        <p class="text-xs text-slate-500">
          Everything stays here either way. Account messages, like invitations, are always emailed.
        </p>
      </div>
      <UAlert v-if="prefError" color="error" variant="subtle" :description="prefError" />
      <div v-for="p in prefs" :key="p.category" class="flex items-center justify-between gap-4 border-t border-stone-100 pt-3">
        <div>
          <p class="text-sm font-semibold text-slate-900">
            {{ LABELS[p.category].title }}
          </p>
          <p class="text-xs text-slate-500">
            {{ LABELS[p.category].help }}
          </p>
        </div>
        <button
          type="button"
          role="switch"
          :aria-checked="p.email_enabled"
          :aria-label="`Email for ${LABELS[p.category].title}`"
          :disabled="saving === p.category"
          class="relative inline-flex h-6 w-11 shrink-0 rounded-full transition-colors"
          :class="p.email_enabled ? 'bg-emerald-600' : 'bg-stone-300'"
          :data-testid="`pref-${p.category}`"
          @click="toggle(p)"
        >
          <span class="absolute top-0.5 size-5 rounded-full bg-white shadow transition-all" :class="p.email_enabled ? 'left-[1.35rem]' : 'left-0.5'" />
        </button>
      </div>
    </section>
  </div>
</template>
