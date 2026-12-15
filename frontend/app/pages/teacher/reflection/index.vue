<!--
  Reflection — /teacher/reflection[?session=<id>|?enrolment=<id>]

  The teacher's private notebook: recent sessions not yet reflected on (gentle prompts, never
  required), a quick note after a session, notes on support tried for a learner, and general notes
  on their own teaching. Only the author can read these — administrators and other teachers cannot,
  and they never appear in reports.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import ReflectionCard from '~/features/guidance/components/ReflectionCard.vue'
import ReflectionForm from '~/features/guidance/components/ReflectionForm.vue'
import { apiErrorDetail, formatShortDay } from '~/features/assessments/composables/useObservationFramework'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type Listing = components['schemas']['ReflectionListResponse']
type Kind = components['schemas']['ReflectionPromptsResponse']['kind']

const route = useRoute()
const { $api } = useNuxtApp()

const listing = ref<Listing | null>(null)
const loading = ref(true)
const fetchError = ref<string | null>(null)
const filter = ref<Kind | 'all'>('all')
const showArchived = ref(false)
const notice = ref<string | null>(null)

// The open form: which kind, and what it is linked to.
const form = ref<{ kind: Kind, sessionId?: string, enrolmentId?: string, context?: string } | null>(null)
const formKey = ref(0)

const items = computed(() =>
  (listing.value?.items ?? []).filter(r => filter.value === 'all' || r.kind === filter.value),
)

const FILTERS: [Kind | 'all', string][] = [
  ['all', 'All'],
  ['session', 'Sessions'],
  ['learner_support', 'Learners'],
  ['general', 'My teaching'],
]

async function load() {
  loading.value = true
  fetchError.value = null
  try {
    listing.value = await $api<Listing>('/api/v1/teacher/reflections', {
      method: 'GET',
      query: showArchived.value ? { include_archived: true } : undefined,
    })
  } catch (err: unknown) {
    fetchError.value = apiErrorDetail(err, 'Failed to load your reflections.')
  } finally {
    loading.value = false
  }
}

function open(kind: Kind, link: { sessionId?: string, enrolmentId?: string, context?: string } = {}) {
  form.value = { kind, ...link }
  formKey.value += 1
  notice.value = null
}

async function onSaved() {
  form.value = null
  notice.value = 'Reflection saved.'
  await load()
}

async function toggleArchived() {
  showArchived.value = !showArchived.value
  await load()
}

onMounted(async () => {
  await load()
  const session = typeof route.query.session === 'string' ? route.query.session : null
  const enrolment = typeof route.query.enrolment === 'string' ? route.query.enrolment : null
  const learner = typeof route.query.learner === 'string' ? route.query.learner : undefined
  if (session) {
    const s = listing.value?.sessions_to_reflect.find(x => x.session_id === session)
    open('session', { sessionId: session, context: s ? `${s.class_name} · session ${formatShortDay(s.scheduled_on)}` : undefined })
  } else if (enrolment) {
    open('learner_support', { enrolmentId: enrolment, context: learner })
  }
})
useHead({ title: 'Reflection — Jjenga Code Teacher' })
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
      <div>
        <h1 class="text-2xl font-heading font-bold text-slate-900">Reflection</h1>
        <p class="text-sm text-slate-500 flex items-center gap-1.5">
          <UIcon name="i-lucide-lock" class="w-4 h-4 text-amber-600" />
          Your private notebook. Only you can read it.
        </p>
      </div>
      <UButton v-if="!form" icon="i-lucide-notebook-pen" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg self-start" data-testid="new-reflection" @click="open('general')">
        New note on my teaching
      </UButton>
    </div>

    <div v-if="notice" class="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs" role="status">{{ notice }}</div>

    <ReflectionForm
      v-if="form && listing"
      :key="formKey"
      :prompts="listing.prompts"
      :kind="form.kind"
      :context="form.context"
      :session-id="form.sessionId"
      :enrolment-id="form.enrolmentId"
      @saved="onSaved"
      @cancel="form = null"
    />

    <div v-if="loading && !listing" class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-400">Loading…</div>
    <div v-else-if="fetchError" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">{{ fetchError }}</div>

    <template v-else-if="listing">
      <section v-if="listing.sessions_to_reflect.length" class="bg-amber-50/60 rounded-2xl border border-amber-200 p-5 space-y-3" data-testid="sessions-to-reflect">
        <div>
          <h2 class="text-base font-heading font-semibold text-slate-900">Sessions you could reflect on</h2>
          <p class="text-xs text-slate-500">Held in the last two weeks. Two minutes now saves guesswork next term — but it's never required.</p>
        </div>
        <div class="flex flex-wrap gap-2">
          <button
            v-for="s in listing.sessions_to_reflect"
            :key="s.session_id"
            type="button"
            class="px-3 py-2 rounded-xl bg-white border border-amber-200 hover:border-amber-400 text-left"
            @click="open('session', { sessionId: s.session_id, context: `${s.class_name} · session ${formatShortDay(s.scheduled_on)}` })"
          >
            <span class="block text-xs font-semibold text-slate-800">{{ s.class_name }}</span>
            <span class="block text-[11px] text-slate-500">{{ formatShortDay(s.scheduled_on) }}<template v-if="s.topic"> · {{ s.topic }}</template></span>
          </button>
        </div>
      </section>

      <section class="space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap gap-1">
            <button
              v-for="[value, label] in FILTERS"
              :key="value"
              type="button"
              class="px-2.5 py-1 rounded-lg text-[11px] font-semibold border"
              :class="filter === value ? 'bg-slate-800 text-white border-slate-800' : 'bg-white text-slate-600 border-slate-200'"
              @click="filter = value"
            >
              {{ label }}
            </button>
          </div>
          <button type="button" class="text-[11px] font-semibold text-slate-500 hover:text-slate-700" @click="toggleArchived">
            {{ showArchived ? 'Hide archived' : 'Show archived' }}
          </button>
        </div>
        <p v-if="!items.length" class="bg-white rounded-xl border border-dashed border-slate-300 p-6 text-center text-xs text-slate-500">
          No reflections yet. Notes on support for a learner can also be started from the learner's page.
        </p>
        <ReflectionCard v-for="r in items" :key="r.id" :reflection="r" :prompts="listing.prompts" @changed="load" />
      </section>
    </template>
  </div>
</template>
