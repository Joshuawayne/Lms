<!--
  Skill frameworks — /teacher/content/skills
  The programs whose skill framework this teacher can see, with what is waiting for approval.
-->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'

definePageMeta({ layout: 'teacher', middleware: 'teacher' })
useHead({ title: 'Skill frameworks — Jjenga Code Teacher' })

type Programs = components['schemas']['SkillProgramsResponse']

const { $api } = useNuxtApp()
const items = ref<Programs['items']>([])
const loading = ref(true)
const error = ref<string | null>(null)

onMounted(async () => {
  try {
    items.value = (await $api<Programs>('/api/v1/skills/programs', { method: 'GET' })).items
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not load your programs.'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="space-y-5">
    <div>
      <NuxtLink to="/teacher/content" class="text-xs font-semibold text-purple-700">← Content</NuxtLink>
      <h1 class="text-2xl font-heading font-bold text-slate-900">
        Skill frameworks
      </h1>
      <p class="text-sm text-slate-500 max-w-2xl">
        Each program has one set of skills that its teachers build together. Tag your lessons, questions and projects with these skills so learners can see what they are growing into.
      </p>
    </div>
    <p v-if="error" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">
      {{ error }}
    </p>
    <USkeleton v-if="loading" class="h-24 rounded-2xl" />
    <p v-else-if="!items.length" class="text-sm text-slate-500">
      You are not a teacher of any program yet.
    </p>
    <ul v-else class="grid gap-3 sm:grid-cols-2">
      <li v-for="p in items" :key="p.program_id">
        <NuxtLink :to="`/teacher/content/skills/${p.program_id}`" class="block bg-white rounded-2xl border border-slate-200 hover:border-purple-300 p-4 space-y-1" :data-testid="`skill-program-${p.program_id}`">
          <p class="font-semibold text-slate-900">
            {{ p.title }}
          </p>
          <p class="text-xs text-slate-500">
            {{ p.skill_count }} skill{{ p.skill_count === 1 ? '' : 's' }}<template v-if="p.can_approve">
              · you approve changes
            </template>
          </p>
          <p v-if="p.pending_count" class="text-xs font-semibold text-amber-800">
            {{ p.pending_count }} waiting for approval
          </p>
        </NuxtLink>
      </li>
    </ul>
  </div>
</template>
