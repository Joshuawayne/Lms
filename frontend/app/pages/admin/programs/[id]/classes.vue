<!--
  Program Classes Screen — /admin/programs/:id/classes

  Responsibilities:
  1. Lists the classes (teachable groups) of one program with seats filled against class capacity.
  2. Shows program-wide capacity so administrators can see when the program itself is full.
  3. Creates a class: name, schedule notes, dates, optional capacity and optional lead teacher.
  Capacity is a warning, not a wall: enrolling over it needs a recorded reason (on the application).
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

type ClassListing = components['schemas']['ProgramClassListResponse']
type ProgramClass = components['schemas']['ProgramClassResponse']
type TeacherList = components['schemas']['TeacherOptionListResponse']
type TeacherOption = components['schemas']['TeacherOptionResponse']

const route = useRoute()
const { $api } = useNuxtApp()
const programId = String(route.params.id)

const listing = ref<ClassListing | null>(null)
const teachers = ref<TeacherOption[]>([])
const loading = ref(true)
const fetchError = ref<string | null>(null)

const formOpen = ref(false)
const submitting = ref(false)
const formError = ref<string | null>(null)
const form = ref({
  name: '',
  schedule_notes: '',
  starts_on: '',
  ends_on: '',
  capacity: '',
  lead_teacher_account_id: '',
})

function errorDetail(err: unknown, fallback: string): string {
  return (err as { data?: { detail?: string }; message?: string })?.data?.detail
    || (err as { message?: string })?.message
    || fallback
}

async function fetchClasses() {
  loading.value = true
  fetchError.value = null
  try {
    const [classesData, teacherData] = await Promise.all([
      $api<ClassListing>(`/api/v1/admin/programs/${programId}/classes`, { method: 'GET' }),
      $api<TeacherList>('/api/v1/admin/teachers', { method: 'GET', params: { program_id: programId } }),
    ])
    listing.value = classesData
    teachers.value = teacherData.items
  } catch (err: unknown) {
    fetchError.value = errorDetail(err, 'Failed to load classes for this program.')
  } finally {
    loading.value = false
  }
}

function resetForm() {
  form.value = { name: '', schedule_notes: '', starts_on: '', ends_on: '', capacity: '', lead_teacher_account_id: '' }
  formError.value = null
}

const canSubmit = computed(() => form.value.name.trim().length >= 2 && !submitting.value)

async function createClass() {
  if (!canSubmit.value) return
  submitting.value = true
  formError.value = null
  try {
    await $api<ProgramClass>(`/api/v1/admin/programs/${programId}/classes`, {
      method: 'POST',
      body: {
        name: form.value.name.trim(),
        schedule_notes: form.value.schedule_notes.trim() || null,
        starts_on: form.value.starts_on || null,
        ends_on: form.value.ends_on || null,
        capacity: form.value.capacity ? Number(form.value.capacity) : null,
        lead_teacher_account_id: form.value.lead_teacher_account_id || null,
      },
    })
    resetForm()
    formOpen.value = false
    await fetchClasses()
  } catch (err: unknown) {
    formError.value = errorDetail(err, 'Failed to create the class.')
  } finally {
    submitting.value = false
  }
}

function seatsLabel(c: ProgramClass): string {
  return c.capacity ? `${c.active_enrolment_count} / ${c.capacity}` : `${c.active_enrolment_count} enrolled`
}

function fillPercent(c: ProgramClass): number {
  if (!c.capacity) return 0
  return Math.min(100, Math.round((c.active_enrolment_count / c.capacity) * 100))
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
}

onMounted(fetchClasses)

useHead({
  title: computed(() => listing.value ? `${listing.value.program_title} — Classes` : 'Program Classes — Jjenga Code Admin'),
})
</script>

<template>
  <AdminPageShell dense>
    <div class="flex items-center gap-2 text-xs">
      <NuxtLink to="/admin/programs" class="text-purple-600 hover:text-purple-700 font-semibold flex items-center gap-1">
        <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
        Back to Program Catalogue
      </NuxtLink>
    </div>

    <div v-if="loading" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-xs text-slate-400">
      Loading classes…
    </div>

    <div v-else-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">
      {{ fetchError }}
    </div>

    <div v-else-if="listing" class="space-y-6">
      <div class="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div class="space-y-1">
          <h1 class="text-xl font-heading font-bold text-slate-900">{{ listing.program_title }}</h1>
          <div class="flex gap-4 text-xs font-semibold">
            <NuxtLink :to="`/admin/programs/${programId}/skills`" class="text-purple-600 hover:text-purple-700">Skills</NuxtLink>
            <NuxtLink :to="`/admin/programs/${programId}/meeting`" class="text-purple-600 hover:text-purple-700">Meeting view</NuxtLink>
          </div>
          <p class="text-xs text-slate-500">
            Program seats:
            <strong class="text-slate-800">
              {{ listing.program_active_enrolment_count }} enrolled
              {{ listing.program_capacity ? `of ${listing.program_capacity}` : '(no program limit)' }}
            </strong>
            <span v-if="listing.program_is_full" class="ml-2 text-amber-700 font-semibold">Program is full — new enrolments need a reason</span>
          </p>
        </div>
        <UButton
          size="sm"
          color="primary"
          icon="i-lucide-plus"
          class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg shadow-sm shrink-0"
          data-testid="new-class-button"
          @click="formOpen = !formOpen; formError = null"
        >
          {{ formOpen ? 'Close form' : 'New class' }}
        </UButton>
      </div>

      <!-- Create class -->
      <form
        v-if="formOpen"
        class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4 text-xs"
        data-testid="create-class-form"
        @submit.prevent="createClass"
      >
        <h2 class="text-sm font-heading font-semibold text-slate-900">New class</h2>
        <div v-if="formError" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800" role="alert">
          {{ formError }}
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div class="sm:col-span-2">
            <label for="class-name" class="block font-semibold text-slate-700 mb-1">Class name</label>
            <input id="class-name" v-model="form.name" maxlength="120" required class="w-full px-3 py-2 rounded-lg border border-slate-200" placeholder="e.g. Saturday Group A">
          </div>
          <div class="sm:col-span-2">
            <label for="class-schedule" class="block font-semibold text-slate-700 mb-1">Schedule notes</label>
            <input id="class-schedule" v-model="form.schedule_notes" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-slate-200" placeholder="e.g. Saturdays 09:00–12:00, Lab 2">
          </div>
          <div>
            <label for="class-starts" class="block font-semibold text-slate-700 mb-1">Starts on</label>
            <input id="class-starts" v-model="form.starts_on" type="date" class="w-full px-3 py-2 rounded-lg border border-slate-200">
          </div>
          <div>
            <label for="class-ends" class="block font-semibold text-slate-700 mb-1">Ends on</label>
            <input id="class-ends" v-model="form.ends_on" type="date" :min="form.starts_on || undefined" class="w-full px-3 py-2 rounded-lg border border-slate-200">
          </div>
          <div>
            <label for="class-capacity" class="block font-semibold text-slate-700 mb-1">Capacity (leave empty for no limit)</label>
            <input id="class-capacity" v-model="form.capacity" type="number" min="1" class="w-full px-3 py-2 rounded-lg border border-slate-200">
          </div>
          <div>
            <label for="class-teacher" class="block font-semibold text-slate-700 mb-1">Lead teacher</label>
            <select id="class-teacher" v-model="form.lead_teacher_account_id" class="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white">
              <option value="">Not assigned yet</option>
              <option v-for="t in teachers" :key="t.account_id" :value="t.account_id">
                {{ t.display_name ? `${t.display_name} (${t.email})` : t.email }}
              </option>
            </select>
            <p v-if="teachers.length === 0" class="mt-1 text-slate-400">No active teacher accounts yet.</p>
          </div>
        </div>
        <div class="flex justify-end gap-2 pt-2 border-t border-slate-100">
          <UButton size="sm" color="neutral" variant="outline" class="rounded-lg" @click="formOpen = false; resetForm()">Cancel</UButton>
          <UButton size="sm" color="primary" type="submit" :loading="submitting" :disabled="!canSubmit" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg">
            Create class
          </UButton>
        </div>
      </form>

      <!-- Class list -->
      <div v-if="listing.items.length === 0" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-xs text-slate-500">
        No classes yet. Create one so approved applicants can be enrolled.
      </div>
      <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-4" data-testid="class-list">
        <NuxtLink
          v-for="c in listing.items"
          :key="c.id"
          :to="`/admin/classes/${c.id}`"
          class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs hover:border-purple-300 transition space-y-3 block"
        >
          <div class="flex items-start justify-between gap-2">
            <div>
              <h3 class="text-sm font-heading font-semibold text-slate-900">{{ c.name }}</h3>
              <p class="text-[11px] text-slate-500">{{ c.schedule_notes || 'No schedule notes' }}</p>
            </div>
            <span class="inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold capitalize" :class="STATUS_CLASSES[c.status]">
              {{ c.status }}
            </span>
          </div>
          <div class="space-y-1">
            <div class="flex justify-between text-[11px]">
              <span class="text-slate-500">Seats</span>
              <span class="font-semibold" :class="c.is_full ? 'text-amber-700' : 'text-slate-800'">{{ seatsLabel(c) }}</span>
            </div>
            <div v-if="c.capacity" class="h-1.5 rounded-full bg-slate-100 overflow-hidden">
              <div class="h-full rounded-full" :class="c.is_full ? 'bg-amber-500' : 'bg-purple-500'" :style="{ width: `${fillPercent(c)}%` }" />
            </div>
          </div>
          <div class="flex justify-between text-[11px] text-slate-500">
            <span>{{ formatDate(c.starts_on) }} – {{ formatDate(c.ends_on) }}</span>
            <span>{{ c.lead_teacher_email || 'No lead teacher' }}</span>
          </div>
        </NuxtLink>
      </div>
    </div>
  </AdminPageShell>
</template>
