<!--
  Assessment — /teacher/assessments/:assessmentId

  One project assessment with every criterion of the rubric version it was judged against.
-->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import AssessmentCard from '~/features/assessments/components/AssessmentCard.vue'
import { apiErrorDetail } from '~/features/assessments/composables/useObservationFramework'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type Assessment = components['schemas']['ProjectAssessmentResponse']

const route = useRoute()
const { $api } = useNuxtApp()
const assessmentId = String(route.params.assessmentId)
const assessment = ref<Assessment | null>(null)
const fetchError = ref<string | null>(null)

async function load() {
  try {
    assessment.value = await $api<Assessment>(`/api/v1/teacher/assessments/${assessmentId}`, { method: 'GET' })
  } catch (err: unknown) {
    fetchError.value = apiErrorDetail(err, 'Failed to load this assessment.')
  }
}

onMounted(load)
useHead({ title: 'Assessment — Jjenga Code Teacher' })
</script>

<template>
  <div class="space-y-6">
    <NuxtLink
      :to="assessment ? `/teacher/learners/${assessment.enrolment_id}` : '/teacher/assessments'"
      class="text-xs text-purple-600 hover:text-purple-700 font-semibold inline-flex items-center gap-1"
    >
      <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
      {{ assessment?.learner_name || 'Assessments' }}
    </NuxtLink>
    <div v-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">{{ fetchError }}</div>
    <template v-else-if="assessment">
      <h1 class="text-2xl font-heading font-bold text-slate-900">{{ assessment.project_title }}</h1>
      <AssessmentCard :assessment="assessment" show-learner @updated="load" />
      <p class="text-[11px] text-slate-400">Recorded by {{ assessment.recorded_by || 'staff' }}. Staff-only until a report is reviewed and released.</p>
    </template>
  </div>
</template>
