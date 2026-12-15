<!--
  Live classes — /teacher/live-classes

  Online sessions for the teacher's classes: add the meeting link (Meet, Zoom or a BigBlueButton
  room), start it on the day, and end it with an optional recording link. Attendance is still
  taken in the register — joining a room records nothing about a learner.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { apiErrorDetail, formatShortDay, todayIso } from '~/features/assessments/composables/useObservationFramework'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type Listing = components['schemas']['LiveClassListResponse']
type Item = components['schemas']['LiveClassSessionResponse']

const { $api } = useNuxtApp()
const listing = ref<Listing | null>(null)
const error = ref<string | null>(null)
const editing = ref<string | null>(null)
const ending = ref<string | null>(null)
const link = ref('')
const notes = ref('')
const recording = ref('')
const busy = ref(false)
const rowError = ref<string | null>(null)
const today = todayIso()

const upcoming = computed(() => (listing.value?.items ?? []).filter(i => i.scheduled_on >= today))
const recent = computed(() => (listing.value?.items ?? []).filter(i => i.scheduled_on < today).reverse())

function time(t: string | null | undefined) {
  return t ? t.slice(0, 5) : ''
}

async function load() {
  try {
    listing.value = await $api<Listing>('/api/v1/teacher/live-classes', { method: 'GET' })
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Failed to load your sessions.')
  }
}

function replace(updated: Item) {
  if (!listing.value) return
  listing.value.items = listing.value.items.map(i => (i.session_id === updated.session_id ? updated : i))
}

function edit(i: Item) {
  editing.value = i.session_id
  ending.value = null
  link.value = i.room?.join_url ?? ''
  notes.value = i.room?.notes ?? ''
  rowError.value = null
}

async function call(path: string, method: 'PUT' | 'POST', body?: object): Promise<Item | null> {
  busy.value = true
  rowError.value = null
  try {
    const updated = await $api<Item>(path, { method, body })
    replace(updated)
    return updated
  } catch (err: unknown) {
    rowError.value = apiErrorDetail(err, 'That did not work.')
    return null
  } finally {
    busy.value = false
  }
}

async function saveLink(i: Item) {
  if (await call(`/api/v1/teacher/live-classes/${i.session_id}/room`, 'PUT', { join_url: link.value, notes: notes.value || null })) editing.value = null
}

async function start(i: Item) {
  // Open the tab inside the click so pop-up blockers allow it, then point it at the room.
  const win = window.open('', '_blank')
  if (win) win.opener = null
  const updated = await call(`/api/v1/teacher/live-classes/${i.session_id}/open`, 'POST')
  if (updated?.room && win) win.location.href = updated.room.join_url
  else win?.close()
}

async function end(i: Item) {
  if (await call(`/api/v1/teacher/live-classes/${i.session_id}/end`, 'POST', { recording_url: recording.value || null })) {
    ending.value = null
    recording.value = ''
  }
}

onMounted(load)
useHead({ title: 'Live classes — Jjenga Code Teacher' })
</script>

<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-2xl font-heading font-bold text-slate-900">Live classes</h1>
      <p class="text-sm text-slate-500">
        Add a meeting link to a session, start it on the day, and take the register as usual.
        <template v-if="listing && !listing.bigbluebutton_configured">BigBlueButton isn't connected yet — paste a Meet, Zoom or BigBlueButton link.</template>
      </p>
    </div>
    <p v-if="error" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">{{ error }}</p>
    <p v-if="rowError && !editing && !ending" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs" role="alert">{{ rowError }}</p>

    <section v-for="group in [{ key: 'upcoming', label: 'Today and coming up', items: upcoming }, { key: 'recent', label: 'Last week', items: recent }]" :key="group.key" class="space-y-2">
      <h2 class="text-sm font-semibold text-slate-700">{{ group.label }}</h2>
      <p v-if="listing && !group.items.length" class="text-xs text-slate-400">No sessions.</p>
      <div v-if="group.items.length" class="bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100" :data-testid="`live-${group.key}`">
        <div v-for="i in group.items" :key="i.session_id" class="p-4 space-y-2">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <p class="text-sm font-semibold text-slate-900">
                {{ i.class_name }} · {{ formatShortDay(i.scheduled_on) }}<span v-if="i.starts_at"> · {{ time(i.starts_at) }}–{{ time(i.ends_at) }}</span>
              </p>
              <p class="text-xs text-slate-500">
                <template v-if="i.topic">{{ i.topic }} · </template>
                <template v-if="!i.room">No meeting link yet</template>
                <template v-else-if="i.room.status === 'ready'">Link ready</template>
                <template v-else-if="i.room.status === 'open'"><span class="font-semibold text-emerald-700">Live now</span></template>
                <template v-else>Ended<template v-if="i.room.recording_url"> · recording saved</template></template>
              </p>
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <template v-if="i.room?.status === 'open'">
                <UButton size="sm" :to="i.room.join_url" target="_blank" class="bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg" icon="i-lucide-video">Rejoin</UButton>
                <UButton size="sm" color="neutral" variant="outline" class="rounded-lg bg-white" @click="ending = i.session_id; editing = null">End</UButton>
              </template>
              <UButton v-else-if="i.room?.status === 'ready' && i.scheduled_on === today" size="sm" :loading="busy" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" icon="i-lucide-video" :data-testid="`start-${i.session_id}`" @click="start(i)">Start</UButton>
              <UButton v-if="i.room?.status !== 'ended' && (i.scheduled_on >= today || i.room)" size="sm" color="neutral" variant="ghost" class="rounded-lg" :data-testid="`link-${i.session_id}`" @click="edit(i)">{{ i.room ? 'Edit link' : 'Add link' }}</UButton>
              <a v-if="i.room?.recording_url" :href="i.room.recording_url" target="_blank" rel="noopener noreferrer" class="text-xs font-semibold text-purple-700">Recording</a>
              <NuxtLink v-if="i.scheduled_on <= today" :to="`/teacher/attendance/${i.session_id}`" class="text-xs font-semibold text-slate-600 hover:text-slate-900">Register →</NuxtLink>
            </div>
          </div>
          <p v-if="i.room?.notes && editing !== i.session_id" class="text-xs text-slate-600">{{ i.room.notes }}</p>

          <form v-if="editing === i.session_id" class="flex flex-col sm:flex-row gap-2" @submit.prevent="saveLink(i)">
            <input v-model="link" maxlength="500" class="flex-1 px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="https://meet.google.com/…" data-testid="live-link">
            <input v-model="notes" maxlength="500" class="sm:w-64 px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Notes for you (optional)">
            <UButton type="submit" size="sm" :loading="busy" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" data-testid="save-live-link">Save</UButton>
          </form>
          <form v-if="ending === i.session_id" class="flex flex-col sm:flex-row gap-2" @submit.prevent="end(i)">
            <input v-model="recording" maxlength="500" class="flex-1 px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Recording link (optional, https://…)">
            <UButton type="submit" size="sm" :loading="busy" class="bg-slate-800 hover:bg-slate-900 text-white rounded-lg">End live class</UButton>
          </form>
          <p v-if="rowError && (editing === i.session_id || ending === i.session_id)" class="text-xs text-rose-700">{{ rowError }}</p>
        </div>
      </div>
    </section>
  </div>
</template>
