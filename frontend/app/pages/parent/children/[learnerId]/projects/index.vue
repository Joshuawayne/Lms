<!--
  Projects — /parent/children/[learnerId]/projects

  Every piece of work the teacher has reviewed, newest first, including work the child is still
  improving. Each card shows the teacher's feedback in their own words and the next step — never a
  mark. Improving after feedback is part of learning, so "Improving it" is shown without alarm.
-->
<script setup lang="ts">
import { computed } from 'vue'
import ChildHeader from '~/features/people/components/ChildHeader.vue'
import WorkCard from '~/features/people/components/WorkCard.vue'
import { useChildOverview } from '~/features/people/composables/useChildOverview'

definePageMeta({ layout: 'parent', middleware: 'parent' })

const route = useRoute()
const learnerId = computed(() => String(route.params.learnerId))
const { child, error } = useChildOverview(learnerId)
useHead(() => ({ title: `Projects — ${child.value?.first_name ?? 'Child'}` }))
</script>

<template>
  <div class="space-y-6">
    <ChildHeader :learner-id="learnerId" :name="child?.display_name ?? null" />
    <UAlert v-if="error" color="warning" variant="subtle" :description="error" />
    <template v-if="child">
      <p class="text-sm text-slate-600 max-w-prose">
        Work {{ child.first_name }}'s teacher has reviewed. Ask {{ child.first_name }} to show you one and explain how it works.
      </p>
      <div v-if="child.work.length" class="space-y-3">
        <WorkCard v-for="w in child.work" :key="w.submission_id" :work="w" />
      </div>
      <p v-else class="rounded-2xl border border-dashed border-stone-300 bg-white p-5 text-sm text-slate-600">
        No reviewed work yet. It appears here once the teacher has given feedback.
      </p>
    </template>
  </div>
</template>
