<!--
  Learner lessons — /learner/lessons
  Lessons and interactive videos from the child's classes. Opening one uses the activity page.
-->
<script setup lang="ts">
import { computed } from 'vue'
import AssignmentList from '~/features/learner/components/AssignmentList.vue'
import { useLearnerAssignments } from '~/features/learner/composables/useLearnerAssignments'

definePageMeta({ layout: 'learner', middleware: 'learner' })
useHead({ title: 'Lessons — Jjenga Code' })

const { items, loading, error } = useLearnerAssignments()
const lessons = computed(() => items.value.filter(a => a.is_lesson))
</script>

<template>
  <div class="space-y-4">
    <h1 class="text-2xl font-bold">
      Lessons
    </h1>
    <UAlert v-if="error" color="error" variant="subtle" :description="error" />
    <USkeleton v-if="loading" class="h-24 rounded-2xl" />
    <AssignmentList v-else :items="lessons" empty="No lessons yet. Your teacher will add them here." />
  </div>
</template>
