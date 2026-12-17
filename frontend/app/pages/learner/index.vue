<!--
  Learner home — /learner

  What a child sees first: a greeting tied to their real work, what is coming up (with the live
  class button when the room is open), their latest feedback, and their classes. More pages
  (skill map, projects, teams) arrive in the next phases.
-->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import { clock, friendlyDay } from '~/features/people/composables/useChildOverview'

definePageMeta({ layout: 'learner', middleware: 'learner' })
useHead({ title: 'Home — Jjenga Code' })

type Home = components['schemas']['LearnerHomeResponse']

const QUICK = [
  { to: '/learner/activities', label: 'Activities', icon: 'i-lucide-puzzle' },
  { to: '/learner/lessons', label: 'Lessons', icon: 'i-lucide-book-open' },
  { to: '/learner/goals', label: 'My goals', icon: 'i-lucide-target' },
  { to: '/learner/portfolio', label: 'Portfolio', icon: 'i-lucide-star' },
]

const { $api } = useNuxtApp()
const home = ref<Home | null>(null)
const error = ref<string | null>(null)

onMounted(async () => {
  try {
    home.value = await $api<Home>('/api/v1/learner/home', { method: 'GET' })
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'We could not load your page. Try again.'
  }
})
</script>

<template>
  <div class="space-y-6">
    <UAlert v-if="error" color="error" variant="subtle" :description="error" />
    <template v-if="home">
      <section class="rounded-3xl bg-gradient-to-br from-emerald-500 to-teal-600 text-white p-6 space-y-1 shadow-sm" data-testid="learner-greeting">
        <p class="text-2xl font-bold">
          {{ home.greeting }}
        </p>
        <p class="text-emerald-50 text-sm">
          Every bug you fix makes you a stronger builder.
        </p>
      </section>

      <nav class="grid grid-cols-2 sm:grid-cols-4 gap-2" aria-label="Quick links">
        <NuxtLink
          v-for="l in QUICK"
          :key="l.to"
          :to="l.to"
          class="rounded-2xl bg-white border border-stone-200 hover:border-emerald-400 p-4 flex flex-col items-center gap-1 text-sm font-bold text-slate-800"
        >
          <UIcon :name="l.icon" class="size-6 text-emerald-600" /> {{ l.label }}
        </NuxtLink>
      </nav>

      <section class="space-y-3" aria-labelledby="next-heading">
        <h2 id="next-heading" class="text-sm font-bold uppercase tracking-wide text-slate-500">
          Coming up
        </h2>
        <ul v-if="home.upcoming_sessions.length" class="space-y-2">
          <li
            v-for="s in home.upcoming_sessions.slice(0, 3)"
            :key="s.session_id"
            class="rounded-2xl bg-white border border-stone-200 p-4 flex flex-wrap items-center justify-between gap-3"
          >
            <div>
              <p class="font-bold text-slate-900">
                {{ friendlyDay(s.on) }}{{ s.starts_at ? ` · ${clock(s.starts_at)}` : '' }}
              </p>
              <p class="text-sm text-slate-600">
                {{ s.class_name }}{{ s.topic ? ` · ${s.topic}` : '' }}
              </p>
            </div>
            <a
              v-if="s.live_url"
              :href="s.live_url"
              target="_blank"
              rel="noopener noreferrer"
              class="inline-flex items-center gap-1 rounded-full bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-bold px-5 py-2.5"
            >
              <UIcon name="i-lucide-video" class="size-4" /> Join now
            </a>
          </li>
        </ul>
        <p v-else class="text-sm text-slate-500">
          No classes in the next two weeks.
        </p>
      </section>

      <section v-if="home.recent_feedback.length" class="space-y-3" aria-labelledby="fb-heading">
        <h2 id="fb-heading" class="text-sm font-bold uppercase tracking-wide text-slate-500">
          From your teacher
        </h2>
        <article v-for="f in home.recent_feedback" :key="f.submission_id" class="rounded-2xl bg-white border border-stone-200 p-4 space-y-2">
          <p class="font-bold text-slate-900">
            {{ f.assignment_title }}
          </p>
          <p v-if="f.feedback" class="text-sm text-slate-700">
            {{ f.feedback }}
          </p>
          <p v-if="f.next_step" class="text-sm text-emerald-800">
            <span class="font-semibold">Try next:</span> {{ f.next_step }}
          </p>
        </article>
        <NuxtLink to="/learner/feedback" class="inline-block text-sm font-semibold text-emerald-700">
          All feedback →
        </NuxtLink>
      </section>

      <section class="space-y-3" aria-labelledby="classes-heading">
        <h2 id="classes-heading" class="text-sm font-bold uppercase tracking-wide text-slate-500">
          My classes
        </h2>
        <ul class="grid gap-2 sm:grid-cols-2">
          <li v-for="c in home.classes" :key="c.class_id" class="rounded-2xl bg-white border border-stone-200 p-4">
            <p class="font-bold text-slate-900">
              {{ c.class_name }}
            </p>
            <p class="text-xs text-slate-500">
              {{ c.program_title }}{{ c.teacher_name ? ` · with ${c.teacher_name}` : '' }}
            </p>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>
