<!--
  AssignmentList — the child's lessons or activities as big friendly cards, things to act on first.
-->
<script setup lang="ts">
import { computed } from 'vue'
import { STATE_LABEL, dueLabel, sortByState, type LearnerAssignment } from '~/features/learner/composables/learnerWork'

const props = defineProps<{ items: LearnerAssignment[], empty: string }>()
const sorted = computed(() => sortByState(props.items))
</script>

<template>
  <ul v-if="sorted.length" class="space-y-3">
    <li v-for="a in sorted" :key="a.assignment_id">
      <NuxtLink
        :to="`/learner/activities/${a.assignment_id}`"
        class="block rounded-2xl bg-white border border-stone-200 hover:border-emerald-400 p-4 transition"
        :data-testid="`assignment-${a.assignment_id}`"
      >
        <div class="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p class="font-bold text-slate-900">
              {{ a.title }}
            </p>
            <p class="text-xs text-slate-500">
              {{ a.class_name }}<template v-if="dueLabel(a.due_on)">
                · {{ dueLabel(a.due_on) }}
              </template>
            </p>
          </div>
          <span class="rounded-full px-3 py-1 text-xs font-bold" :class="STATE_LABEL[a.state].tone">
            {{ STATE_LABEL[a.state].text }}
          </span>
        </div>
      </NuxtLink>
    </li>
  </ul>
  <p v-else class="rounded-2xl bg-white border border-dashed border-stone-300 p-6 text-center text-sm text-slate-500">
    {{ empty }}
  </p>
</template>
