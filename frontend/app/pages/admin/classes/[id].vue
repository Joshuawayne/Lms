<!--
  Class Detail Screen — /admin/classes/:id

  Responsibilities:
  1. Shows one class: program, schedule, dates, lead teacher, seats against class and program capacity.
  2. Edits the class, including its lifecycle (planned -> active -> completed, or cancelled).
     Edits send expected_updated_at; a stale edit reloads and asks the administrator to retry.
  3. Shows the roster (active first, then past enrolments) and withdraws a learner with a reason.
     Withdrawal keeps the enrolment record and its history.
  4. Schedules sessions (one date or weekly) and links each session to its attendance register.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

type ClassDetail = components['schemas']['ProgramClassDetailResponse']
type ProgramClass = components['schemas']['ProgramClassResponse']
type Enrolment = components['schemas']['EnrolmentResponse']
type TeacherList = components['schemas']['TeacherOptionListResponse']
type TeacherOption = components['schemas']['TeacherOptionResponse']
type ClassStatus = ProgramClass['status']
type SessionList = components['schemas']['SessionListResponse']
type ClassSession = components['schemas']['ClassSessionResponse']
type ScheduleResult = components['schemas']['ScheduleSessionsResponse']

const route = useRoute()
const { $api } = useNuxtApp()
const classId = String(route.params.id)

const detail = ref<ClassDetail | null>(null)
const teachers = ref<TeacherOption[]>([])
const loading = ref(true)
const fetchError = ref<string | null>(null)

const editing = ref(false)
const saving = ref(false)
const editError = ref<string | null>(null)
const edit = ref({
  name: '',
  schedule_notes: '',
  starts_on: '',
  ends_on: '',
  capacity: '',
  lead_teacher_account_id: '',
  status: 'planned' as ClassStatus,
})

const withdrawTarget = ref<Enrolment | null>(null)
const withdrawReason = ref('')
const withdrawing = ref(false)
const withdrawError = ref<string | null>(null)
const notice = ref<string | null>(null)

// Sessions
const sessions = ref<ClassSession[]>([])
const scheduleOpen = ref(false)
const scheduling = ref(false)
const scheduleError = ref<string | null>(null)
const schedule = ref({ first_date: '', repeat_weekly_until: '', starts_at: '', ends_at: '', topic: '' })
const cancelTarget = ref<ClassSession | null>(null)
const cancelReason = ref('')
const cancelling = ref(false)
const cancelError = ref<string | null>(null)

async function fetchSessions() {
  try {
    const data = await $api<SessionList>(`/api/v1/admin/classes/${classId}/sessions`, { method: 'GET' })
    sessions.value = data.items
  } catch {
    sessions.value = []
  }
}

async function scheduleSessions() {
  if (!schedule.value.first_date) return
  scheduling.value = true
  scheduleError.value = null
  try {
    const result = await $api<ScheduleResult>(`/api/v1/admin/classes/${classId}/sessions`, {
      method: 'POST',
      body: {
        first_date: schedule.value.first_date,
        repeat_weekly_until: schedule.value.repeat_weekly_until || null,
        starts_at: schedule.value.starts_at || null,
        ends_at: schedule.value.ends_at || null,
        topic: schedule.value.topic.trim() || null,
      },
    })
    notice.value = result.skipped
      ? `${result.created} session(s) scheduled; ${result.skipped} date(s) already had a session.`
      : `${result.created} session(s) scheduled.`
    scheduleOpen.value = false
    schedule.value = { first_date: '', repeat_weekly_until: '', starts_at: '', ends_at: '', topic: '' }
    await fetchSessions()
  } catch (err: unknown) {
    scheduleError.value = errorDetail(err, 'Failed to schedule sessions.')
  } finally {
    scheduling.value = false
  }
}

async function confirmCancel() {
  if (!cancelTarget.value || cancelReason.value.trim().length < 5) return
  cancelling.value = true
  cancelError.value = null
  try {
    await $api(`/api/v1/admin/sessions/${cancelTarget.value.id}/cancel`, {
      method: 'POST',
      body: { reason: cancelReason.value.trim() },
    })
    cancelTarget.value = null
    await fetchSessions()
  } catch (err: unknown) {
    cancelError.value = errorDetail(err, 'Failed to cancel the session.')
  } finally {
    cancelling.value = false
  }
}

function formatTime(t: string | null | undefined): string {
  return t ? t.slice(0, 5) : ''
}

const now = new Date()
const todayIso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`

const NEXT_STATUSES: Record<ClassStatus, ClassStatus[]> = {
  planned: ['planned', 'active', 'cancelled'],
  active: ['active', 'completed', 'cancelled'],
  completed: ['completed'],
  cancelled: ['cancelled'],
}

const programClass = computed(() => detail.value?.program_class ?? null)
const isFinal = computed(() => programClass.value?.status === 'completed' || programClass.value?.status === 'cancelled')
const activeRoster = computed(() => detail.value?.roster.filter(e => e.status === 'active') ?? [])
const pastRoster = computed(() => detail.value?.roster.filter(e => e.status !== 'active') ?? [])

function errorDetail(err: unknown, fallback: string): string {
  return (err as { data?: { detail?: string }; message?: string })?.data?.detail
    || (err as { message?: string })?.message
    || fallback
}

function statusCode(err: unknown): number | undefined {
  return (err as { statusCode?: number; status?: number })?.statusCode ?? (err as { status?: number })?.status
}

async function fetchDetail() {
  loading.value = true
  fetchError.value = null
  try {
    detail.value = await $api<ClassDetail>(`/api/v1/admin/classes/${classId}`, { method: 'GET' })
    const teacherData = await $api<TeacherList>('/api/v1/admin/teachers', {
      method: 'GET',
      params: { program_id: detail.value.program_class.program_id },
    })
    teachers.value = teacherData.items
  } catch (err: unknown) {
    fetchError.value = errorDetail(err, 'Failed to load the class.')
  } finally {
    loading.value = false
  }
}

function startEdit() {
  const c = programClass.value
  if (!c) return
  edit.value = {
    name: c.name,
    schedule_notes: c.schedule_notes ?? '',
    starts_on: c.starts_on ?? '',
    ends_on: c.ends_on ?? '',
    capacity: c.capacity ? String(c.capacity) : '',
    lead_teacher_account_id: c.lead_teacher_account_id ?? '',
    status: c.status,
  }
  editError.value = null
  notice.value = null
  editing.value = true
}

async function saveEdit() {
  const c = programClass.value
  if (!c || edit.value.name.trim().length < 2) return
  saving.value = true
  editError.value = null
  try {
    await $api<ProgramClass>(`/api/v1/admin/classes/${classId}`, {
      method: 'PUT',
      body: {
        name: edit.value.name.trim(),
        schedule_notes: edit.value.schedule_notes.trim() || null,
        starts_on: edit.value.starts_on || null,
        ends_on: edit.value.ends_on || null,
        capacity: edit.value.capacity ? Number(edit.value.capacity) : null,
        lead_teacher_account_id: edit.value.lead_teacher_account_id || null,
        status: edit.value.status,
        expected_updated_at: c.updated_at,
      },
    })
    editing.value = false
    notice.value = 'Class updated.'
    await fetchDetail()
  } catch (err: unknown) {
    if (statusCode(err) === 409) {
      await fetchDetail()
      startEdit()
      editError.value = 'Someone else changed this class while you were editing. The latest version has been loaded; check it and save again.'
    } else {
      editError.value = errorDetail(err, 'Failed to update the class.')
    }
  } finally {
    saving.value = false
  }
}

function openWithdraw(e: Enrolment) {
  withdrawTarget.value = e
  withdrawReason.value = ''
  withdrawError.value = null
}

async function confirmWithdraw() {
  if (!withdrawTarget.value || withdrawReason.value.trim().length < 5) return
  withdrawing.value = true
  withdrawError.value = null
  try {
    await $api<Enrolment>(`/api/v1/admin/enrolments/${withdrawTarget.value.id}/withdraw`, {
      method: 'POST',
      body: { reason: withdrawReason.value.trim() },
    })
    notice.value = `${withdrawTarget.value.learner_name ?? 'Learner'} was withdrawn from the class.`
    withdrawTarget.value = null
    await fetchDetail()
  } catch (err: unknown) {
    withdrawError.value = errorDetail(err, 'Failed to withdraw the learner.')
  } finally {
    withdrawing.value = false
  }
}

function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}

const STATUS_CLASSES: Record<string, string> = {
  planned: 'bg-indigo-50 text-indigo-700 border border-indigo-200',
  active: 'bg-emerald-50 text-emerald-700 border border-emerald-200',
  completed: 'bg-slate-100 text-slate-600 border border-slate-200',
  cancelled: 'bg-rose-50 text-rose-700 border border-rose-200',
  withdrawn: 'bg-slate-100 text-slate-600 border border-slate-200',
}

onMounted(async () => {
  await fetchDetail()
  await fetchSessions()
})

useHead({
  title: computed(() => programClass.value ? `${programClass.value.name} — Class` : 'Class — Jjenga Code Admin'),
})
</script>

<template>
  <AdminPageShell dense>
    <div class="flex items-center gap-2 text-xs">
      <NuxtLink
        :to="programClass ? `/admin/programs/${programClass.program_id}/classes` : '/admin/programs'"
        class="text-purple-600 hover:text-purple-700 font-semibold flex items-center gap-1"
      >
        <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
        Back to program classes
      </NuxtLink>
    </div>

    <div v-if="loading && !detail" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-xs text-slate-400">
      Loading class…
    </div>

    <div v-else-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">
      {{ fetchError }}
    </div>

    <div v-else-if="detail && programClass" class="space-y-6">
      <div v-if="notice" class="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs" role="status">
        {{ notice }}
      </div>

      <!-- Header -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-xs flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
        <div class="space-y-1">
          <div class="flex items-center gap-3">
            <h1 class="text-xl font-heading font-bold text-slate-900">{{ programClass.name }}</h1>
            <span class="inline-flex px-2.5 py-0.5 rounded-full text-[11px] font-semibold capitalize" :class="STATUS_CLASSES[programClass.status]">
              {{ programClass.status }}
            </span>
          </div>
          <p class="text-xs text-slate-500">{{ detail.program_title }}</p>
          <p class="text-xs text-slate-500">{{ programClass.schedule_notes || 'No schedule notes' }} · {{ formatDate(programClass.starts_on) }} – {{ formatDate(programClass.ends_on) }}</p>
          <p class="text-xs text-slate-500">Lead teacher: <strong class="text-slate-800">{{ programClass.lead_teacher_email || 'Not assigned' }}</strong></p>
        </div>
        <div class="text-xs text-slate-600 sm:text-right space-y-0.5 shrink-0">
          <p>
            Class seats:
            <strong :class="programClass.is_full ? 'text-amber-700' : 'text-slate-900'">
              {{ programClass.active_enrolment_count }}{{ programClass.capacity ? ` / ${programClass.capacity}` : '' }}
            </strong>
          </p>
          <p>
            Program seats:
            <strong class="text-slate-900">{{ detail.program_active_enrolment_count }}{{ detail.program_capacity ? ` / ${detail.program_capacity}` : '' }}</strong>
          </p>
          <UButton
            v-if="!isFinal && !editing"
            size="xs"
            color="neutral"
            variant="outline"
            icon="i-lucide-pencil"
            class="mt-2 rounded-lg bg-white"
            @click="startEdit"
          >
            Edit class
          </UButton>
        </div>
      </div>

      <!-- Edit -->
      <form v-if="editing" class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4 text-xs" data-testid="edit-class-form" @submit.prevent="saveEdit">
        <h2 class="text-sm font-heading font-semibold text-slate-900">Edit class</h2>
        <div v-if="editError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800" role="alert">{{ editError }}</div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div class="sm:col-span-2">
            <label for="edit-name" class="block font-semibold text-slate-700 mb-1">Class name</label>
            <input id="edit-name" v-model="edit.name" maxlength="120" required class="w-full px-3 py-2 rounded-lg border border-slate-200">
          </div>
          <div class="sm:col-span-2">
            <label for="edit-schedule" class="block font-semibold text-slate-700 mb-1">Schedule notes</label>
            <input id="edit-schedule" v-model="edit.schedule_notes" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-slate-200">
          </div>
          <div>
            <label for="edit-starts" class="block font-semibold text-slate-700 mb-1">Starts on</label>
            <input id="edit-starts" v-model="edit.starts_on" type="date" class="w-full px-3 py-2 rounded-lg border border-slate-200">
          </div>
          <div>
            <label for="edit-ends" class="block font-semibold text-slate-700 mb-1">Ends on</label>
            <input id="edit-ends" v-model="edit.ends_on" type="date" :min="edit.starts_on || undefined" class="w-full px-3 py-2 rounded-lg border border-slate-200">
          </div>
          <div>
            <label for="edit-capacity" class="block font-semibold text-slate-700 mb-1">Capacity (empty = no limit)</label>
            <input id="edit-capacity" v-model="edit.capacity" type="number" min="1" class="w-full px-3 py-2 rounded-lg border border-slate-200">
          </div>
          <div>
            <label for="edit-teacher" class="block font-semibold text-slate-700 mb-1">Lead teacher</label>
            <select id="edit-teacher" v-model="edit.lead_teacher_account_id" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white">
              <option value="">Not assigned</option>
              <option v-for="t in teachers" :key="t.account_id" :value="t.account_id">
                {{ t.display_name ? `${t.display_name} (${t.email})` : t.email }}
              </option>
            </select>
          </div>
          <div>
            <label for="edit-status" class="block font-semibold text-slate-700 mb-1">Status</label>
            <select id="edit-status" v-model="edit.status" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white capitalize">
              <option v-for="s in NEXT_STATUSES[programClass.status]" :key="s" :value="s">{{ s }}</option>
            </select>
            <p v-if="edit.status === 'completed' || edit.status === 'cancelled'" class="mt-1 text-amber-700">
              This is final: the class can't be edited or enrolled into afterwards.
            </p>
          </div>
        </div>
        <div class="flex justify-end gap-2 pt-2 border-t border-slate-100">
          <UButton size="sm" color="neutral" variant="outline" class="rounded-lg" @click="editing = false">Cancel</UButton>
          <UButton size="sm" color="primary" type="submit" :loading="saving" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg">Save changes</UButton>
        </div>
      </form>

      <!-- Sessions -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4" data-testid="class-sessions">
        <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2">
          <div>
            <h2 class="text-base font-heading font-semibold text-slate-900">Sessions &amp; attendance</h2>
            <p class="text-xs text-slate-500">Attendance gives each piece of learning evidence a date. It is context only and never feeds a score.</p>
          </div>
          <UButton
            v-if="!isFinal"
            size="xs"
            color="neutral"
            variant="outline"
            icon="i-lucide-calendar-plus"
            class="rounded-lg bg-white shrink-0"
            data-testid="schedule-button"
            @click="scheduleOpen = !scheduleOpen; scheduleError = null"
          >
            {{ scheduleOpen ? 'Close' : 'Schedule sessions' }}
          </UButton>
        </div>

        <form v-if="scheduleOpen" class="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3 text-xs" data-testid="schedule-form" @submit.prevent="scheduleSessions">
          <div v-if="scheduleError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800" role="alert">{{ scheduleError }}</div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label for="sched-first" class="block font-semibold text-slate-700 mb-1">First session date</label>
              <input id="sched-first" v-model="schedule.first_date" type="date" required class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white">
            </div>
            <div>
              <label for="sched-until" class="block font-semibold text-slate-700 mb-1">Repeat weekly until (optional)</label>
              <input id="sched-until" v-model="schedule.repeat_weekly_until" type="date" :min="schedule.first_date || undefined" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white">
            </div>
            <div>
              <label for="sched-start" class="block font-semibold text-slate-700 mb-1">Starts at</label>
              <input id="sched-start" v-model="schedule.starts_at" type="time" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white">
            </div>
            <div>
              <label for="sched-end" class="block font-semibold text-slate-700 mb-1">Ends at</label>
              <input id="sched-end" v-model="schedule.ends_at" type="time" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white">
            </div>
            <div class="sm:col-span-2">
              <label for="sched-topic" class="block font-semibold text-slate-700 mb-1">Topic (optional)</label>
              <input id="sched-topic" v-model="schedule.topic" maxlength="200" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white" placeholder="e.g. Loops with robots">
            </div>
          </div>
          <p class="text-slate-500">Dates that already have a session at the same time are skipped, so scheduling twice is safe.</p>
          <div class="flex justify-end">
            <UButton size="sm" color="primary" type="submit" :loading="scheduling" :disabled="!schedule.first_date" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg">Schedule</UButton>
          </div>
        </form>

        <p v-if="sessions.length === 0" class="py-4 text-center text-xs text-slate-400">No sessions scheduled yet.</p>
        <ul v-else class="divide-y divide-slate-100 text-xs">
          <li v-for="s in sessions" :key="s.id" class="py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div class="min-w-0">
              <span class="font-semibold text-slate-900">{{ formatDate(s.scheduled_on) }}</span>
              <span v-if="s.starts_at" class="text-slate-500"> · {{ formatTime(s.starts_at) }}<template v-if="s.ends_at">–{{ formatTime(s.ends_at) }}</template></span>
              <span v-if="s.topic" class="text-slate-500"> · {{ s.topic }}</span>
              <p v-if="s.status === 'cancelled'" class="text-rose-700">Cancelled: {{ s.cancellation_reason }}</p>
              <p v-else-if="s.counts.recorded > 0" class="text-slate-500">
                {{ s.counts.present }} present · {{ s.counts.late }} late · {{ s.counts.absent }} absent · {{ s.counts.excused }} excused<template v-if="s.counts.not_recorded"> · {{ s.counts.not_recorded }} not recorded</template>
              </p>
            </div>
            <div class="flex items-center gap-2 shrink-0">
              <span class="inline-flex px-2 py-0.5 rounded text-[11px] font-medium capitalize" :class="{ 'bg-indigo-50 text-indigo-700 border border-indigo-200': s.status === 'scheduled', 'bg-emerald-50 text-emerald-700 border border-emerald-200': s.status === 'held', 'bg-rose-50 text-rose-700 border border-rose-200': s.status === 'cancelled' }">{{ s.status }}</span>
              <NuxtLink v-if="s.status !== 'cancelled'" :to="`/admin/schedules/${s.id}`">
                <UButton size="xs" color="neutral" variant="outline" class="rounded-lg bg-white">
                  {{ s.scheduled_on > todayIso ? 'View' : s.counts.recorded ? 'Edit register' : 'Take register' }}
                </UButton>
              </NuxtLink>
              <UButton v-if="s.status === 'scheduled' && s.counts.recorded === 0" size="xs" color="neutral" variant="ghost" class="rounded-lg" @click="cancelTarget = s; cancelReason = ''; cancelError = null">Cancel</UButton>
            </div>
          </li>
        </ul>
      </div>

      <!-- Roster -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4" data-testid="class-roster">
        <div>
          <h2 class="text-base font-heading font-semibold text-slate-900">Roster ({{ activeRoster.length }} active)</h2>
          <p class="text-xs text-slate-500">Learners are enrolled from their approved application. Open an application to place a learner here.</p>
        </div>

        <p v-if="detail.roster.length === 0" class="py-6 text-center text-xs text-slate-400">No learners enrolled yet.</p>

        <div v-else class="overflow-x-auto">
          <table class="w-full text-left text-xs text-slate-600">
            <thead class="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider font-semibold border-b border-slate-200">
              <tr>
                <th class="py-2.5 px-3">Learner</th>
                <th class="py-2.5 px-3">Status</th>
                <th class="py-2.5 px-3">Enrolled</th>
                <th class="py-2.5 px-3">Notes</th>
                <th class="py-2.5 px-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="e in [...activeRoster, ...pastRoster]" :key="e.id" class="hover:bg-slate-50/80 align-top">
                <td class="py-3 px-3">
                  <NuxtLink :to="`/admin/learners/${e.learner_profile_id}`" class="font-semibold text-slate-900 hover:text-purple-700">{{ e.learner_name }}</NuxtLink>
                  <NuxtLink v-if="e.application_id" :to="`/admin/applications/${e.application_id}`" class="block text-[11px] text-purple-600 hover:text-purple-700">Application →</NuxtLink>
                </td>
                <td class="py-3 px-3">
                  <span class="inline-flex px-2 py-0.5 rounded text-[11px] font-medium capitalize" :class="STATUS_CLASSES[e.status]">{{ e.status }}</span>
                  <p v-if="e.withdrawal_reason" class="mt-1 text-[11px] text-slate-500">{{ e.withdrawal_reason }}</p>
                </td>
                <td class="py-3 px-3">{{ formatDate(e.enrolled_at) }}</td>
                <td class="py-3 px-3 max-w-xs">
                  <p v-if="e.notes">{{ e.notes }}</p>
                  <p v-if="e.capacity_override_reason" class="text-amber-700">Over capacity: {{ e.capacity_override_reason }}</p>
                  <p v-if="!e.notes && !e.capacity_override_reason" class="text-slate-300">—</p>
                </td>
                <td class="py-3 px-3 text-right">
                  <UButton v-if="e.status === 'active'" size="xs" color="neutral" variant="outline" class="rounded-lg bg-white" @click="openWithdraw(e)">
                    Withdraw
                  </UButton>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- Cancel session dialog -->
    <div v-if="cancelTarget" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
      <form class="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-200 space-y-4 text-xs" role="dialog" aria-modal="true" aria-labelledby="cancel-title" @submit.prevent="confirmCancel">
        <h2 id="cancel-title" class="text-base font-heading font-semibold text-slate-900">Cancel the session on {{ formatDate(cancelTarget.scheduled_on) }}?</h2>
        <div v-if="cancelError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800" role="alert">{{ cancelError }}</div>
        <div>
          <label for="cancel-reason" class="block font-semibold text-slate-700 mb-1">Reason</label>
          <input id="cancel-reason" v-model="cancelReason" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-slate-200" placeholder="e.g. Public holiday">
        </div>
        <div class="flex justify-end gap-2 pt-2 border-t border-slate-100">
          <UButton size="sm" color="neutral" variant="outline" class="rounded-lg" @click="cancelTarget = null">Keep session</UButton>
          <UButton size="sm" color="error" type="submit" :loading="cancelling" :disabled="cancelReason.trim().length < 5" class="rounded-lg">Cancel session</UButton>
        </div>
      </form>
    </div>

    <!-- Withdraw dialog -->
    <div v-if="withdrawTarget" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
      <form class="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-200 space-y-4 text-xs" role="dialog" aria-modal="true" aria-labelledby="withdraw-title" @submit.prevent="confirmWithdraw">
        <h2 id="withdraw-title" class="text-base font-heading font-semibold text-slate-900">Withdraw {{ withdrawTarget.learner_name }}?</h2>
        <p class="text-slate-500">The seat is freed. The enrolment record and its history are kept, and the application can't be enrolled again; a returning learner applies afresh.</p>
        <div v-if="withdrawError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800" role="alert">{{ withdrawError }}</div>
        <div>
          <label for="withdraw-reason" class="block font-semibold text-slate-700 mb-1">Reason (kept in the audit trail)</label>
          <textarea id="withdraw-reason" v-model="withdrawReason" rows="3" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-slate-200" placeholder="At least 5 characters" />
        </div>
        <div class="flex justify-end gap-2 pt-2 border-t border-slate-100">
          <UButton size="sm" color="neutral" variant="outline" class="rounded-lg" @click="withdrawTarget = null">Cancel</UButton>
          <UButton size="sm" color="error" type="submit" :loading="withdrawing" :disabled="withdrawReason.trim().length < 5" class="rounded-lg">Withdraw learner</UButton>
        </div>
      </form>
    </div>
  </AdminPageShell>
</template>
