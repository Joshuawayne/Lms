<!--
  Learner feedback — /learner/feedback
  Everything the child's teachers have said about their work, newest first, with a way back in
  when the teacher asked for a better version.
-->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'

definePageMeta({ layout: 'learner', middleware: 'learner' })
useHead({ title: 'Feedback — Jjenga Code' })

type Feedback = components['schemas']['LearnerFeedbackListResponse']

const { $api } = useNuxtApp()
const items = ref<Feedback['items']>([])
const loading = ref(true)
const error = ref<string | null>(null)

onMounted(async () => {
  try {
    items.value = (await $api<Feedback>('/api/v1/learner/feedback', { method: 'GET' })).items
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'We could not load your feedback.'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="space-y-4">
    <h1 class="text-2xl font-bold">
      From my teachers
    </h1>
    <UAlert v-if="error" color="error" variant="subtle" :description="error" />
    <USkeleton v-if="loading" class="h-24 rounded-2xl" />
    <p v-else-if="!items.length" class="rounded-2xl bg-white border border-dashed border-stone-300 p-6 text-center text-sm text-slate-500">
      When your teacher looks at your work, what they say shows here.
    </p>
    <ul v-else class="space-y-3">
      <li v-for="f in items" :key="f.submission_id" class="rounded-2xl bg-white border border-stone-200 p-4 space-y-2" data-testid="feedback-item">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <p class="font-bold">
            {{ f.assignment_title }} <span class="text-xs font-normal text-slate-500">· try {{ f.attempt }}</span>
          </p>
          <span v-if="f.status === 'revision_requested'" class="rounded-full bg-orange-100 text-orange-900 text-xs font-bold px-3 py-1">
            Make it better
          </span>
        </div>
        <p v-if="f.feedback" class="text-sm text-slate-700">
          {{ f.feedback }}
        </p>
        <p v-if="f.next_step" class="text-sm text-emerald-800">
          <span class="font-semibold">Try next:</span> {{ f.next_step }}
        </p>
        <NuxtLink :to="`/learner/activities/${f.assignment_id}`" class="inline-block text-sm font-semibold text-emerald-700">
          Open it →
        </NuxtLink>
      </li>
    </ul>
  </div>
</template>
