<!--
  SkillTagger — tag an activity, and single questions or other parts of it, with the skills they
  build, from one program's framework at a time. Tags belong to the program, not to the activity,
  so teachers can tag templates and colleagues' activities for their own program. Untagged work
  still counts; it just does not move the skill map.
-->
<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import type { Block } from '~/features/activities/blocks/types'
import { AREA_BY_VALUE } from '~/features/skills/composables/areas'

const props = defineProps<{ activityId: string, blocks: Block[] }>()

type Tags = components['schemas']['ActivitySkillTagsResponse']

const { $api } = useNuxtApp()
const doc = ref<Tags | null>(null)
const programId = ref('')
const error = ref<string | null>(null)
const saving = ref<string | null>(null)

const framework = computed(() => doc.value?.frameworks.find(f => f.program_id === programId.value) ?? null)

/** The parts that can carry their own tags: '' is the whole activity. */
const parts = computed(() => [
  { id: '', label: 'Whole activity' },
  ...props.blocks
    .filter(b => ['question', 'code', 'project', 'decision', 'reflection'].includes(b.type))
    .map((b, i) => ({ id: b.id, label: `${i + 1}. ${blockLabel(b)}` })),
])

function blockLabel(b: Block): string {
  const d = b.data as unknown as Record<string, unknown>
  const text = (d.prompt ?? d.brief ?? d.text ?? (Array.isArray(d.prompts) ? d.prompts[0] : '') ?? '') as string
  const kind = b.type === 'question' ? 'Question' : b.type.charAt(0).toUpperCase() + b.type.slice(1)
  return text ? `${kind}: ${text.length > 60 ? `${text.slice(0, 60)}…` : text}` : kind
}

function tagged(partId: string): Set<string> {
  return new Set(doc.value?.tags.filter(t => t.block_id === partId && t.program_id === programId.value).map(t => t.skill_id) ?? [])
}

async function load() {
  try {
    doc.value = await $api<Tags>(`/api/v1/skills/activities/${props.activityId}/tags`, { method: 'GET' })
    if (!programId.value && doc.value.frameworks.length) programId.value = doc.value.frameworks[0]!.program_id
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not load skill tags.'
  }
}

async function toggle(partId: string, skillId: string) {
  const next = tagged(partId)
  if (next.has(skillId)) next.delete(skillId)
  else next.add(skillId)
  saving.value = `${partId}:${skillId}`
  error.value = null
  try {
    doc.value = await $api<Tags>(`/api/v1/skills/activities/${props.activityId}/tags`, {
      method: 'PUT',
      body: { program_id: programId.value, block_id: partId, skill_ids: [...next] },
    })
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not save that tag.'
  } finally {
    saving.value = null
  }
}

onMounted(load)
watch(() => props.activityId, load)
</script>

<template>
  <div class="space-y-4" data-testid="skill-tagger">
    <p v-if="error" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs" role="alert">
      {{ error }}
    </p>
    <template v-if="doc">
      <p v-if="!doc.frameworks.length" class="text-sm text-slate-500">
        None of your programs has skills yet. <NuxtLink to="/teacher/content/skills" class="font-semibold text-purple-700">
          Start a skill framework
        </NuxtLink> first.
      </p>
      <template v-else>
        <div class="flex flex-wrap items-center gap-3">
          <label class="text-xs font-semibold text-slate-600">Program
            <select v-model="programId" class="ml-2 px-3 py-1.5 rounded-lg border border-slate-200 text-sm bg-white" data-testid="tag-program">
              <option v-for="f in doc.frameworks" :key="f.program_id" :value="f.program_id">{{ f.title }}</option>
            </select>
          </label>
          <span class="text-xs text-slate-500">Tap a skill to tag or untag it. Changes save straight away.</span>
        </div>
        <ul v-if="framework" class="space-y-3">
          <li v-for="p in parts" :key="p.id" class="bg-white rounded-2xl border border-slate-200 p-4 space-y-2" :data-testid="`tag-part-${p.id || 'whole'}`">
            <p class="text-sm font-semibold text-slate-900">
              {{ p.label }}
            </p>
            <div class="flex flex-wrap gap-1.5">
              <button
                v-for="s in framework.skills"
                :key="s.skill_id"
                type="button"
                class="px-2.5 py-1 rounded-full border text-xs font-semibold transition"
                :class="tagged(p.id).has(s.skill_id) ? AREA_BY_VALUE[s.area].tone : 'border-slate-200 text-slate-500 hover:border-slate-400'"
                :aria-pressed="tagged(p.id).has(s.skill_id)"
                :disabled="saving !== null"
                @click="toggle(p.id, s.skill_id)"
              >
                {{ tagged(p.id).has(s.skill_id) ? '✓ ' : '' }}{{ s.name }}
              </button>
            </div>
          </li>
        </ul>
      </template>
    </template>
  </div>
</template>
