<!--
  ObserveToday — the fair observation rotation for a class: a few learners to watch for this
  session, each with the reason they were picked and an area not yet observed. Nobody needs every
  value assessed every session; nobody should go unseen for long.
-->
<script setup lang="ts">
import type { components } from '~/api/generated/types'

type Candidate = components['schemas']['FocusCandidateResponse']

const props = defineProps<{
  focus: Candidate[]
  /** When set, links open the observation form for this session. */
  sessionId?: string | null
  sessionOn?: string | null
}>()

function link(c: Candidate): string {
  if (!props.sessionId) return `/teacher/learners/${c.enrolment_id}`
  const on = props.sessionOn ? `&on=${props.sessionOn}` : ''
  return `/teacher/learners/${c.enrolment_id}?session=${props.sessionId}${on}`
}
</script>

<template>
  <section class="bg-gradient-to-br from-purple-50 to-white rounded-2xl border border-purple-200 p-5 space-y-3" data-testid="observe-today">
    <div>
      <h2 class="text-base font-heading font-semibold text-slate-900 flex items-center gap-2">
        <UIcon name="i-lucide-eye" class="w-4 h-4 text-purple-600" />
        Observe today
      </h2>
      <p class="text-xs text-slate-500">A fair rotation: the learners you have seen least lately. One short note each is enough.</p>
    </div>
    <p v-if="!focus.length" class="text-xs text-slate-500">Everyone has been observed since they last attended. Nice work.</p>
    <ul v-else class="grid sm:grid-cols-2 gap-2">
      <li v-for="c in focus" :key="c.enrolment_id">
        <NuxtLink :to="link(c)" class="block bg-white rounded-xl border border-slate-200 p-3 hover:border-purple-400 transition h-full">
          <p class="text-sm font-semibold text-slate-900">{{ c.learner_name }}</p>
          <p class="text-[11px] text-slate-500">{{ c.reason }}</p>
          <p v-if="c.suggested_area" class="text-[11px] text-purple-700 mt-1">Try: {{ c.suggested_area.label }}</p>
        </NuxtLink>
      </li>
    </ul>
  </section>
</template>
