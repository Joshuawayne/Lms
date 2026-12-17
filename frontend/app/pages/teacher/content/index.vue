<!--
  Content library — /teacher/content

  Every activity a teacher can use: Jjenga Code templates, activities colleagues have published,
  and the teacher's own drafts. Templates and colleagues' work are duplicated into a private
  draft before editing, so nobody changes anyone else's published version.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { CATEGORY_LABELS } from '~/features/activities/blocks/registry'
import { apiErrorDetail } from '~/features/assessments/composables/useObservationFramework'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type Library = components['schemas']['LibraryResponse']
type Item = components['schemas']['LibraryItemResponse']
type Activity = components['schemas']['ActivityResponse']

const { $api } = useNuxtApp()
const router = useRouter()
const library = ref<Library | null>(null)
const error = ref<string | null>(null)
const busy = ref<string | null>(null)
const query = ref('')
const newTitle = ref('')
const newCategory = ref<components['schemas']['CreateActivityRequest']['category']>('lesson')
const creating = ref(false)

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase()
  return (library.value?.items ?? []).filter(i => !q || i.title.toLowerCase().includes(q) || (i.summary ?? '').toLowerCase().includes(q))
})
const groups = computed(() => [
  { key: 'mine', label: 'My activities', items: filtered.value.filter(i => i.is_mine) },
  { key: 'templates', label: 'Jjenga Code templates', items: filtered.value.filter(i => i.is_template) },
  { key: 'shared', label: 'Shared by other teachers', items: filtered.value.filter(i => !i.is_mine && !i.is_template) },
])

async function load() {
  try {
    library.value = await $api<Library>('/api/v1/teacher/activities', { method: 'GET' })
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Failed to load the library.')
  }
}

async function duplicate(item: Item) {
  busy.value = item.activity_id
  try {
    const copy = await $api<Activity>(`/api/v1/teacher/activities/${item.activity_id}/duplicate`, { method: 'POST', body: {} })
    await router.push(`/teacher/activities/${copy.id}`)
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not duplicate this activity.')
  } finally {
    busy.value = null
  }
}

async function create() {
  if (newTitle.value.trim().length < 3) return
  busy.value = 'new'
  try {
    const a = await $api<Activity>('/api/v1/teacher/activities', {
      method: 'POST',
      body: { title: newTitle.value, category: newCategory.value, blocks: [] },
    })
    await router.push(`/teacher/activities/${a.id}`)
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not create the activity.')
  } finally {
    busy.value = null
  }
}

onMounted(load)
useHead({ title: 'Content — Jjenga Code Teacher' })
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
      <div>
        <h1 class="text-2xl font-heading font-bold text-slate-900">Content</h1>
        <p class="text-sm text-slate-500">Lessons, quizzes, projects, coding and reflection activities. Build once, reuse, assign to a class.</p>
      </div>
      <div class="flex gap-2 self-start">
        <UButton to="/teacher/content/skills" icon="i-lucide-network" color="neutral" variant="outline" class="rounded-lg" data-testid="skill-frameworks-link">
          Skill frameworks
        </UButton>
        <UButton v-if="!creating" icon="i-lucide-plus" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" data-testid="new-activity" @click="creating = true">
          New activity
        </UButton>
      </div>
    </div>

    <form v-if="creating" class="bg-white rounded-2xl border border-purple-200 p-4 flex flex-col sm:flex-row gap-2" @submit.prevent="create">
      <input v-model="newTitle" maxlength="120" class="flex-1 px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Title, e.g. Scratch maze game" data-testid="new-activity-title">
      <select v-model="newCategory" class="px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white" aria-label="Kind of activity">
        <option v-for="(label, key) in CATEGORY_LABELS" :key="key" :value="key">{{ label }}</option>
      </select>
      <UButton type="submit" :loading="busy === 'new'" :disabled="newTitle.trim().length < 3" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" data-testid="create-activity">Create</UButton>
      <UButton color="neutral" variant="ghost" class="rounded-lg" @click="creating = false">Cancel</UButton>
    </form>

    <input v-model="query" type="search" class="w-full sm:max-w-sm px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Search the library">
    <p v-if="error" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs" role="alert">{{ error }}</p>

    <section v-for="g in groups" :key="g.key" class="space-y-2" :data-testid="`library-${g.key}`">
      <h2 class="text-sm font-semibold text-slate-700">{{ g.label }} <span class="font-normal text-slate-400">({{ g.items.length }})</span></h2>
      <p v-if="!g.items.length" class="text-xs text-slate-400">Nothing here yet.</p>
      <div class="grid sm:grid-cols-2 gap-3">
        <article v-for="i in g.items" :key="i.activity_id" class="bg-white rounded-xl border border-slate-200 p-4 flex flex-col gap-2">
          <div class="flex items-start justify-between gap-2">
            <NuxtLink :to="`/teacher/activities/${i.activity_id}`" class="text-sm font-semibold text-slate-900 hover:text-purple-700">{{ i.title }}</NuxtLink>
            <span class="shrink-0 px-1.5 py-0.5 rounded bg-purple-50 text-purple-800 text-[10px] font-semibold">{{ CATEGORY_LABELS[i.category] }}</span>
          </div>
          <p v-if="i.summary" class="text-xs text-slate-500">{{ i.summary }}</p>
          <p class="text-[11px] text-slate-400 mt-auto">
            {{ i.block_count }} blocks ·
            <template v-if="i.latest_version">v{{ i.latest_version }} published</template><template v-else>draft, not published</template>
            <template v-if="i.is_mine && i.latest_version && i.has_unpublished_changes"> · unpublished changes</template>
            <template v-if="!i.is_mine"> · {{ i.owner_name }}</template>
          </p>
          <div class="flex gap-3 text-xs font-semibold">
            <NuxtLink :to="`/teacher/activities/${i.activity_id}`" class="text-purple-700">{{ i.is_mine ? 'Edit' : 'Preview' }}</NuxtLink>
            <button v-if="i.latest_version" type="button" class="text-slate-600 hover:text-slate-900" :disabled="busy !== null" :data-testid="`duplicate-${i.activity_id}`" @click="duplicate(i)">
              {{ busy === i.activity_id ? 'Copying…' : 'Duplicate' }}
            </button>
          </div>
        </article>
      </div>
    </section>
  </div>
</template>
