<!--
  ReportSections — the report's sections, editable while the report is a draft or returned.
  Emits the edited bodies; the parent saves them with the version it opened.
-->
<script setup lang="ts">
import type { components } from '~/api/generated/types'

type Section = components['schemas']['ReportSectionResponse']

defineProps<{ sections: Section[], editable: boolean }>()
const bodies = defineModel<Record<string, string>>({ required: true })

const HINTS: Partial<Record<Section['key'], string>> = {
  attendance: 'Context only — never a score.',
  projects: 'Each criterion stands alone; nothing is added up.',
  competencies: '“Not yet observed” means no evidence yet, not a low result.',
  values: 'Observed behaviour in context — never a character judgement.',
  conversation_prompt: 'One question a parent can ask at home.',
  teacher_comment: 'Your own words — required before submitting.',
}
</script>

<template>
  <div class="space-y-3">
    <section v-for="s in sections" :key="s.key" class="bg-white rounded-xl border p-4 space-y-1.5" :class="s.key === 'teacher_comment' ? 'border-purple-200' : 'border-slate-200'" :data-testid="`section-${s.key}`">
      <div class="flex flex-wrap items-baseline justify-between gap-2">
        <h2 class="text-sm font-semibold text-slate-900">{{ s.title }}</h2>
        <span v-if="HINTS[s.key]" class="text-[11px] text-slate-400">{{ HINTS[s.key] }}</span>
      </div>
      <textarea
        v-if="editable"
        v-model="bodies[s.key]"
        :rows="s.key === 'teacher_comment' ? 3 : Math.min(10, Math.max(2, (bodies[s.key] ?? '').split('\n').length + 1))"
        maxlength="6000"
        class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm leading-relaxed"
        :placeholder="s.key === 'teacher_comment' ? 'What stood out this period, and what you are looking forward to next.' : ''"
      />
      <p v-else class="text-sm text-slate-800 whitespace-pre-line">{{ s.body || '—' }}</p>
    </section>
  </div>
</template>
