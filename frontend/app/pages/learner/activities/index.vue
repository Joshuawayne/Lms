<!--
  Learner activities — /learner/activities
  Quizzes, worksheets, projects and reflections from the child's classes, things to act on first.
-->
<script setup lang="ts">
import { computed } from 'vue'
import AssignmentList from '~/features/learner/components/AssignmentList.vue'
import { useLearnerAssignments } from '~/features/learner/composables/useLearnerAssignments'

definePageMeta({ layout: 'learner', middleware: 'learner' })
useHead({ title: 'Activities — Jjenga Code' })

const { items, loading, error } = useLearnerAssignments()
const activities = computed(() => items.value.filter(a => !a.is_lesson))
</script>

<template>
  <div class="space-y-4">
    <h1 class="text-2xl font-bold">
      Activities
    </h1>
    <UAlert v-if="error" color="error" variant="subtle" :description="error" />
    <USkeleton v-if="loading" class="h-24 rounded-2xl" />
    <AssignmentList v-else :items="activities" empty="Nothing to do right now. Nice work!" />
  </div>
</template>
