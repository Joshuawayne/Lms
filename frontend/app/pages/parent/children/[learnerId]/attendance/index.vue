<!--
  Attendance — /parent/children/[learnerId]/attendance

  The sessions held since the child joined (last four months), with what the register says.
  Attendance is context for the teacher's support, not a grade: no percentages, no ranking.
-->
<script setup lang="ts">
import { computed } from 'vue'
import ChildHeader from '~/features/people/components/ChildHeader.vue'
import { attendanceLabel, friendlyDay, useChildOverview } from '~/features/people/composables/useChildOverview'

definePageMeta({ layout: 'parent', middleware: 'parent' })

const route = useRoute()
const learnerId = computed(() => String(route.params.learnerId))
const { child, error } = useChildOverview(learnerId)
useHead(() => ({ title: `Attendance — ${child.value?.first_name ?? 'Child'}` }))

const DOT: Record<string, string> = {
  present: 'bg-emerald-500',
  late: 'bg-amber-400',
  absent: 'bg-rose-400',
  excused: 'bg-sky-400',
}
</script>

<template>
  <div class="space-y-6">
    <ChildHeader :learner-id="learnerId" :name="child?.display_name ?? null" />
    <UAlert v-if="error" color="warning" variant="subtle" :description="error" />
    <template v-if="child">
      <section class="rounded-2xl border border-stone-200 bg-white p-4">
        <p class="text-sm text-slate-800">
          {{ child.attendance.sentence }}
        </p>
      </section>
      <ul v-if="child.held_sessions.length" class="divide-y divide-stone-200 rounded-2xl border border-stone-200 bg-white">
        <li
          v-for="s in child.held_sessions"
          :key="s.session_id"
          class="px-4 py-3 flex items-center justify-between gap-3"
          data-testid="held-session"
        >
          <div class="min-w-0">
            <p class="text-sm font-semibold text-slate-900">
              {{ friendlyDay(s.on) }}
            </p>
            <p class="text-xs text-slate-500 truncate">
              {{ s.class_name }}<template v-if="s.topic">
                · {{ s.topic }}
              </template>
            </p>
          </div>
          <span class="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-700 shrink-0">
            <span class="size-2 rounded-full" :class="s.status ? DOT[s.status] : 'bg-stone-300'" aria-hidden="true" />
            {{ attendanceLabel(s.status) }}
          </span>
        </li>
      </ul>
    </template>
  </div>
</template>
