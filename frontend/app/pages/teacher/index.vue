<!--
  Teacher home — /teacher ("My classes")

  Lists the classes the signed-in teacher leads, with what needs attention first: registers still to
  take for past or today's sessions, and the next session. Only the teacher's own classes appear;
  the server decides this, not the browser.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type TeacherClass = components['schemas']['TeacherClassResponse']
type TeacherClassList = components['schemas']['TeacherClassListResponse']
type StepList = components['schemas']['TeacherNextStepListResponse']

const { $api } = useNuxtApp()
const classes = ref<TeacherClass[]>([])
const openFollowUps = ref(0)
const loading = ref(true)
const fetchError = ref<string | null>(null)

const pendingRegisters = computed(() => classes.value.reduce((sum, c) => sum + c.registers_to_take, 0))

const now = new Date()
const todayIso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`

async function load() {
  loading.value = true
  fetchError.value = null
  try {
    const [data, steps] = await Promise.all([
      $api<TeacherClassList>('/api/v1/teacher/classes', { method: 'GET' }),
      $api<StepList>('/api/v1/teacher/next-steps', { method: 'GET' }).catch(() => ({ items: [] })),
    ])
    classes.value = data.items
    openFollowUps.value = steps.items.length
  } catch (err: unknown) {
    fetchError.value = (err as { data?: { detail?: string } })?.data?.detail || 'Failed to load your classes.'
  } finally {
    loading.value = false
  }
}

function formatDay(iso: string | null | undefined): string {
  if (!iso) return '—'
  if (iso === todayIso) return 'Today'
  return new Date(iso).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })
}

onMounted(load)
useHead({ title: 'My classes — Jjenga Code Teacher' })
</script>

<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-2xl font-heading font-bold text-slate-900">My classes</h1>
      <p class="text-sm text-slate-500">
        <template v-if="pendingRegisters > 0">
          {{ pendingRegisters }} register{{ pendingRegisters === 1 ? '' : 's' }} still to take.
        </template>
        <template v-else-if="!loading && classes.length">All registers are up to date.</template>
      </p>
    </div>

    <NuxtLink
      v-if="!loading && openFollowUps > 0"
      to="/teacher/observations"
      class="flex items-center justify-between gap-3 bg-white rounded-xl border border-purple-200 p-4 hover:border-purple-400 transition"
      data-testid="follow-ups-banner"
    >
      <span class="text-sm text-slate-700 flex items-center gap-2">
        <UIcon name="i-lucide-flag" class="w-4 h-4 text-purple-600" />
        {{ openFollowUps }} next step{{ openFollowUps === 1 ? '' : 's' }} to follow up with learners
      </span>
      <span class="text-xs font-semibold text-purple-700">Review →</span>
    </NuxtLink>

    <div v-if="loading" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-400">
      Loading your classes…
    </div>
    <div v-else-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">
      {{ fetchError }}
    </div>
    <div v-else-if="classes.length === 0" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-500">
      You are not leading any classes yet. An administrator assigns lead teachers to classes.
    </div>

    <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-4" data-testid="teacher-classes">
      <NuxtLink
        v-for="c in classes"
        :key="c.class_id"
        :to="`/teacher/classes/${c.class_id}`"
        class="block bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs hover:border-purple-300 transition space-y-3"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="min-w-0">
            <h2 class="text-base font-heading font-semibold text-slate-900">{{ c.class_name }}</h2>
            <p class="text-xs text-slate-500 truncate">{{ c.program_title }}</p>
          </div>
          <span
            v-if="c.registers_to_take > 0"
            class="shrink-0 inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200 text-[11px] font-semibold"
          >
            <UIcon name="i-lucide-clipboard-list" class="w-3.5 h-3.5" />
            {{ c.registers_to_take }} to take
          </span>
        </div>
        <div class="grid grid-cols-2 gap-2 text-xs">
          <div class="p-2.5 rounded-xl bg-slate-50 border border-slate-100">
            <span class="block text-[10px] text-slate-400">Learners</span>
            <span class="font-semibold text-slate-800">{{ c.active_learners }}</span>
          </div>
          <div class="p-2.5 rounded-xl bg-slate-50 border border-slate-100">
            <span class="block text-[10px] text-slate-400">Next session</span>
            <span class="font-semibold text-slate-800">
              {{ formatDay(c.next_session_on) }}<template v-if="c.next_session_starts_at"> · {{ c.next_session_starts_at.slice(0, 5) }}</template>
            </span>
          </div>
        </div>
        <p v-if="c.schedule_notes" class="text-[11px] text-slate-500">{{ c.schedule_notes }}</p>
      </NuxtLink>
    </div>
  </div>
</template>
