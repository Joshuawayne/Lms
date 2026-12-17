<!--
  Activity builder — /teacher/activities/:activityId

  Owners edit a private draft (autosaved) block by block, preview it as learners will see it, and
  publish an immutable version. Anyone can preview a published version, duplicate it, or assign
  it to one of their classes. Assignments keep the exact version they were given.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import BlockList from '~/features/activities/builder/components/BlockList.vue'
import { useActivityDraft } from '~/features/activities/builder/composables/useActivityDraft'
import ActivityPlayer from '~/features/activities/player/components/ActivityPlayer.vue'
import { CATEGORY_LABELS } from '~/features/activities/blocks/registry'
import { asBlocks } from '~/features/activities/blocks/types'
import SkillTagger from '~/features/skills/components/SkillTagger.vue'
import { apiErrorDetail, formatShortDay } from '~/features/assessments/composables/useObservationFramework'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

type TeacherClass = components['schemas']['TeacherClassResponse']
type Board = components['schemas']['ReviewBoardResponse']

const route = useRoute()
const router = useRouter()
const { $api } = useNuxtApp()
const activityId = String(route.params.activityId)
const { activity, title, summary, category, blocks, state, error, load, publish } = useActivityDraft(activityId)

const tab = ref<'edit' | 'preview' | 'skills' | 'versions'>('edit')
const previewVersion = ref<string | null>(null)
const publishing = ref(false)
const notice = ref<string | null>(null)

// Assign
const classes = ref<TeacherClass[]>([])
const assigning = ref(false)
const assignVersion = ref('')
const assignClass = ref('')
const assignTitle = ref('')
const assignDue = ref('')
const assignInstructions = ref('')
const assignBusy = ref(false)
const assignError = ref<string | null>(null)

const canEdit = computed(() => activity.value?.can_edit ?? false)
const versions = computed(() => activity.value?.versions ?? [])
// Tag the parts teachers will assign: the draft when they can edit it, else the latest version.
const tagBlocks = computed(() => (canEdit.value ? blocks.value : asBlocks(versions.value[0]?.blocks ?? [])))
const playing = computed(() => {
  if (canEdit.value && !previewVersion.value) return { title: title.value, blocks: blocks.value }
  const v = versions.value.find(x => x.id === previewVersion.value) ?? versions.value[0]
  return v ? { title: v.title, blocks: asBlocks(v.blocks) } : null
})
const saveLabel = computed(() => ({
  idle: 'All changes saved',
  dirty: 'Unsaved changes…',
  saving: 'Saving…',
  saved: 'All changes saved',
  error: 'Not saved',
  conflict: 'Edited elsewhere — reload',
})[state.value])

async function doPublish() {
  publishing.value = true
  notice.value = null
  if (await publish()) notice.value = `Published version ${activity.value?.versions[0]?.version}. Earlier versions and their assignments are unchanged.`
  publishing.value = false
}

async function openAssign() {
  assigning.value = true
  assignVersion.value = versions.value[0]?.id ?? ''
  assignTitle.value = versions.value[0]?.title ?? title.value
  if (!classes.value.length) {
    try {
      classes.value = (await $api<components['schemas']['TeacherClassListResponse']>('/api/v1/teacher/classes', { method: 'GET' })).items
      assignClass.value = classes.value[0]?.class_id ?? ''
    } catch (err: unknown) {
      assignError.value = apiErrorDetail(err, 'Could not load your classes.')
    }
  }
}

async function assign() {
  assignBusy.value = true
  assignError.value = null
  try {
    const board = await $api<Board>(`/api/v1/teacher/classes/${assignClass.value}/assignments`, {
      method: 'POST',
      body: {
        activity_version_id: assignVersion.value,
        title: assignTitle.value,
        instructions: assignInstructions.value || null,
        due_on: assignDue.value || null,
      },
    })
    await router.push(`/teacher/submissions/${board.id}`)
  } catch (err: unknown) {
    assignError.value = apiErrorDetail(err, 'Could not create the assignment.')
  } finally {
    assignBusy.value = false
  }
}

async function duplicate() {
  try {
    const copy = await $api<components['schemas']['ActivityResponse']>(`/api/v1/teacher/activities/${activityId}/duplicate`, { method: 'POST', body: {} })
    // Same page, new activity: load it fresh.
    window.location.assign(`/teacher/activities/${copy.id}`)
  } catch (err: unknown) {
    notice.value = apiErrorDetail(err, 'Could not duplicate.')
  }
}

onMounted(async () => {
  await load()
  if (!canEdit.value) tab.value = 'preview'
})
useHead({ title: computed(() => `${title.value || activity.value?.versions[0]?.title || 'Activity'} — Jjenga Code Teacher`) })
</script>

<template>
  <div class="space-y-5">
    <NuxtLink to="/teacher/content" class="text-xs text-purple-600 hover:text-purple-700 font-semibold inline-flex items-center gap-1">
      <UIcon name="i-lucide-arrow-left" class="w-4 h-4" /> Content
    </NuxtLink>

    <p v-if="error && !activity" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">{{ error }}</p>

    <template v-if="activity">
      <div class="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-3">
        <div class="flex-1 min-w-0 space-y-2">
          <template v-if="canEdit">
            <input v-model="title" maxlength="120" class="w-full text-2xl font-heading font-bold text-slate-900 bg-transparent border-b border-transparent focus:border-purple-300 outline-none" aria-label="Title" data-testid="activity-title">
            <div class="flex flex-col sm:flex-row gap-2">
              <input v-model="summary" maxlength="500" class="flex-1 px-3 py-1.5 rounded-lg border border-slate-200 text-sm" placeholder="One-line summary (optional)">
              <select v-model="category" class="px-3 py-1.5 rounded-lg border border-slate-200 text-sm bg-white" aria-label="Kind of activity">
                <option v-for="(label, key) in CATEGORY_LABELS" :key="key" :value="key">{{ label }}</option>
              </select>
            </div>
          </template>
          <template v-else>
            <h1 class="text-2xl font-heading font-bold text-slate-900">{{ versions[0]?.title }}</h1>
            <p class="text-xs text-slate-500">{{ activity.is_template ? 'Jjenga Code template' : 'Shared by another teacher' }} · read-only. Duplicate it to make your own version.</p>
          </template>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <span v-if="canEdit" class="text-[11px]" :class="state === 'error' || state === 'conflict' ? 'text-rose-600' : 'text-slate-400'" data-testid="save-state">{{ saveLabel }}</span>
          <UButton v-if="canEdit" :loading="publishing" :disabled="!blocks.length || state === 'conflict'" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" data-testid="publish-activity" @click="doPublish">
            Publish {{ versions.length ? `version ${(versions[0]?.version ?? 0) + 1}` : '' }}
          </UButton>
          <UButton v-if="versions.length" color="neutral" variant="outline" class="rounded-lg bg-white" icon="i-lucide-send" data-testid="assign-activity" @click="openAssign">Assign to class</UButton>
          <UButton v-if="!canEdit && versions.length" color="neutral" variant="outline" class="rounded-lg bg-white" icon="i-lucide-copy" @click="duplicate">Duplicate</UButton>
        </div>
      </div>

      <p v-if="error && activity" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs" role="alert">{{ error }}</p>
      <p v-if="notice" class="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs" role="status">{{ notice }}</p>

      <form v-if="assigning" class="bg-white rounded-2xl border border-purple-200 p-4 space-y-3" data-testid="assign-form" @submit.prevent="assign">
        <h2 class="text-sm font-semibold text-slate-900">Assign to a class</h2>
        <div class="grid sm:grid-cols-2 gap-3">
          <label class="space-y-1"><span class="block text-[11px] font-semibold text-slate-600">Class</span>
            <select v-model="assignClass" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white">
              <option v-for="c in classes" :key="c.class_id" :value="c.class_id">{{ c.class_name }}</option>
            </select>
          </label>
          <label class="space-y-1"><span class="block text-[11px] font-semibold text-slate-600">Version</span>
            <select v-model="assignVersion" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white">
              <option v-for="v in versions" :key="v.id" :value="v.id">Version {{ v.version }} · {{ formatShortDay(v.published_at.slice(0, 10)) }}</option>
            </select>
          </label>
          <label class="space-y-1"><span class="block text-[11px] font-semibold text-slate-600">Title for learners</span>
            <input v-model="assignTitle" maxlength="120" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm">
          </label>
          <label class="space-y-1"><span class="block text-[11px] font-semibold text-slate-600">Due (optional)</span>
            <input v-model="assignDue" type="date" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm">
          </label>
        </div>
        <textarea v-model="assignInstructions" rows="2" maxlength="2000" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Instructions for this class (optional)" />
        <p v-if="assignError" class="text-xs text-rose-700">{{ assignError }}</p>
        <div class="flex justify-end gap-2">
          <UButton color="neutral" variant="ghost" class="rounded-lg" @click="assigning = false">Cancel</UButton>
          <UButton type="submit" :loading="assignBusy" :disabled="!assignClass || !assignVersion || assignTitle.trim().length < 3" class="bg-purple-600 hover:bg-purple-700 text-white rounded-lg" data-testid="confirm-assign">Assign</UButton>
        </div>
      </form>

      <div class="flex gap-1 border-b border-slate-200">
        <button v-for="t in (canEdit ? ['edit', 'preview', 'skills', 'versions'] as const : ['preview', 'skills', 'versions'] as const)" :key="t" type="button" class="px-3 py-2 text-sm font-semibold border-b-2 -mb-px" :class="tab === t ? 'border-purple-600 text-purple-700' : 'border-transparent text-slate-500'" :data-testid="`tab-${t}`" @click="tab = t">
          {{ t === 'edit' ? 'Build' : t === 'preview' ? 'Preview' : t === 'skills' ? 'Skills' : `Versions (${versions.length})` }}
        </button>
      </div>

      <BlockList v-if="tab === 'edit' && canEdit" v-model="blocks" />

      <div v-else-if="tab === 'preview'" class="max-w-2xl">
        <select v-if="versions.length && canEdit" v-model="previewVersion" class="mb-3 px-3 py-1.5 rounded-lg border border-slate-200 text-xs bg-white" aria-label="What to preview">
          <option :value="null">Current draft</option>
          <option v-for="v in versions" :key="v.id" :value="v.id">Published version {{ v.version }}</option>
        </select>
        <ActivityPlayer v-if="playing && playing.blocks.length" :blocks="playing.blocks" :title="playing.title" reveal-answers />
        <p v-else class="text-sm text-slate-500">Nothing to preview yet.</p>
      </div>

      <SkillTagger v-else-if="tab === 'skills'" :activity-id="activityId" :blocks="tagBlocks" class="max-w-3xl" />

      <ul v-else-if="tab === 'versions'" class="bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100">
        <li v-if="!versions.length" class="p-4 text-sm text-slate-500">Not published yet. Publishing creates version 1; later changes become version 2, and so on.</li>
        <li v-for="v in versions" :key="v.id" class="p-4 flex items-center justify-between gap-2">
          <span class="text-sm text-slate-800"><span class="font-semibold">Version {{ v.version }}</span> · {{ v.title }} · {{ v.blocks.length }} blocks</span>
          <span class="text-xs text-slate-500">{{ formatShortDay(v.published_at.slice(0, 10)) }}
            <button type="button" class="ml-2 font-semibold text-purple-700" @click="previewVersion = v.id; tab = 'preview'">Preview</button>
          </span>
        </li>
      </ul>
    </template>
  </div>
</template>
