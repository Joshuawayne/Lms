<!--
  SuggestionList — explainable suggestions from the guidance rules in the Python backend.

  Each suggestion shows the evidence it rests on ("Why"). They are optional: the teacher acts,
  ignores, or closes a follow-up with a note. Suggestions never change any record by themselves.
-->
<script setup lang="ts">
import type { components } from '~/api/generated/types'
import FollowUpActions from '~/features/guidance/components/FollowUpActions.vue'

type Suggestion = components['schemas']['SuggestionResponse']
type Growth = components['schemas']['LearnerGrowthResponse']

defineProps<{
  suggestions: Suggestion[]
  /** Show Done/Drop on follow-ups (the learner page); hidden on compact class lists. */
  actionable?: boolean
  compact?: boolean
}>()
const emit = defineEmits<{ updated: [growth: Growth] }>()

const ICONS: Record<Suggestion['kind'], string> = {
  follow_up_next_step: 'i-lucide-flag',
  recap_after_absence: 'i-lucide-rotate-ccw',
  check_in_attendance: 'i-lucide-message-circle-heart',
  first_observation: 'i-lucide-eye',
  observe_again: 'i-lucide-eye',
}
const TONES: Record<Suggestion['kind'], string> = {
  follow_up_next_step: 'text-purple-600',
  recap_after_absence: 'text-amber-600',
  check_in_attendance: 'text-sky-600',
  first_observation: 'text-emerald-600',
  observe_again: 'text-emerald-600',
}
</script>

<template>
  <ul class="space-y-2" data-testid="suggestions">
    <li
      v-for="(s, i) in suggestions"
      :key="`${s.kind}-${s.item_id ?? i}`"
      class="flex gap-2.5"
      :class="compact ? '' : 'p-3 rounded-xl border border-slate-200 bg-white'"
    >
      <UIcon :name="ICONS[s.kind]" class="w-4 h-4 mt-0.5 shrink-0" :class="TONES[s.kind]" />
      <div class="min-w-0 flex-1 space-y-1">
        <p class="text-sm font-semibold text-slate-900" :class="compact ? 'text-xs' : ''">{{ s.title }}</p>
        <p class="text-[11px] text-slate-500"><span class="font-semibold text-slate-600">Why:</span> {{ s.reason }}</p>
        <p v-if="!compact" class="text-[11px] text-slate-500"><span class="font-semibold text-slate-600">Idea:</span> {{ s.action }}</p>
        <FollowUpActions
          v-if="actionable && s.kind === 'follow_up_next_step' && s.item_id"
          :item-id="s.item_id"
          :source="s.source ?? 'observation'"
          @closed="g => emit('updated', g)"
        />
      </div>
    </li>
  </ul>
</template>
