<!--
  My family — /parent

  The parent's home: each child whose records are open (verified relationship), with their class
  and teacher, and every application with a plain stage ("being reviewed", "the school is
  confirming your relationship", …). A child appears here only after the school verifies the
  relationship; until then the application row says so.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import { useAuthSessionStore } from '~/stores/authSession'
import { friendlyDay } from '~/features/people/composables/useChildOverview'

definePageMeta({
  layout: 'parent',
  middleware: 'parent',
})

useHead({ title: 'My family — Jjenga Code' })

type Family = components['schemas']['FamilyHomeResponse']
type Application = components['schemas']['FamilyApplicationResponse']

const { $api } = useNuxtApp()
const auth = useAuthSessionStore()
const family = ref<Family | null>(null)
const error = ref<string | null>(null)

const greetingName = computed(() => {
  const name = auth.currentUser?.display_name?.trim()
  return name ? name.split(' ')[0] : null
})

// Applications whose child already appears above are shown once, under the child.
const openApplications = computed<Application[]>(() =>
  (family.value?.applications ?? []).filter(a => a.stage !== 'records_open'),
)

const STAGE_STYLE: Record<Application['stage'], string> = {
  received: 'bg-stone-100 text-stone-700 border-stone-200',
  under_review: 'bg-sky-50 text-sky-800 border-sky-200',
  verifying_relationship: 'bg-amber-50 text-amber-900 border-amber-200',
  records_open: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  not_offered: 'bg-stone-100 text-stone-600 border-stone-200',
  withdrawn: 'bg-stone-100 text-stone-600 border-stone-200',
}

const STAGE_LABEL: Record<Application['stage'], string> = {
  received: 'Received',
  under_review: 'Being reviewed',
  verifying_relationship: 'Confirming relationship',
  records_open: 'Records open',
  not_offered: 'Not offered',
  withdrawn: 'Withdrawn',
}

onMounted(async () => {
  try {
    family.value = await $api<Family>('/api/v1/parent/family', { method: 'GET' })
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'We could not load your family page. Please try again.'
  }
})
</script>

<template>
  <div class="space-y-6">
    <section class="space-y-1">
      <h1 class="text-2xl font-bold text-slate-900">
        {{ greetingName ? `Welcome, ${greetingName}` : 'My family' }}
      </h1>
      <p class="text-sm text-slate-600 max-w-prose">
        Your interest in what your child is building makes a real difference. Here you can see their
        finished work, what the teacher suggests next, and what is coming up.
      </p>
    </section>

    <UAlert v-if="error" color="error" variant="subtle" :description="error" />

    <div v-if="!family && !error" class="text-sm text-slate-500">
      Loading…
    </div>

    <template v-if="family">
      <section class="space-y-3" aria-labelledby="children-heading">
        <h2 id="children-heading" class="text-sm font-semibold uppercase tracking-wide text-slate-500">
          Your children
        </h2>
        <div v-if="family.children.length" class="grid gap-3 sm:grid-cols-2">
          <NuxtLink
            v-for="c in family.children"
            :key="c.learner_id"
            :to="`/parent/children/${c.learner_id}`"
            class="group rounded-2xl border border-stone-200 bg-white p-4 hover:border-emerald-300 hover:shadow-sm transition"
            data-testid="child-card"
          >
            <div class="flex items-center justify-between gap-2">
              <div class="flex items-center gap-3 min-w-0">
                <span class="size-10 rounded-full bg-emerald-100 text-emerald-800 grid place-items-center font-bold shrink-0">
                  {{ c.first_name.charAt(0) }}
                </span>
                <div class="min-w-0">
                  <p class="font-semibold text-slate-900 truncate">
                    {{ c.display_name }}
                  </p>
                  <p v-if="c.enrolments.length" class="text-xs text-slate-500 truncate">
                    {{ c.enrolments.map(e => e.program_title).join(' · ') }}
                  </p>
                  <p v-else class="text-xs text-slate-500">
                    Not in a class yet
                  </p>
                </div>
              </div>
              <UIcon name="i-lucide-chevron-right" class="size-5 text-slate-400 group-hover:text-emerald-600" />
            </div>
            <ul v-if="c.enrolments.length" class="mt-3 space-y-1 text-xs text-slate-600">
              <li v-for="e in c.enrolments" :key="e.enrolment_id">
                {{ e.class_name }}<template v-if="e.teacher_name">
                  · with {{ e.teacher_name }}
                </template>
              </li>
            </ul>
          </NuxtLink>
        </div>
        <div v-else class="rounded-2xl border border-dashed border-stone-300 bg-white p-5 text-sm text-slate-600">
          No child's records are open to you yet. The school opens them after confirming your relationship to the child.
        </div>
      </section>

      <section v-if="openApplications.length" class="space-y-3" aria-labelledby="apps-heading">
        <h2 id="apps-heading" class="text-sm font-semibold uppercase tracking-wide text-slate-500">
          Applications
        </h2>
        <ul class="space-y-2">
          <li
            v-for="a in openApplications"
            :key="a.application_id"
            class="rounded-2xl border border-stone-200 bg-white p-4 space-y-2"
            data-testid="application-row"
          >
            <div class="flex flex-wrap items-center justify-between gap-2">
              <p class="font-semibold text-slate-900">
                {{ a.learner_name }} · {{ a.program_title }}
              </p>
              <span class="inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold border" :class="STAGE_STYLE[a.stage]">
                {{ STAGE_LABEL[a.stage] }}
              </span>
            </div>
            <p class="text-sm text-slate-600">
              {{ a.stage_text }}
            </p>
            <p class="text-xs text-slate-400">
              <template v-if="a.reference">
                Reference {{ a.reference }} ·
              </template>
              sent {{ friendlyDay(a.submitted_at) }}
            </p>
          </li>
        </ul>
      </section>

      <section class="rounded-2xl border border-stone-200 bg-white p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p class="font-semibold text-slate-900">
            Another child would like to join?
          </p>
          <p class="text-sm text-slate-600">
            Apply with your consent; the school confirms your relationship before their records open.
          </p>
        </div>
        <UButton to="/parent/children/add" color="primary" icon="i-lucide-user-plus" class="rounded-full">
          Add a child
        </UButton>
      </section>
    </template>
  </div>
</template>
