<!--
  Program meeting view — /admin/programs/:id/meeting

  Built for the administrator's meetings with teachers: talking points, which skills each class's
  work covers (and which skills have no activity yet), changes waiting for approval, where
  learners are commonly stuck (counts only, never names), and content each teacher has added since
  the last meeting. Recording the meeting resets "since last meeting".
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import { AREA_BY_VALUE, KIND_LABEL } from '~/features/skills/composables/areas'

definePageMeta({ layout: 'admin', middleware: 'admin' })
useHead({ title: 'Program meeting — Jjenga Code Admin' })

type View = components['schemas']['SkillMeetingResponse']

const route = useRoute()
const { $api } = useNuxtApp()
const programId = computed(() => String(route.params.id))
const view = ref<View | null>(null)
const error = ref<string | null>(null)
const heldOn = ref(new Date().toISOString().slice(0, 10))
const notes = ref('')
const recording = ref(false)
const recorded = ref(false)

const day = (iso?: string | null) => (iso ? new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : '')
const coveredIn = (cls: View['classes'][number], skillId: string) => cls.covered.find(c => c.skill_id === skillId)?.assignments ?? 0

async function load() {
  try {
    view.value = await $api<View>(`/api/v1/admin/programs/${programId.value}/skill-meeting`, { method: 'GET' })
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not load the meeting view.'
  }
}

async function record() {
  recording.value = true
  error.value = null
  try {
    view.value = await $api<View>(`/api/v1/admin/programs/${programId.value}/skill-meetings`, {
      method: 'POST',
      body: { held_on: heldOn.value, notes: notes.value.trim() || null },
    })
    notes.value = ''
    recorded.value = true
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not record the meeting.'
  } finally {
    recording.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-wrap gap-4 text-sm font-semibold">
      <NuxtLink :to="`/admin/programs/${programId}/classes`" class="text-slate-500 hover:text-slate-900">Classes</NuxtLink>
      <NuxtLink :to="`/admin/programs/${programId}/skills`" class="text-slate-500 hover:text-slate-900">Skills</NuxtLink>
      <span class="text-slate-900 border-b-2 border-purple-600">Meeting view</span>
    </div>

    <p v-if="error" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">
      {{ error }}
    </p>

    <template v-if="view">
      <header>
        <h1 class="text-2xl font-heading font-bold text-slate-900">
          {{ view.title }}: teacher meeting
        </h1>
        <p class="text-sm text-slate-500">
          {{ view.last_meeting_on ? `Last meeting ${day(view.last_meeting_on)}.` : 'No meeting recorded yet.' }}
          “New content” counts from {{ day(view.since) }}.
        </p>
      </header>

      <section class="bg-purple-50 border border-purple-200 rounded-2xl p-4 space-y-2" data-testid="meeting-agenda">
        <h2 class="text-sm font-semibold text-purple-900">
          Talking points
        </h2>
        <ol v-if="view.agenda.length" class="list-decimal pl-5 space-y-1 text-sm text-purple-950">
          <li v-for="(a, i) in view.agenda" :key="i">
            {{ a }}
          </li>
        </ol>
        <p v-else class="text-sm text-purple-900">
          Nothing pressing. A good day to share what is working.
        </p>
      </section>

      <!-- Coverage -->
      <section class="bg-white rounded-2xl border border-slate-200 p-4 space-y-3" data-testid="meeting-coverage">
        <div class="flex flex-wrap items-baseline justify-between gap-2">
          <h2 class="text-sm font-semibold text-slate-900">
            Which skills each class’s work covers
          </h2>
          <span class="text-xs text-slate-500">Number = assignments tagged with the skill</span>
        </div>
        <p v-if="!view.skills.length" class="text-sm text-slate-500">
          This program has no skills yet. <NuxtLink :to="`/admin/programs/${programId}/skills`" class="font-semibold text-purple-700">Start the framework</NuxtLink>.
        </p>
        <div v-else class="overflow-x-auto">
          <table class="min-w-full text-sm">
            <thead>
              <tr class="text-left text-xs text-slate-500">
                <th class="py-2 pr-3 font-semibold">
                  Skill
                </th>
                <th v-for="c in view.classes" :key="c.class_id" class="py-2 px-2 font-semibold whitespace-nowrap">
                  {{ c.name }}
                </th>
                <th class="py-2 pl-2 font-semibold whitespace-nowrap">
                  Activities
                </th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="s in view.skills" :key="s.skill_id">
                <td class="py-2 pr-3">
                  <span class="text-[10px] font-bold uppercase mr-1 px-1.5 py-0.5 rounded border" :class="AREA_BY_VALUE[s.area].tone">{{ AREA_BY_VALUE[s.area].label.slice(0, 4) }}</span>
                  {{ s.name }}
                </td>
                <td v-for="c in view.classes" :key="c.class_id" class="py-2 px-2 text-center">
                  <span v-if="coveredIn(c, s.skill_id)" class="inline-block min-w-6 rounded-full bg-emerald-100 text-emerald-800 text-xs font-semibold px-2">{{ coveredIn(c, s.skill_id) }}</span>
                  <span v-else class="text-slate-300" aria-label="Not covered">—</span>
                </td>
                <td class="py-2 pl-2 text-center">
                  <span :class="s.activity_count ? 'text-slate-700' : 'text-amber-700 font-semibold'">{{ s.activity_count || 'none' }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <div class="grid gap-4 lg:grid-cols-2">
        <!-- Stuck -->
        <section class="bg-white rounded-2xl border border-slate-200 p-4 space-y-2" data-testid="meeting-stuck">
          <h2 class="text-sm font-semibold text-slate-900">
            Where learners are stuck
          </h2>
          <p class="text-xs text-slate-500">
            Learners asked to improve tagged work, or who checked a tagged question wrong twice without getting it since. Counts across all classes; no names.
          </p>
          <ul v-if="view.stuck.length" class="space-y-1.5">
            <li v-for="s in view.stuck" :key="s.skill_id" class="flex items-center justify-between text-sm">
              <span>{{ s.name }}</span>
              <span class="rounded-full bg-orange-100 text-orange-900 text-xs font-semibold px-2.5 py-0.5">{{ s.learners }} learner{{ s.learners === 1 ? '' : 's' }}</span>
            </li>
          </ul>
          <p v-else class="text-sm text-slate-500">
            No pattern yet. This fills in as tagged work is checked and reviewed.
          </p>
        </section>

        <!-- Pending -->
        <section class="bg-white rounded-2xl border border-slate-200 p-4 space-y-2" data-testid="meeting-pending">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-semibold text-slate-900">
              Proposed changes
            </h2>
            <NuxtLink v-if="view.pending.length" :to="`/admin/programs/${programId}/skills`" class="text-xs font-semibold text-purple-700">Decide →</NuxtLink>
          </div>
          <ul v-if="view.pending.length" class="space-y-2">
            <li v-for="c in view.pending" :key="c.change_id" class="text-sm">
              <span class="text-[10px] font-bold uppercase text-amber-800 mr-1">{{ KIND_LABEL[c.kind] }}</span>
              {{ c.kind === 'add' ? (c.payload as Record<string, string>).name : c.skill_name }}<template v-if="c.into_skill_name">
                → {{ c.into_skill_name }}
              </template>
              <span class="block text-xs text-slate-500">{{ c.proposed_by }} · {{ day(c.proposed_at) }}<template v-if="c.reason">
                · “{{ c.reason }}”
              </template></span>
            </li>
          </ul>
          <p v-else class="text-sm text-slate-500">
            Nothing waiting.
          </p>
        </section>
      </div>

      <!-- New content -->
      <section class="bg-white rounded-2xl border border-slate-200 p-4 space-y-3" data-testid="meeting-new-content">
        <h2 class="text-sm font-semibold text-slate-900">
          Added since {{ view.last_meeting_on ? 'the last meeting' : 'the last 30 days' }}
        </h2>
        <p v-if="!view.new_content.length" class="text-sm text-slate-500">
          No new published activities.
        </p>
        <div v-for="t in view.new_content" :key="t.teacher ?? ''" class="space-y-1">
          <p class="text-sm font-semibold text-slate-800">
            {{ t.teacher }} · {{ t.count }}
          </p>
          <ul class="pl-4 space-y-0.5">
            <li v-for="a in t.activities" :key="`${a.activity_id}-${a.version}`" class="text-sm text-slate-700">
              {{ a.title }} <span class="text-xs text-slate-500">v{{ a.version }} · {{ day(a.published_at) }}</span>
              <span v-if="!a.tagged" class="ml-1 text-[10px] font-bold uppercase text-amber-700">not tagged</span>
            </li>
          </ul>
        </div>
      </section>

      <!-- Record -->
      <form class="bg-white rounded-2xl border border-slate-200 p-4 space-y-3" data-testid="meeting-record" @submit.prevent="record">
        <h2 class="text-sm font-semibold text-slate-900">
          Record this meeting
        </h2>
        <div class="flex flex-wrap gap-3">
          <input v-model="heldOn" type="date" required class="px-3 py-2 rounded-lg border border-slate-200 text-sm">
          <input v-model="notes" maxlength="2000" class="flex-1 min-w-60 px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="What did you agree? (optional)">
          <UButton type="submit" :loading="recording" class="rounded-lg">
            Save
          </UButton>
        </div>
        <p v-if="recorded" class="text-xs text-emerald-700" role="status">
          Saved. New content now counts from this meeting.
        </p>
        <ul v-if="view.meetings.length" class="divide-y divide-slate-100 text-sm">
          <li v-for="m in view.meetings" :key="m.meeting_id" class="py-1.5">
            <span class="font-semibold">{{ day(m.held_on) }}</span>
            <span v-if="m.notes" class="text-slate-600"> · {{ m.notes }}</span>
          </li>
        </ul>
      </form>
    </template>
    <USkeleton v-else-if="!error" class="h-64 rounded-2xl" />
  </div>
</template>
