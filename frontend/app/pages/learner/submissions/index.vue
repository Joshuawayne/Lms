<!--
  Learner submissions — /learner/submissions
  Everything the child has handed in and where it is now (with the teacher, make it better, done).
-->
<script setup lang="ts">
import { computed } from 'vue'
import AssignmentList from '~/features/learner/components/AssignmentList.vue'
import { useLearnerAssignments } from '~/features/learner/composables/useLearnerAssignments'

definePageMeta({ layout: 'learner', middleware: 'learner' })
useHead({ title: 'My work — Jjenga Code' })

const { items, loading, error } = useLearnerAssignments()
const handedIn = computed(() => items.value.filter(a => a.latest_attempt != null))
</script>

<template>
  <div class="space-y-4">
    <h1 class="text-2xl font-bold">
      Work I handed in
    </h1>
    <UAlert v-if="error" color="error" variant="subtle" :description="error" />
    <USkeleton v-if="loading" class="h-24 rounded-2xl" />
    <AssignmentList v-else :items="handedIn" empty="You have not handed anything in yet." />
  </div>
</template>
