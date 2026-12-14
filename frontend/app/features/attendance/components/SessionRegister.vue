<!--
  SessionRegister — the attendance register used by both the administrator and teacher portals.

  Loads and saves through `endpoint` (GET to read, PUT to save the changed lines only), so each
  portal keeps its own authorization boundary on the server.
  Growth model: "not recorded" stays separate from "absent"; nothing is assumed for unmarked
  learners; the recap hint appears only when the learner was recorded absent last session.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'

type ClassSession = components['schemas']['ClassSessionResponse']
type AttendanceStatus = 'present' | 'late' | 'absent' | 'excused'

interface RegisterLine {
  enrolment_id: string
  learner_name: string
  enrolment_status: string
  status?: AttendanceStatus | null
  note?: string | null
  recap_suggested: boolean
  learner_profile_id?: string | null
}

interface RegisterData {
  session: ClassSession
  class_name: string
  entries: RegisterLine[]
  changed?: number | null
}

const props = defineProps<{
  /** GET/PUT endpoint, e.g. /api/v1/teacher/sessions/{id}/attendance */
  endpoint: string
  /** Optional link for a learner's name (administrators only). */
  learnerLink?: (line: RegisterLine) => string | null
}>()

const emit = defineEmits<{
  loaded: [data: RegisterData]
}>()

const { $api } = useNuxtApp()

const register = ref<RegisterData | null>(null)
const loading = ref(true)
const fetchError = ref<string | null>(null)
const saving = ref(false)
const saveError = ref<string | null>(null)
const notice = ref<string | null>(null)
const draft = ref<Record<string, { status: AttendanceStatus | null, note: string }>>({})

const STATUS_OPTIONS: { value: AttendanceStatus, label: string, active: string }[] = [
  { value: 'present', label: 'Present', active: 'bg-emerald-600 text-white border-emerald-600' },
  { value: 'late', label: 'Late', active: 'bg-amber-500 text-white border-amber-500' },
  { value: 'absent', label: 'Absent', active: 'bg-rose-600 text-white border-rose-600' },
  { value: 'excused', label: 'Excused', active: 'bg-slate-600 text-white border-slate-600' },
]

const now = new Date()
const todayIso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`

const session = computed(() => register.value?.session ?? null)
const isFuture = computed(() => Boolean(session.value && session.value.scheduled_on > todayIso))
const isCancelled = computed(() => session.value?.status === 'cancelled')
const editable = computed(() => Boolean(session.value) && !isFuture.value && !isCancelled.value)

const changedEntries = computed(() => {
  if (!register.value) return []
  return register.value.entries
    .filter((e) => {
      const d = draft.value[e.enrolment_id]
      if (!d || !d.status) return false
      return d.status !== e.status || (d.note.trim() || null) !== (e.note ?? null)
    })
    .map(e => ({
      enrolment_id: e.enrolment_id,
      status: draft.value[e.enrolment_id]!.status as AttendanceStatus,
      note: draft.value[e.enrolment_id]!.note.trim() || null,
    }))
})

const notRecordedCount = computed(() =>
  register.value?.entries.filter(e => e.enrolment_status === 'active' && !draft.value[e.enrolment_id]?.status).length ?? 0,
)

function errorDetail(err: unknown, fallback: string): string {
  return (err as { data?: { detail?: string }; message?: string })?.data?.detail
    || (err as { message?: string })?.message
    || fallback
}

function apply(data: RegisterData) {
  register.value = data
  draft.value = Object.fromEntries(
    data.entries.map(e => [e.enrolment_id, { status: e.status ?? null, note: e.note ?? '' }]),
  )
  emit('loaded', data)
}

async function load() {
  loading.value = true
  fetchError.value = null
  try {
    apply(await $api<RegisterData>(props.endpoint, { method: 'GET' }))
  } catch (err: unknown) {
    fetchError.value = errorDetail(err, 'Failed to load the register.')
  } finally {
    loading.value = false
  }
}

function setStatus(enrolmentId: string, status: AttendanceStatus) {
  const current = draft.value[enrolmentId]
  if (current) current.status = status
}

function markRemainingPresent() {
  for (const line of register.value?.entries ?? []) {
    const d = draft.value[line.enrolment_id]
    if (d && !d.status && line.enrolment_status === 'active') d.status = 'present'
  }
}

async function save() {
  if (!changedEntries.value.length) return
  saving.value = true
  saveError.value = null
  notice.value = null
  try {
    const data = await $api<RegisterData>(props.endpoint, {
      method: 'PUT',
      body: { entries: changedEntries.value },
    })
    apply(data)
    notice.value = `Register saved (${data.changed ?? 0} change${data.changed === 1 ? '' : 's'}).`
  } catch (err: unknown) {
    saveError.value = errorDetail(err, 'Failed to save the register.')
  } finally {
    saving.value = false
  }
}

function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="loading" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-xs text-slate-400">
      Loading register…
    </div>

    <div v-else-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">
      {{ fetchError }}
    </div>

    <div v-else-if="register && session" class="space-y-6">
      <div class="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-xs flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
        <div class="space-y-1">
          <p class="text-[11px] font-bold uppercase tracking-wider text-purple-700">{{ register.class_name }}</p>
          <h1 class="text-xl font-heading font-bold text-slate-900">{{ formatDate(session.scheduled_on) }}</h1>
          <p class="text-xs text-slate-500">
            <template v-if="session.starts_at">{{ session.starts_at.slice(0, 5) }}<template v-if="session.ends_at">–{{ session.ends_at.slice(0, 5) }}</template> · </template>
            {{ session.topic || 'No topic set' }}
          </p>
        </div>
        <div class="text-xs text-slate-600 sm:text-right space-y-0.5 shrink-0">
          <p><strong class="text-slate-900">{{ session.counts.recorded }}</strong> of {{ session.counts.active_roster }} recorded</p>
          <p class="capitalize">Session: {{ session.status }}</p>
        </div>
      </div>

      <div v-if="isFuture" class="p-3 rounded-lg bg-indigo-50 border border-indigo-200 text-indigo-800 text-xs">
        This session is in the future. The register opens on {{ formatDate(session.scheduled_on) }}.
      </div>
      <div v-if="isCancelled" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs">
        This session was cancelled: {{ session.cancellation_reason }}
      </div>
      <div v-if="notice" class="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs" role="status">{{ notice }}</div>
      <div v-if="saveError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs" role="alert">{{ saveError }}</div>

      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4" data-testid="register">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 class="text-base font-heading font-semibold text-slate-900">Register</h2>
            <p class="text-xs text-slate-500">"Not recorded" is kept separate from "absent"; nothing is assumed for unmarked learners.</p>
          </div>
          <UButton
            v-if="editable && notRecordedCount > 0"
            size="xs"
            color="neutral"
            variant="outline"
            icon="i-lucide-check-check"
            class="rounded-lg bg-white shrink-0"
            data-testid="mark-present"
            @click="markRemainingPresent"
          >
            Mark {{ notRecordedCount }} not yet recorded as present
          </UButton>
        </div>

        <p v-if="register.entries.length === 0" class="py-6 text-center text-xs text-slate-400">No learners are enrolled in this class.</p>

        <ul v-else class="divide-y divide-slate-100">
          <li v-for="e in register.entries" :key="e.enrolment_id" class="py-3 space-y-2">
            <div class="flex flex-col md:flex-row md:items-center justify-between gap-2">
              <div class="min-w-0">
                <NuxtLink v-if="learnerLink && learnerLink(e)" :to="learnerLink(e)!" class="text-sm font-semibold text-slate-900 hover:text-purple-700">{{ e.learner_name }}</NuxtLink>
                <span v-else class="text-sm font-semibold text-slate-900">{{ e.learner_name }}</span>
                <span v-if="e.enrolment_status !== 'active'" class="ml-2 text-[11px] text-slate-400 capitalize">({{ e.enrolment_status }})</span>
                <p v-if="e.recap_suggested" class="text-[11px] text-amber-700 flex items-center gap-1 mt-0.5">
                  <UIcon name="i-lucide-rotate-ccw" class="w-3.5 h-3.5" />
                  Missed the previous session: offer a quick recap.
                </p>
              </div>
              <div class="flex flex-wrap items-center gap-1.5" role="radiogroup" :aria-label="`Attendance for ${e.learner_name}`">
                <span v-if="!draft[e.enrolment_id]?.status" class="px-2 py-1 rounded text-[11px] text-slate-400 border border-dashed border-slate-300">Not recorded</span>
                <button
                  v-for="opt in STATUS_OPTIONS"
                  :key="opt.value"
                  type="button"
                  role="radio"
                  :aria-checked="draft[e.enrolment_id]?.status === opt.value"
                  :disabled="!editable || e.enrolment_status !== 'active'"
                  class="px-3 py-1.5 rounded-lg border text-xs font-semibold transition disabled:opacity-50"
                  :class="draft[e.enrolment_id]?.status === opt.value ? opt.active : 'bg-white text-slate-600 border-slate-200 hover:border-slate-300'"
                  @click="setStatus(e.enrolment_id, opt.value)"
                >
                  {{ opt.label }}
                </button>
              </div>
            </div>
            <input
              v-if="draft[e.enrolment_id] && draft[e.enrolment_id]!.status && draft[e.enrolment_id]!.status !== 'present'"
              v-model="draft[e.enrolment_id]!.note"
              :disabled="!editable"
              maxlength="300"
              class="w-full md:w-2/3 px-3 py-1.5 rounded-lg border border-slate-200 text-xs"
              :placeholder="`Optional note, e.g. ${draft[e.enrolment_id]!.status === 'late' ? 'bus delayed' : 'unwell, parent called'}`"
            >
          </li>
        </ul>

        <div v-if="editable" class="flex items-center justify-end gap-3 pt-2 border-t border-slate-100">
          <span class="text-xs text-slate-500">{{ changedEntries.length }} unsaved change{{ changedEntries.length === 1 ? '' : 's' }}</span>
          <UButton size="sm" color="primary" :loading="saving" :disabled="changedEntries.length === 0" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" data-testid="save-register" @click="save">
            Save register
          </UButton>
        </div>
      </div>
    </div>
  </div>
</template>
