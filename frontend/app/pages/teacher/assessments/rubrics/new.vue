<!--
  New rubric — /teacher/assessments/rubrics/new[?based_on=<rubricId>]

  Publish a rubric (1–12 criteria, each with what to look for). With ?based_on it publishes the
  next version of that rubric: the earlier version stays exactly as it was for past assessments.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { apiErrorDetail } from '~/features/assessments/composables/useObservationFramework'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type Rubric = components['schemas']['RubricResponse']

const route = useRoute()
const router = useRouter()
const { $api } = useNuxtApp()
const basedOn = typeof route.query.based_on === 'string' ? route.query.based_on : null

const base = ref<Rubric | null>(null)
const title = ref('')
const description = ref('')
const criteria = ref<{ label: string, look_for: string }[]>([{ label: '', look_for: '' }])
const saving = ref(false)
const error = ref<string | null>(null)

const canSave = computed(() =>
  title.value.trim().length >= 3 && criteria.value.length > 0
  && criteria.value.every(c => c.label.trim().length >= 2 && c.look_for.trim().length >= 3) && !saving.value,
)

function add() {
  if (criteria.value.length < 12) criteria.value.push({ label: '', look_for: '' })
}
function remove(i: number) {
  criteria.value.splice(i, 1)
}
function move(i: number, delta: number) {
  const j = i + delta
  if (j < 0 || j >= criteria.value.length) return
  const list = criteria.value
  const [item] = list.splice(i, 1)
  if (item) list.splice(j, 0, item)
}

async function save() {
  if (!canSave.value) return
  saving.value = true
  error.value = null
  try {
    await $api<Rubric>('/api/v1/teacher/rubrics', {
      method: 'POST',
      body: {
        title: title.value,
        description: description.value || null,
        criteria: criteria.value,
        based_on_rubric_id: basedOn,
      },
    })
    await router.push('/teacher/assessments')
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'The rubric could not be published.')
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  if (!basedOn) return
  try {
    base.value = await $api<Rubric>(`/api/v1/teacher/rubrics/${basedOn}`, { method: 'GET' })
    title.value = base.value.title
    description.value = base.value.description ?? ''
    criteria.value = base.value.criteria.map(c => ({ label: c.label, look_for: c.look_for }))
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'The rubric to base this version on was not found.')
  }
})
useHead({ title: 'New rubric — Jjenga Code Teacher' })
</script>

<template>
  <form class="space-y-5" data-testid="rubric-form" @submit.prevent="save">
    <NuxtLink to="/teacher/assessments" class="text-xs text-purple-600 hover:text-purple-700 font-semibold inline-flex items-center gap-1">
      <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
      Assessments
    </NuxtLink>
    <div>
      <h1 class="text-2xl font-heading font-bold text-slate-900">{{ base ? `New version of ${base.title}` : 'New rubric' }}</h1>
      <p class="text-sm text-slate-500">
        <template v-if="base">This publishes version {{ base.version + 1 }}. Version {{ base.version }} stays unchanged for the assessments that used it.</template>
        <template v-else>Shared with every teacher once published. Describe what you can see a learner do, not a mark.</template>
      </p>
    </div>

    <section class="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
      <label class="block space-y-1">
        <span class="text-xs font-semibold text-slate-700">Title</span>
        <input v-model="title" maxlength="120" data-testid="rubric-title" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="e.g. Scratch game">
      </label>
      <label class="block space-y-1">
        <span class="text-xs font-semibold text-slate-700">When to use it <span class="font-normal text-slate-400">(optional)</span></span>
        <input v-model="description" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm">
      </label>
    </section>

    <section class="space-y-2">
      <h2 class="text-sm font-semibold text-slate-700">Criteria <span class="font-normal text-slate-400">({{ criteria.length }} of 12)</span></h2>
      <div v-for="(c, i) in criteria" :key="i" class="bg-white rounded-xl border border-slate-200 p-4 space-y-2" data-testid="criterion-row">
        <div class="flex items-center gap-2">
          <span class="text-xs font-semibold text-slate-400 w-5">{{ i + 1 }}.</span>
          <input v-model="c.label" maxlength="80" class="flex-1 px-3 py-1.5 rounded-lg border border-slate-200 text-sm" placeholder="Criterion, e.g. Debugging">
          <button type="button" class="p-1 text-slate-400 hover:text-slate-700" aria-label="Move up" @click="move(i, -1)"><UIcon name="i-lucide-arrow-up" class="w-4 h-4" /></button>
          <button type="button" class="p-1 text-slate-400 hover:text-slate-700" aria-label="Move down" @click="move(i, 1)"><UIcon name="i-lucide-arrow-down" class="w-4 h-4" /></button>
          <button type="button" class="p-1 text-slate-400 hover:text-rose-600" aria-label="Remove" :disabled="criteria.length === 1" @click="remove(i)"><UIcon name="i-lucide-x" class="w-4 h-4" /></button>
        </div>
        <input v-model="c.look_for" maxlength="300" class="w-full px-3 py-1.5 rounded-lg border border-slate-200 text-xs" placeholder="What to look for, e.g. Finds a bug and explains the fix.">
      </div>
      <button v-if="criteria.length < 12" type="button" class="text-xs font-semibold text-purple-700" data-testid="add-criterion" @click="add">+ Add criterion</button>
    </section>

    <p v-if="error" class="text-xs text-rose-700" role="alert">{{ error }}</p>
    <div class="flex justify-end">
      <UButton type="submit" :loading="saving" :disabled="!canSave" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" data-testid="publish-rubric">
        Publish {{ base ? `version ${base.version + 1}` : 'rubric' }}
      </UButton>
    </div>
  </form>
</template>
