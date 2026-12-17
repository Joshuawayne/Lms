<!--
  Learner goals — /learner/goals
  The child's own goals (up to 10 open) next to the next steps their teachers suggested. Ticking a
  goal off is celebrated; removing one is quiet.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'

definePageMeta({ layout: 'learner', middleware: 'learner' })
useHead({ title: 'My goals — Jjenga Code' })

type Goals = components['schemas']['LearnerGoalsResponse']

const { $api } = useNuxtApp()
const goals = ref<Goals | null>(null)
const text = ref('')
const busy = ref(false)
const error = ref<string | null>(null)
const cheer = ref<string | null>(null)

const open = computed(() => goals.value?.mine.filter(g => g.status === 'open') ?? [])
const done = computed(() => goals.value?.mine.filter(g => g.status === 'done') ?? [])

async function run(fn: () => Promise<Goals>) {
  busy.value = true
  error.value = null
  try {
    goals.value = await fn()
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'That did not work. Try again.'
  } finally {
    busy.value = false
  }
}

async function add() {
  if (text.value.trim().length < 3) return
  await run(() => $api<Goals>('/api/v1/learner/goals', { method: 'POST', body: { text: text.value } }))
  if (!error.value) text.value = ''
}

async function setStatus(goalId: string, status: 'done' | 'dropped' | 'open') {
  await run(() => $api<Goals>(`/api/v1/learner/goals/${goalId}/status`, { method: 'POST', body: { status } }))
  cheer.value = status === 'done' && !error.value ? 'You did it! 🎉' : null
}

onMounted(() => run(() => $api<Goals>('/api/v1/learner/goals', { method: 'GET' })))
</script>

<template>
  <div class="space-y-6">
    <h1 class="text-2xl font-bold">
      My goals
    </h1>
    <UAlert v-if="error" color="error" variant="subtle" :description="error" />
    <UAlert v-if="cheer" color="success" variant="subtle" :title="cheer" />

    <form class="flex gap-2" @submit.prevent="add">
      <UInput v-model="text" placeholder="I want to…" class="flex-1" maxlength="200" data-testid="goal-input" />
      <UButton type="submit" class="rounded-full" icon="i-lucide-plus" :loading="busy" :disabled="text.trim().length < 3">
        Add
      </UButton>
    </form>

    <section v-if="goals" class="space-y-2" aria-labelledby="open-goals">
      <h2 id="open-goals" class="text-sm font-bold uppercase tracking-wide text-slate-500">
        Working on
      </h2>
      <p v-if="!open.length" class="text-sm text-slate-500">
        Set a goal you would like to reach, big or small.
      </p>
      <ul class="space-y-2">
        <li v-for="g in open" :key="g.goal_id" class="rounded-2xl bg-white border border-stone-200 p-3 flex items-center gap-3" data-testid="goal-open">
          <UButton size="sm" color="success" variant="soft" class="rounded-full" icon="i-lucide-check" :aria-label="`Done: ${g.text}`" @click="setStatus(g.goal_id, 'done')" />
          <span class="flex-1">{{ g.text }}</span>
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-x" :aria-label="`Remove: ${g.text}`" @click="setStatus(g.goal_id, 'dropped')" />
        </li>
      </ul>
    </section>

    <section v-if="goals?.from_teacher.length" class="space-y-2" aria-labelledby="teacher-steps">
      <h2 id="teacher-steps" class="text-sm font-bold uppercase tracking-wide text-slate-500">
        Ideas from my teacher
      </h2>
      <ul class="space-y-2">
        <li v-for="(s, i) in goals.from_teacher" :key="i" class="rounded-2xl bg-emerald-50 border border-emerald-200 p-3">
          <p class="text-sm font-semibold text-emerald-900">
            {{ s.next_step }}
          </p>
          <p class="text-xs text-emerald-800">
            From “{{ s.assignment_title }}”
          </p>
        </li>
      </ul>
    </section>

    <section v-if="done.length" class="space-y-2" aria-labelledby="done-goals">
      <h2 id="done-goals" class="text-sm font-bold uppercase tracking-wide text-slate-500">
        Reached
      </h2>
      <ul class="space-y-1">
        <li v-for="g in done" :key="g.goal_id" class="text-sm text-slate-600 flex items-center gap-2">
          <UIcon name="i-lucide-badge-check" class="size-4 text-emerald-600" /> {{ g.text }}
        </li>
      </ul>
    </section>
  </div>
</template>
