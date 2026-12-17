<!--
  Goals — /parent/children/[learnerId]/goals

  The next steps the teacher has suggested: from the latest review of each piece of work and from
  the latest released report. Each says where it came from, so a parent can ask about it.
-->
<script setup lang="ts">
import { computed } from 'vue'
import ChildHeader from '~/features/people/components/ChildHeader.vue'
import { friendlyDay, useChildOverview } from '~/features/people/composables/useChildOverview'

definePageMeta({ layout: 'parent', middleware: 'parent' })

const route = useRoute()
const learnerId = computed(() => String(route.params.learnerId))
const { child, error } = useChildOverview(learnerId)
useHead(() => ({ title: `Goals — ${child.value?.first_name ?? 'Child'}` }))
</script>

<template>
  <div class="space-y-6">
    <ChildHeader :learner-id="learnerId" :name="child?.display_name ?? null" />
    <UAlert v-if="error" color="warning" variant="subtle" :description="error" />
    <template v-if="child">
      <p class="text-sm text-slate-600 max-w-prose">
        What {{ child.first_name }} is working towards. You don't need to teach these at home — asking
        "how is it going with…?" and noticing the effort is the support that helps most.
      </p>
      <ul v-if="child.goals.length" class="space-y-2">
        <li
          v-for="(g, i) in child.goals"
          :key="i"
          class="rounded-2xl border border-stone-200 bg-white p-4 flex gap-3"
          data-testid="goal-row"
        >
          <UIcon name="i-lucide-flag" class="size-5 mt-0.5 text-emerald-600 shrink-0" />
          <div class="space-y-1">
            <p class="text-sm text-slate-900 whitespace-pre-line">
              {{ g.text }}
            </p>
            <p class="text-xs text-slate-500">
              {{ g.source === 'work' ? `From feedback on “${g.from_title}”` : g.from_title }}<template v-if="g.set_on">
                · {{ friendlyDay(g.set_on) }}
              </template>
            </p>
          </div>
        </li>
      </ul>
      <p v-else class="rounded-2xl border border-dashed border-stone-300 bg-white p-5 text-sm text-slate-600">
        No next steps yet. They appear when the teacher reviews work or releases a report.
      </p>
    </template>
  </div>
</template>
