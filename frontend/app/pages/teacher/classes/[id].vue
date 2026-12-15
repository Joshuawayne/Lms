<!--
  Teacher class view — /teacher/classes/:id

  One class the teacher leads, newest needs first: registers to take (past or today, still
  scheduled), who to observe today (fair rotation), each learner with explainable suggestions, then
  upcoming, held and cancelled sessions. Guidance comes from the Python rules on the server.
  A class that is not the teacher's returns "not found" from the server.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import ObserveToday from '~/features/guidance/components/ObserveToday.vue'
import SuggestionList from '~/features/guidance/components/SuggestionList.vue'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type SessionList = components['schemas']['SessionListResponse']
type ClassSession = components['schemas']['ClassSessionResponse']
type Guidance = components['schemas']['ClassGuidanceResponse']

const route = useRoute()
const { $api } = useNuxtApp()
const classId = String(route.params.id)

const listing = ref<SessionList | null>(null)
const guidance = ref<Guidance | null>(null)
const loading = ref(true)
const fetchError = ref<string | null>(null)

const now = new Date()
const todayIso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`

const toTake = computed(() =>
  listing.value?.items.filter(s => s.status === 'scheduled' && s.scheduled_on <= todayIso) ?? [],
)
const upcoming = computed(() =>
  listing.value?.items.filter(s => s.status === 'scheduled' && s.scheduled_on > todayIso) ?? [],
)
// Today's session (if any) so "Observe today" links record the observation against it.
const todaySession = computed(() =>
  listing.value?.items.find(s => s.scheduled_on === todayIso && s.status !== 'cancelled') ?? null,
)
const needsAttention = computed(() =>
  guidance.value?.learners.filter(l => l.suggestions.length > 0) ?? [],
)
const quietLearners = computed(() =>
  guidance.value?.learners.filter(l => l.suggestions.length === 0) ?? [],
)

const past = computed(() =>
  (listing.value?.items.filter(s => s.status !== 'scheduled') ?? []).slice().reverse(),
)

async function load() {
  loading.value = true
  fetchError.value = null
  try {
    const [sessions, guide] = await Promise.all([
      $api<SessionList>(`/api/v1/teacher/classes/${classId}/sessions`, { method: 'GET' }),
      $api<Guidance>(`/api/v1/teacher/classes/${classId}/guidance`, { method: 'GET' }),
    ])
    listing.value = sessions
    guidance.value = guide
  } catch (err: unknown) {
    fetchError.value = (err as { data?: { detail?: string } })?.data?.detail || 'Failed to load this class.'
  } finally {
    loading.value = false
  }
}

function formatDay(iso: string): string {
  if (iso === todayIso) return 'Today'
  return new Date(iso).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })
}

function timeRange(s: ClassSession): string {
  if (!s.starts_at) return ''
  return s.ends_at ? `${s.starts_at.slice(0, 5)}–${s.ends_at.slice(0, 5)}` : s.starts_at.slice(0, 5)
}

onMounted(load)
useHead({ title: computed(() => listing.value ? `${listing.value.class_name} — Jjenga Code Teacher` : 'Class — Jjenga Code Teacher') })
</script>

<template>
  <div class="space-y-6">
    <NuxtLink to="/teacher" class="text-xs text-purple-600 hover:text-purple-700 font-semibold inline-flex items-center gap-1">
      <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
      My classes
    </NuxtLink>

    <div v-if="loading" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-400">Loading…</div>
    <div v-else-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">{{ fetchError }}</div>

    <template v-else-if="listing">
      <h1 class="text-2xl font-heading font-bold text-slate-900">{{ listing.class_name }}</h1>

      <section v-if="toTake.length" class="space-y-2" data-testid="registers-to-take">
        <h2 class="text-sm font-semibold text-amber-800">Registers to take</h2>
        <NuxtLink
          v-for="s in toTake"
          :key="s.id"
          :to="`/teacher/attendance/${s.id}`"
          class="flex items-center justify-between gap-3 bg-white rounded-xl border border-amber-200 p-4 hover:border-amber-400 transition"
        >
          <div class="min-w-0">
            <p class="text-sm font-semibold text-slate-900">{{ formatDay(s.scheduled_on) }} <span class="font-normal text-slate-500">{{ timeRange(s) }}</span></p>
            <p class="text-xs text-slate-500 truncate">{{ s.topic || 'No topic set' }}</p>
          </div>
          <span class="shrink-0 text-xs font-semibold text-purple-700">Take register →</span>
        </NuxtLink>
      </section>

      <ObserveToday
        v-if="guidance && guidance.learners.length"
        :focus="guidance.focus"
        :session-id="todaySession?.id"
        :session-on="todaySession?.scheduled_on"
      />

      <section v-if="guidance && guidance.learners.length" class="space-y-2" data-testid="class-learners">
        <h2 class="text-sm font-semibold text-slate-700">Learners</h2>
        <div class="bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100">
          <NuxtLink
            v-for="l in [...needsAttention, ...quietLearners]"
            :key="l.enrolment_id"
            :to="`/teacher/learners/${l.enrolment_id}`"
            class="flex flex-col sm:flex-row sm:items-start justify-between gap-2 p-4 hover:bg-slate-50 transition"
          >
            <div class="min-w-0 space-y-1.5 flex-1">
              <p class="text-sm font-semibold text-slate-900">{{ l.learner_name }}</p>
              <SuggestionList v-if="l.suggestions.length" :suggestions="l.suggestions" compact />
              <p v-else class="text-[11px] text-slate-400">Nothing to suggest right now.</p>
            </div>
            <div class="shrink-0 text-[11px] text-slate-500 sm:text-right space-y-0.5">
              <p>{{ l.observations_total }} observation{{ l.observations_total === 1 ? '' : 's' }}<template v-if="l.last_observed_on">, last {{ formatDay(l.last_observed_on) }}</template></p>
              <p>{{ l.attendance.present + l.attendance.late }} of {{ l.attendance.held_sessions }} sessions attended</p>
            </div>
          </NuxtLink>
        </div>
      </section>

      <section class="space-y-2">
        <h2 class="text-sm font-semibold text-slate-700">Upcoming</h2>
        <p v-if="!upcoming.length" class="text-xs text-slate-400">No upcoming sessions scheduled.</p>
        <div v-for="s in upcoming" :key="s.id" class="flex items-center justify-between gap-3 bg-white rounded-xl border border-slate-200 p-4">
          <div class="min-w-0">
            <p class="text-sm font-semibold text-slate-900">{{ formatDay(s.scheduled_on) }} <span class="font-normal text-slate-500">{{ timeRange(s) }}</span></p>
            <p class="text-xs text-slate-500 truncate">{{ s.topic || 'No topic set' }}</p>
          </div>
        </div>
      </section>

      <section v-if="past.length" class="space-y-2">
        <h2 class="text-sm font-semibold text-slate-700">Past sessions</h2>
        <NuxtLink
          v-for="s in past"
          :key="s.id"
          :to="s.status === 'cancelled' ? '' : `/teacher/attendance/${s.id}`"
          class="flex items-center justify-between gap-3 bg-white rounded-xl border border-slate-200 p-4"
          :class="s.status === 'cancelled' ? 'pointer-events-none opacity-70' : 'hover:border-slate-300'"
        >
          <div class="min-w-0">
            <p class="text-sm font-semibold text-slate-900">{{ formatDay(s.scheduled_on) }} <span class="font-normal text-slate-500">{{ timeRange(s) }}</span></p>
            <p v-if="s.status === 'cancelled'" class="text-xs text-rose-700">Cancelled: {{ s.cancellation_reason }}</p>
            <p v-else class="text-xs text-slate-500">
              {{ s.counts.present }} present · {{ s.counts.late }} late · {{ s.counts.absent }} absent · {{ s.counts.excused }} excused<template v-if="s.counts.not_recorded"> · {{ s.counts.not_recorded }} not recorded</template>
            </p>
          </div>
          <span v-if="s.status !== 'cancelled'" class="shrink-0 text-xs text-slate-500">Edit</span>
        </NuxtLink>
      </section>
    </template>
  </div>
</template>
