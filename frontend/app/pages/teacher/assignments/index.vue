<!--
  Assignments — /teacher/assignments[?class=<id>]

  Every assignment of one of the teacher's classes, with how many learners have not started,
  submitted (waiting for feedback), were asked to revise, or have been reviewed.
-->
<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'
import { CATEGORY_LABELS } from '~/features/activities/blocks/registry'
import { apiErrorDetail, formatShortDay } from '~/features/assessments/composables/useObservationFramework'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type TeacherClass = components['schemas']['TeacherClassResponse']
type Assignment = components['schemas']['AssignmentSummaryResponse']

const route = useRoute()
const router = useRouter()
const { $api } = useNuxtApp()
const classes = ref<TeacherClass[]>([])
const classId = ref(typeof route.query.class === 'string' ? route.query.class : '')
const items = ref<Assignment[]>([])
const loading = ref(false)
const error = ref<string | null>(null)

async function loadItems() {
  if (!classId.value) return
  loading.value = true
  error.value = null
  try {
    items.value = (await $api<components['schemas']['AssignmentListResponse']>(`/api/v1/teacher/classes/${classId.value}/assignments`, { method: 'GET' })).items
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not load assignments.')
  } finally {
    loading.value = false
  }
}

watch(classId, (id) => {
  router.replace({ query: id ? { class: id } : {} })
  loadItems()
})

onMounted(async () => {
  try {
    classes.value = (await $api<components['schemas']['TeacherClassListResponse']>('/api/v1/teacher/classes', { method: 'GET' })).items
    if (!classId.value && classes.value[0]) classId.value = classes.value[0].class_id
    else await loadItems()
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not load your classes.')
  }
})
useHead({ title: 'Assignments — Jjenga Code Teacher' })
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
      <div>
        <h1 class="text-2xl font-heading font-bold text-slate-900">Assignments</h1>
        <p class="text-sm text-slate-500">Work set for a class, and whose work is waiting for your feedback.</p>
      </div>
      <UButton to="/teacher/content" icon="i-lucide-plus" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg self-start">Assign from content</UButton>
    </div>
    <label class="block max-w-sm space-y-1">
      <span class="text-xs font-semibold text-slate-700">Class</span>
      <select v-model="classId" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white">
        <option v-for="c in classes" :key="c.class_id" :value="c.class_id">{{ c.class_name }} — {{ c.program_title }}</option>
      </select>
    </label>
    <p v-if="error" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs" role="alert">{{ error }}</p>
    <p v-if="loading" class="text-sm text-slate-400">Loading…</p>
    <p v-else-if="!items.length" class="bg-white rounded-xl border border-dashed border-slate-300 p-6 text-center text-xs text-slate-500">
      No assignments yet. Open an activity in Content and choose <strong>Assign to class</strong>.
    </p>
    <div v-else class="bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100" data-testid="assignment-list">
      <NuxtLink v-for="a in items" :key="a.id" :to="`/teacher/submissions/${a.id}`" class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-4 hover:bg-slate-50" :class="a.status === 'closed' ? 'opacity-60' : ''">
        <div>
          <p class="text-sm font-semibold text-slate-900">{{ a.title }} <span v-if="a.status === 'closed'" class="ml-1 text-[10px] font-semibold text-slate-500">closed</span></p>
          <p class="text-xs text-slate-500">{{ CATEGORY_LABELS[a.category] }} · v{{ a.activity_version }}<template v-if="a.due_on"> · due {{ formatShortDay(a.due_on) }}</template></p>
        </div>
        <div class="flex flex-wrap gap-1.5 text-[11px] font-semibold">
          <span v-if="a.submitted" class="px-2 py-0.5 rounded-full bg-sky-100 text-sky-800">{{ a.submitted }} waiting for feedback</span>
          <span v-if="a.revision_requested" class="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800">{{ a.revision_requested }} revising</span>
          <span v-if="a.reviewed" class="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800">{{ a.reviewed }} reviewed</span>
          <span class="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">{{ a.not_started }} not started</span>
        </div>
      </NuxtLink>
    </div>
  </div>
</template>
