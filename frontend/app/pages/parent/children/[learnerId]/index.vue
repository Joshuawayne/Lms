<!--
  Child overview — /parent/children/[learnerId]

  What a parent most needs at a glance: a few conversation starters from the child's real work,
  what is coming up (with the live class link when the teacher has opened the room), attendance as
  plain context, the latest teacher feedback and the current next steps. Raw observations and
  rubric judgments are never shown here; they reach parents only inside a released report.
-->
<script setup lang="ts">
import { computed } from 'vue'
import ChildHeader from '~/features/people/components/ChildHeader.vue'
import ConversationStarters from '~/features/people/components/ConversationStarters.vue'
import WorkCard from '~/features/people/components/WorkCard.vue'
import { clock, friendlyDay, useChildOverview } from '~/features/people/composables/useChildOverview'

definePageMeta({
  layout: 'parent',
  middleware: 'parent',
})

const route = useRoute()
const learnerId = computed(() => String(route.params.learnerId))
const { child, error } = useChildOverview(learnerId)

useHead(() => ({ title: `${child.value?.first_name ?? 'Child'} — Jjenga Code` }))

const nextSessions = computed(() => (child.value?.upcoming_sessions ?? []).slice(0, 3))
const latestWork = computed(() => (child.value?.work ?? []).slice(0, 2))
</script>

<template>
  <div class="space-y-6">
    <ChildHeader :learner-id="learnerId" :name="child?.display_name ?? null" />

    <UAlert v-if="error" color="warning" variant="subtle" :description="error" />
    <div v-if="!child && !error" class="text-sm text-slate-500">
      Loading…
    </div>

    <template v-if="child">
      <ConversationStarters :prompts="child.conversation_prompts" :first-name="child.first_name" />

      <section class="space-y-3" aria-labelledby="next-heading">
        <h2 id="next-heading" class="text-sm font-semibold uppercase tracking-wide text-slate-500">
          Coming up
        </h2>
        <ul v-if="nextSessions.length" class="space-y-2">
          <li
            v-for="s in nextSessions"
            :key="s.session_id"
            class="rounded-2xl border border-stone-200 bg-white p-4 flex flex-wrap items-center justify-between gap-3"
            data-testid="upcoming-session"
          >
            <div>
              <p class="font-semibold text-slate-900">
                {{ friendlyDay(s.on) }}{{ s.starts_at ? ` · ${clock(s.starts_at)}` : '' }}{{ s.starts_at && s.ends_at ? `–${clock(s.ends_at)}` : '' }}
              </p>
              <p class="text-sm text-slate-600">
                {{ s.class_name }}<template v-if="s.topic">
                  · {{ s.topic }}
                </template>
              </p>
            </div>
            <a
              v-if="s.live_url && s.live_status === 'open'"
              :href="s.live_url"
              target="_blank"
              rel="noopener noreferrer"
              class="inline-flex items-center gap-1 rounded-full bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold px-4 py-2"
            >
              <UIcon name="i-lucide-video" class="size-4" /> Join live class
            </a>
            <span v-else-if="s.live_url" class="text-xs text-slate-500">Online — the join link appears when the class starts</span>
          </li>
        </ul>
        <p v-else class="text-sm text-slate-500">
          No sessions scheduled in the next few weeks.
        </p>
      </section>

      <section class="rounded-2xl border border-stone-200 bg-white p-4 space-y-1" aria-labelledby="attendance-heading">
        <div class="flex items-center justify-between gap-2">
          <h2 id="attendance-heading" class="font-semibold text-slate-900">
            Attendance
          </h2>
          <NuxtLink :to="`/parent/children/${learnerId}/attendance`" class="text-sm font-semibold text-emerald-700 hover:underline">
            See sessions
          </NuxtLink>
        </div>
        <p class="text-sm text-slate-700">
          {{ child.attendance.sentence }}
        </p>
      </section>

      <section class="space-y-3" aria-labelledby="work-heading">
        <div class="flex items-center justify-between gap-2">
          <h2 id="work-heading" class="text-sm font-semibold uppercase tracking-wide text-slate-500">
            Latest feedback
          </h2>
          <NuxtLink v-if="child.work.length" :to="`/parent/children/${learnerId}/projects`" class="text-sm font-semibold text-emerald-700 hover:underline">
            All projects
          </NuxtLink>
        </div>
        <div v-if="latestWork.length" class="space-y-3">
          <WorkCard v-for="w in latestWork" :key="w.submission_id" :work="w" />
        </div>
        <p v-else class="text-sm text-slate-500">
          When the teacher reviews {{ child.first_name }}'s work, their feedback will appear here.
        </p>
      </section>

      <section v-if="child.goals.length" class="rounded-2xl border border-stone-200 bg-white p-4 space-y-2" aria-labelledby="goals-heading">
        <div class="flex items-center justify-between gap-2">
          <h2 id="goals-heading" class="font-semibold text-slate-900">
            Working towards
          </h2>
          <NuxtLink :to="`/parent/children/${learnerId}/goals`" class="text-sm font-semibold text-emerald-700 hover:underline">
            All goals
          </NuxtLink>
        </div>
        <ul class="space-y-1 text-sm text-slate-700">
          <li v-for="(g, i) in child.goals.slice(0, 3)" :key="i" class="flex gap-2">
            <UIcon name="i-lucide-flag" class="size-4 mt-0.5 text-emerald-600 shrink-0" />
            <span>{{ g.text }}</span>
          </li>
        </ul>
      </section>

      <section v-if="child.reports.length" class="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 flex flex-wrap items-center justify-between gap-3">
        <p class="text-sm text-emerald-900">
          A report for {{ child.reports[0]?.period_start ? friendlyDay(child.reports[0].period_start) : '' }} – {{ friendlyDay(child.reports[0]?.period_end) }} is ready to read.
        </p>
        <UButton :to="`/parent/children/${learnerId}/reports`" color="primary" variant="soft" class="rounded-full">
          Read the report
        </UButton>
      </section>
    </template>
  </div>
</template>
