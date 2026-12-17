<!--
  Learner portfolio — /learner/portfolio
  Finished (reviewed) work, each with a short story the child tells: the problem, who it is for,
  what they built and what they changed after feedback. This is the start of their builder story,
  and the habit that later becomes a real pitch.
-->
<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'

definePageMeta({ layout: 'learner', middleware: 'learner' })
useHead({ title: 'My portfolio — Jjenga Code' })

type Portfolio = components['schemas']['PortfolioResponse']
type Item = Portfolio['items'][number]
type Story = Pick<Item, 'problem' | 'for_whom' | 'what_i_built' | 'what_i_changed' | 'featured'>

const { $api } = useNuxtApp()
const items = ref<Item[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const editing = ref<string | null>(null)
const saving = ref(false)
const form = reactive<Story>({ problem: '', for_whom: '', what_i_built: '', what_i_changed: '', featured: true })

const PROMPTS: { key: keyof Omit<Story, 'featured'>, label: string }[] = [
  { key: 'problem', label: 'What problem were you solving?' },
  { key: 'for_whom', label: 'Who is it for?' },
  { key: 'what_i_built', label: 'What did you build?' },
  { key: 'what_i_changed', label: 'What did you change after feedback?' },
]

function edit(item: Item) {
  editing.value = item.submission_id
  for (const p of PROMPTS) form[p.key] = item[p.key] ?? ''
  form.featured = item.featured
}

async function save(id: string) {
  saving.value = true
  error.value = null
  try {
    const body = Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v === '' ? null : v]))
    items.value = (await $api<Portfolio>(`/api/v1/learner/portfolio/${id}`, { method: 'PUT', body })).items
    editing.value = null
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not save your story.'
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  try {
    items.value = (await $api<Portfolio>('/api/v1/learner/portfolio', { method: 'GET' })).items
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'We could not load your portfolio.'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="space-y-4">
    <div>
      <h1 class="text-2xl font-bold">
        My portfolio
      </h1>
      <p class="text-sm text-slate-500">
        Work your teacher has looked at. Tell the story of what you built.
      </p>
    </div>
    <UAlert v-if="error" color="error" variant="subtle" :description="error" />
    <USkeleton v-if="loading" class="h-32 rounded-2xl" />
    <p v-else-if="!items.length" class="rounded-2xl bg-white border border-dashed border-stone-300 p-6 text-center text-sm text-slate-500">
      Finished work shows here after your teacher looks at it.
    </p>
    <ul v-else class="grid gap-3">
      <li v-for="item in items" :key="item.submission_id" class="rounded-2xl bg-white border border-stone-200 p-4 space-y-3" data-testid="portfolio-item">
        <div class="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p class="font-bold text-slate-900">
              {{ item.assignment_title }}
            </p>
            <p class="text-xs text-slate-500">
              {{ item.class_name }} · {{ item.category }}
            </p>
          </div>
          <a v-if="item.evidence_url" :href="item.evidence_url" target="_blank" rel="noopener noreferrer" class="text-sm font-semibold text-emerald-700">
            See it →
          </a>
        </div>

        <form v-if="editing === item.submission_id" class="space-y-3" @submit.prevent="save(item.submission_id)">
          <UFormField v-for="p in PROMPTS" :key="p.key" :label="p.label">
            <UTextarea v-model="form[p.key] as string" :rows="2" class="w-full" />
          </UFormField>
          <UCheckbox v-model="form.featured" label="Show this one first" />
          <div class="flex gap-2">
            <UButton type="submit" class="rounded-full" :loading="saving" data-testid="save-story">
              Save my story
            </UButton>
            <UButton color="neutral" variant="ghost" @click="editing = null">
              Cancel
            </UButton>
          </div>
        </form>
        <template v-else>
          <dl v-if="PROMPTS.some(p => item[p.key])" class="space-y-2 text-sm">
            <div v-for="p in PROMPTS.filter(p => item[p.key])" :key="p.key">
              <dt class="font-semibold text-slate-700">
                {{ p.label }}
              </dt>
              <dd class="text-slate-600">
                {{ item[p.key] }}
              </dd>
            </div>
          </dl>
          <p v-if="item.feedback" class="text-sm bg-emerald-50 text-emerald-900 rounded-lg px-3 py-2">
            <span class="font-semibold">Teacher:</span> {{ item.feedback }}
          </p>
          <UButton size="sm" variant="soft" class="rounded-full" icon="i-lucide-pencil" data-testid="edit-story" @click="edit(item)">
            {{ PROMPTS.some(p => item[p.key]) ? 'Edit my story' : 'Tell its story' }}
          </UButton>
        </template>
      </li>
    </ul>
  </div>
</template>
