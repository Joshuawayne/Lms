<!--
  Portfolio — /parent/children/[learnerId]/portfolio

  A showcase of the child's finished pieces (reviewed, not being revised), latest attempt of each,
  with a link to the project where there is one. A place to celebrate what they have made.
-->
<script setup lang="ts">
import { computed } from 'vue'
import ChildHeader from '~/features/people/components/ChildHeader.vue'
import { friendlyDay, useChildOverview, type ReviewedWork } from '~/features/people/composables/useChildOverview'

definePageMeta({ layout: 'parent', middleware: 'parent' })

const route = useRoute()
const learnerId = computed(() => String(route.params.learnerId))
const { child, error } = useChildOverview(learnerId)
useHead(() => ({ title: `Portfolio — ${child.value?.first_name ?? 'Child'}` }))

const finished = computed<ReviewedWork[]>(() => {
  const seen = new Set<string>()
  const out: ReviewedWork[] = []
  for (const w of child.value?.work ?? []) {
    if (w.status !== 'reviewed' || seen.has(w.assignment_title)) continue
    seen.add(w.assignment_title)
    out.push(w)
  }
  return out
})

function safeUrl(u: string | null | undefined): string | null {
  return u && /^https:\/\//i.test(u) ? u : null
}
</script>

<template>
  <div class="space-y-6">
    <ChildHeader :learner-id="learnerId" :name="child?.display_name ?? null" />
    <UAlert v-if="error" color="warning" variant="subtle" :description="error" />
    <template v-if="child">
      <div v-if="finished.length" class="grid gap-3 sm:grid-cols-2">
        <article
          v-for="w in finished"
          :key="w.submission_id"
          class="rounded-2xl border border-stone-200 bg-white p-4 space-y-2"
          data-testid="portfolio-item"
        >
          <div class="flex items-center gap-2">
            <span class="size-9 rounded-xl bg-emerald-100 text-emerald-800 grid place-items-center">
              <UIcon :name="w.category === 'project' ? 'i-lucide-hammer' : w.category === 'quiz' ? 'i-lucide-lightbulb' : 'i-lucide-sparkles'" class="size-5" />
            </span>
            <div>
              <h2 class="font-semibold text-slate-900">
                {{ w.assignment_title }}
              </h2>
              <p class="text-xs text-slate-500">
                {{ w.class_name }} · {{ friendlyDay(w.reviewed_at) }}
              </p>
            </div>
          </div>
          <p v-if="w.evidence_note" class="text-sm text-slate-700">
            {{ w.evidence_note }}
          </p>
          <a
            v-if="safeUrl(w.evidence_url)"
            :href="safeUrl(w.evidence_url) ?? undefined"
            target="_blank"
            rel="noopener noreferrer"
            class="inline-flex items-center gap-1 text-sm font-semibold text-emerald-700 hover:underline"
          >
            <UIcon name="i-lucide-external-link" class="size-4" /> Open the project
          </a>
        </article>
      </div>
      <p v-else class="rounded-2xl border border-dashed border-stone-300 bg-white p-5 text-sm text-slate-600">
        Finished pieces will collect here as {{ child.first_name }} completes them.
      </p>
    </template>
  </div>
</template>
