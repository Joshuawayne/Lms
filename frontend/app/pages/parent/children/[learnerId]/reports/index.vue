<!--
  Reports — /parent/children/[learnerId]/reports

  Reports the school has released to parents, newest first. A report is written by the teacher
  from the records and reviewed by the school before release; drafts are never shown.
-->
<script setup lang="ts">
import { computed } from 'vue'
import ChildHeader from '~/features/people/components/ChildHeader.vue'
import { friendlyDay, useChildOverview } from '~/features/people/composables/useChildOverview'

definePageMeta({ layout: 'parent', middleware: 'parent' })

const route = useRoute()
const learnerId = computed(() => String(route.params.learnerId))
const { child, error } = useChildOverview(learnerId)
useHead(() => ({ title: `Reports — ${child.value?.first_name ?? 'Child'}` }))
</script>

<template>
  <div class="space-y-6">
    <ChildHeader :learner-id="learnerId" :name="child?.display_name ?? null" />
    <UAlert v-if="error" color="warning" variant="subtle" :description="error" />
    <template v-if="child">
      <article
        v-for="r in child.reports"
        :key="r.report_id"
        class="rounded-2xl border border-stone-200 bg-white p-4 sm:p-6 space-y-4"
        data-testid="released-report"
      >
        <header class="space-y-1">
          <h2 class="text-lg font-bold text-slate-900">
            {{ r.program_title }} · {{ r.class_name }}
          </h2>
          <p class="text-xs text-slate-500">
            {{ friendlyDay(r.period_start) }} – {{ friendlyDay(r.period_end) }}<template v-if="r.released_at">
              · shared {{ friendlyDay(r.released_at) }}
            </template>
            <template v-if="r.version > 1">
              · updated version
            </template>
          </p>
        </header>
        <section
          v-for="s in r.sections.filter(x => x.body.trim())"
          :key="s.key"
          class="space-y-1"
          :class="s.key === 'conversation_prompt' ? 'rounded-xl bg-amber-50 border border-amber-200 p-3' : ''"
        >
          <h3 class="text-sm font-semibold text-slate-700">
            {{ s.title }}
          </h3>
          <p class="text-sm text-slate-800 leading-relaxed whitespace-pre-line">
            {{ s.body }}
          </p>
        </section>
      </article>
      <p v-if="!child.reports.length" class="rounded-2xl border border-dashed border-stone-300 bg-white p-5 text-sm text-slate-600">
        No reports yet. The teacher writes one each term; the school shares it here once reviewed.
      </p>
    </template>
  </div>
</template>
