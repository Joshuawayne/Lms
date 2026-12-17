<!--
  One piece of reviewed work, as a parent sees it: the title, the teacher's feedback in their own
  words, the next step, and the child's evidence (a note or a link to the project). No marks.
-->
<script setup lang="ts">
import { computed } from 'vue'
import type { ReviewedWork } from '~/features/people/composables/useChildOverview'
import { friendlyDay } from '~/features/people/composables/useChildOverview'

const props = defineProps<{ work: ReviewedWork }>()

const safeUrl = computed(() => {
  const u = props.work.evidence_url
  return u && /^https:\/\//i.test(u) ? u : null
})
</script>

<template>
  <article class="rounded-2xl border border-stone-200 bg-white p-4 space-y-3" data-testid="work-card">
    <div class="flex flex-wrap items-start justify-between gap-2">
      <div>
        <h3 class="font-semibold text-slate-900">
          {{ work.assignment_title }}
        </h3>
        <p class="text-xs text-slate-500">
          {{ work.class_name }}<template v-if="work.reviewed_at">
            · reviewed {{ friendlyDay(work.reviewed_at) }}
          </template>
          <template v-if="work.attempt > 1">
            · attempt {{ work.attempt }}
          </template>
        </p>
      </div>
      <span
        v-if="work.status === 'revision_requested'"
        class="inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold bg-sky-50 text-sky-800 border border-sky-200"
      >Improving it</span>
      <span
        v-else
        class="inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200"
      >Finished</span>
    </div>

    <p v-if="work.evidence_note" class="text-sm text-slate-700">
      {{ work.evidence_note }}
    </p>
    <a
      v-if="safeUrl"
      :href="safeUrl"
      target="_blank"
      rel="noopener noreferrer"
      class="inline-flex items-center gap-1 text-sm font-semibold text-emerald-700 hover:underline"
    >
      <UIcon name="i-lucide-external-link" class="size-4" /> Open the project
    </a>

    <div v-if="work.feedback" class="rounded-xl bg-stone-50 border border-stone-200 p-3 text-sm">
      <p class="text-xs font-semibold text-slate-500 mb-1">
        Teacher's feedback
      </p>
      <p class="text-slate-800 leading-relaxed">
        {{ work.feedback }}
      </p>
    </div>
    <p v-if="work.next_step" class="text-sm text-slate-700">
      <span class="font-semibold">Next step:</span> {{ work.next_step }}
    </p>
  </article>
</template>
