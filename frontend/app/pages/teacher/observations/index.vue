<!--
  Follow-ups — /teacher/observations

  Every open next step across the teacher's classes, oldest first, grouped by class. A next step
  that is revisited is far more likely to be acted on than one that is set and forgotten, so this is
  the teacher's short list before each session. Closing one records an optional "did it help?" note.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import FollowUpActions from '~/features/guidance/components/FollowUpActions.vue'
import { apiErrorDetail, formatShortDay } from '~/features/assessments/composables/useObservationFramework'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type StepList = components['schemas']['TeacherNextStepListResponse']
type Step = components['schemas']['TeacherNextStepResponse']

const { $api } = useNuxtApp()
const steps = ref<Step[]>([])
const loading = ref(true)
const fetchError = ref<string | null>(null)

const byClass = computed(() => {
  const groups = new Map<string, { className: string, classId: string, items: Step[] }>()
  for (const s of steps.value) {
    const g = groups.get(s.class_id) ?? { className: s.class_name, classId: s.class_id, items: [] }
    g.items.push(s)
    groups.set(s.class_id, g)
  }
  return [...groups.values()]
})

async function load() {
  loading.value = true
  fetchError.value = null
  try {
    steps.value = (await $api<StepList>('/api/v1/teacher/next-steps', { method: 'GET' })).items
  } catch (err: unknown) {
    fetchError.value = apiErrorDetail(err, 'Failed to load your follow-ups.')
  } finally {
    loading.value = false
  }
}

function onClosed(itemId: string) {
  steps.value = steps.value.filter(s => s.item_id !== itemId)
}

onMounted(load)
useHead({ title: 'Follow-ups — Jjenga Code Teacher' })
</script>

<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-2xl font-heading font-bold text-slate-900">Follow-ups</h1>
      <p class="text-sm text-slate-500">Next steps you agreed with learners that are still open, oldest first.</p>
    </div>

    <div v-if="loading" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-400">Loading…</div>
    <div v-else-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">{{ fetchError }}</div>
    <p v-else-if="!steps.length" class="bg-white rounded-2xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
      No open next steps. Add one when you note an observation, and it will come back here.
    </p>

    <section v-for="g in byClass" :key="g.classId" class="space-y-2" data-testid="follow-up-group">
      <NuxtLink :to="`/teacher/classes/${g.classId}`" class="text-sm font-semibold text-slate-700 hover:text-purple-700">{{ g.className }}</NuxtLink>
      <div v-for="s in g.items" :key="s.item_id" class="bg-white rounded-xl border border-slate-200 p-4 space-y-2">
        <div class="flex flex-wrap items-baseline justify-between gap-2">
          <NuxtLink :to="`/teacher/learners/${s.enrolment_id}`" class="text-sm font-semibold text-slate-900 hover:text-purple-700">{{ s.learner_name }}</NuxtLink>
          <span class="text-[11px] text-slate-400">agreed {{ formatShortDay(s.agreed_on) }}</span>
        </div>
        <p class="text-sm text-slate-700 flex gap-2">
          <UIcon name="i-lucide-flag" class="w-4 h-4 mt-0.5 text-purple-600 shrink-0" />
          {{ s.next_step }}
        </p>
        <p class="text-[11px] text-slate-400">From {{ s.source === 'assessment' ? 'a project assessment' : 'an observation' }}</p>
        <FollowUpActions :item-id="s.item_id" :source="s.source" @closed="onClosed(s.item_id)" />
      </div>
    </section>
  </div>
</template>
