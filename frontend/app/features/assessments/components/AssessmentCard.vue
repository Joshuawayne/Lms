<!--
  AssessmentCard — one project assessment: every criterion of its rubric version with the level
  given (or "Not assessed"), feedback, the learner's contribution for group work, and the next step.
  Levels are shown per criterion only; nothing is totalled, averaged or turned into a grade.
-->
<script setup lang="ts">
import type { components } from '~/api/generated/types'
import FollowUpActions from '~/features/guidance/components/FollowUpActions.vue'
import { formatShortDay } from '~/features/assessments/composables/useObservationFramework'
import { LEVEL_LABELS, LEVEL_STYLES } from '~/features/assessments/composables/useRubrics'

type Assessment = components['schemas']['ProjectAssessmentResponse']
type Growth = components['schemas']['LearnerGrowthResponse']

defineProps<{
  assessment: Assessment
  /** Link the title to the detail page. */
  linked?: boolean
  showLearner?: boolean
}>()
const emit = defineEmits<{ updated: [growth: Growth] }>()
</script>

<template>
  <article class="bg-white rounded-xl border border-slate-200 p-4 space-y-3" data-testid="assessment-card">
    <div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <NuxtLink v-if="linked" :to="`/teacher/assessments/${assessment.id}`" class="text-sm font-semibold text-slate-900 hover:text-purple-700">
        {{ assessment.project_title }}
      </NuxtLink>
      <h3 v-else class="text-sm font-semibold text-slate-900">{{ assessment.project_title }}</h3>
      <span v-if="showLearner" class="text-xs text-slate-600">{{ assessment.learner_name }} · {{ assessment.class_name }}</span>
      <span class="text-[11px] text-slate-400">
        {{ formatShortDay(assessment.assessed_on) }} · {{ assessment.rubric_title }} v{{ assessment.rubric_version }}
        <template v-if="assessment.group_project"> · group project</template>
      </span>
    </div>

    <ul class="grid sm:grid-cols-2 gap-1.5">
      <li
        v-for="c in assessment.criteria"
        :key="c.criterion_id"
        class="flex items-start justify-between gap-2 rounded-lg border px-2.5 py-1.5"
        :class="c.level ? 'border-slate-200' : 'border-dashed border-slate-200'"
      >
        <div class="min-w-0">
          <p class="text-xs font-medium text-slate-700">{{ c.label }}</p>
          <p v-if="c.comment" class="text-[11px] text-slate-500">{{ c.comment }}</p>
        </div>
        <span
          class="shrink-0 px-1.5 py-0.5 rounded text-[10px] font-semibold"
          :class="c.level ? LEVEL_STYLES[c.level] : 'text-slate-400'"
        >{{ c.level ? LEVEL_LABELS[c.level] : 'Not assessed' }}</span>
      </li>
    </ul>

    <p v-if="assessment.contribution" class="text-xs text-slate-600"><span class="font-semibold">Their contribution:</span> {{ assessment.contribution }}</p>
    <p v-if="assessment.overall_feedback" class="text-xs text-slate-600"><span class="font-semibold">Feedback:</span> {{ assessment.overall_feedback }}</p>
    <p v-if="assessment.evidence_note" class="text-xs text-slate-600"><span class="font-semibold">Evidence:</span> {{ assessment.evidence_note }}</p>

    <div v-if="assessment.next_step" class="rounded-lg bg-slate-50 border border-slate-200 p-2.5 space-y-1.5">
      <p class="text-xs text-slate-800 flex flex-wrap items-center gap-2">
        <UIcon name="i-lucide-flag" class="w-3.5 h-3.5 text-purple-600" />
        <span class="font-semibold">Next step:</span> {{ assessment.next_step }}
        <span
          class="px-1.5 py-0.5 rounded text-[10px] font-semibold capitalize"
          :class="assessment.next_step_status === 'open' ? 'bg-purple-100 text-purple-800' : assessment.next_step_status === 'done' ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-200 text-slate-600'"
        >{{ assessment.next_step_status }}</span>
      </p>
      <p v-if="assessment.follow_up_note" class="text-[11px] text-slate-600">Follow-up: {{ assessment.follow_up_note }}</p>
      <FollowUpActions v-if="assessment.next_step_status === 'open'" :item-id="assessment.id" source="assessment" @closed="g => emit('updated', g)" />
    </div>
  </article>
</template>
