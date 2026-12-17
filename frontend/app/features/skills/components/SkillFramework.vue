<!--
  SkillFramework — one program's skill framework, for teachers and administrators.

  Skills are grouped by area. Any teacher of the program proposes a new skill, a change, a merge
  or retiring a skill; the lead teacher or an administrator approves or rejects proposals, and
  their own changes apply at once. Merging keeps learners' history with the surviving skill.
  Everything here is checked again by the server.
-->
<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import { AREAS, AREA_BY_VALUE, KIND_LABEL, type SkillAreaValue } from '~/features/skills/composables/areas'

const props = defineProps<{ programId: string }>()

type Framework = components['schemas']['SkillFrameworkResponse']
type Skill = Framework['skills'][number]
type Change = Framework['changes'][number]
type Outcome = components['schemas']['SkillChangeOutcome']
type ProposeBody = components['schemas']['ProposeSkillChangeRequest']

const { $api } = useNuxtApp()
const fw = ref<Framework | null>(null)
const error = ref<string | null>(null)
const notice = ref<string | null>(null)
const busy = ref(false)

// One editor at a time: adding, or acting on one skill.
type Mode = { kind: 'add' } | { kind: 'edit' | 'merge' | 'retire', skill: Skill }
const mode = ref<Mode | null>(null)
const form = reactive({ name: '', area: 'technical' as SkillAreaValue, description: '', buildsOn: '', into: '', reason: '' })
const decisionNote = reactive<Record<string, string>>({})
const showHistory = ref(false)

const pending = computed(() => fw.value?.changes.filter(c => c.status === 'pending') ?? [])
const history = computed(() => fw.value?.changes.filter(c => c.status !== 'pending') ?? [])
const byArea = computed(() => AREAS.map(a => ({ ...a, skills: fw.value?.skills.filter(s => s.area === a.value) ?? [] })))
const skillName = (id?: string | null) => fw.value?.skills.find(s => s.skill_id === id)?.name ?? 'a skill'

function describe(c: Change): string {
  const p = c.payload as Record<string, string | null>
  if (c.kind === 'add') return `Add “${p.name}” to ${AREA_BY_VALUE[p.area as SkillAreaValue]?.label ?? p.area}${p.builds_on_skill_id ? `, building on ${skillName(p.builds_on_skill_id)}` : ''}`
  if (c.kind === 'merge') return `Merge “${c.skill_name}” into “${c.into_skill_name ?? 'another skill'}”`
  if (c.kind === 'retire') return `Retire “${c.skill_name}”`
  const parts: string[] = []
  if (p.name) parts.push(`rename to “${p.name}”`)
  if (p.area) parts.push(`move to ${AREA_BY_VALUE[p.area as SkillAreaValue]?.label ?? p.area}`)
  if ('description' in p) parts.push(p.description ? 'new description' : 'remove description')
  if ('builds_on_skill_id' in p) parts.push(p.builds_on_skill_id ? `builds on ${skillName(p.builds_on_skill_id)}` : 'builds on nothing')
  return `“${c.skill_name}”: ${parts.join(', ')}`
}

function open(next: Mode) {
  mode.value = next
  error.value = null
  const s = next.kind === 'add' ? null : next.skill
  form.name = s?.name ?? ''
  form.area = (s?.area ?? 'technical') as SkillAreaValue
  form.description = s?.description ?? ''
  form.buildsOn = s?.builds_on_skill_id ?? ''
  form.into = ''
  form.reason = ''
}

async function load() {
  try {
    fw.value = await $api<Framework>(`/api/v1/skills/programs/${props.programId}`, { method: 'GET' })
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not load the skill framework.'
  }
}

function body(): ProposeBody | null {
  const m = mode.value
  if (!m) return null
  const reason = form.reason.trim() || null
  if (m.kind === 'add') {
    return { kind: 'add', name: form.name, area: form.area, description: form.description || null, builds_on_skill_id: form.buildsOn || null, reason, clear_builds_on: false }
  }
  if (m.kind === 'merge') return { kind: 'merge', skill_id: m.skill.skill_id, into_skill_id: form.into || null, reason, clear_builds_on: false }
  if (m.kind === 'retire') return { kind: 'retire', skill_id: m.skill.skill_id, reason, clear_builds_on: false }
  const s = m.skill
  const out: ProposeBody = { kind: 'edit', skill_id: s.skill_id, reason, clear_builds_on: false }
  if (form.name.trim() !== s.name) out.name = form.name
  if (form.area !== s.area) out.area = form.area
  if (form.description.trim() !== (s.description ?? '')) out.description = form.description
  if ((form.buildsOn || null) !== (s.builds_on_skill_id ?? null)) {
    if (form.buildsOn) out.builds_on_skill_id = form.buildsOn
    else out.clear_builds_on = true
  }
  return out
}

async function submit() {
  const b = body()
  if (!b) return
  busy.value = true
  error.value = null
  try {
    const res = await $api<Outcome>(`/api/v1/skills/programs/${props.programId}/changes`, { method: 'POST', body: b })
    fw.value = res.framework
    notice.value = res.applied ? 'Done. The framework is updated.' : 'Sent for approval. The lead teacher or an administrator will decide.'
    mode.value = null
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'That change could not be saved.'
  } finally {
    busy.value = false
  }
}

async function decide(c: Change, decision: 'approve' | 'reject') {
  busy.value = true
  error.value = null
  try {
    const res = await $api<Outcome>(`/api/v1/skills/changes/${c.change_id}/decision`, {
      method: 'POST',
      body: { decision, note: decisionNote[c.change_id]?.trim() || null },
    })
    fw.value = res.framework
    notice.value = decision === 'approve' ? 'Approved and applied.' : 'Rejected. The teacher will see your note.'
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not record that decision.'
  } finally {
    busy.value = false
  }
}

async function withdraw(c: Change) {
  busy.value = true
  try {
    await $api(`/api/v1/skills/changes/${c.change_id}/withdraw`, { method: 'POST' })
    await load()
    notice.value = 'Proposal withdrawn.'
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not withdraw it.'
  } finally {
    busy.value = false
  }
}

const day = (iso?: string | null) => (iso ? new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' }) : '')

onMounted(load)
defineExpose({ reload: load })
</script>

<template>
  <div class="space-y-5" data-testid="skill-framework">
    <div v-if="fw" class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 class="text-2xl font-heading font-bold text-slate-900">
          {{ fw.title }} skills
        </h1>
        <p class="text-sm text-slate-500">
          {{ fw.can_approve ? 'You can approve changes here; your own changes apply at once.' : 'Your proposals go to the lead teacher or an administrator.' }}
        </p>
      </div>
      <UButton v-if="fw.can_propose" icon="i-lucide-plus" class="rounded-lg" data-testid="add-skill" @click="open({ kind: 'add' })">
        {{ fw.can_approve ? 'Add a skill' : 'Propose a skill' }}
      </UButton>
    </div>

    <p v-if="error" class="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-sm" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm" role="status">
      {{ notice }}
    </p>

    <!-- Editor -->
    <form v-if="mode && fw" class="bg-white rounded-2xl border border-purple-200 p-4 space-y-3" data-testid="skill-editor" @submit.prevent="submit">
      <h2 class="text-sm font-semibold text-slate-900">
        <template v-if="mode.kind === 'add'">
          New skill
        </template>
        <template v-else-if="mode.kind === 'edit'">
          Change “{{ mode.skill.name }}”
        </template>
        <template v-else-if="mode.kind === 'merge'">
          Merge “{{ mode.skill.name }}” into another skill
        </template>
        <template v-else>
          Retire “{{ mode.skill.name }}”
        </template>
      </h2>

      <template v-if="mode.kind === 'add' || mode.kind === 'edit'">
        <div class="grid sm:grid-cols-2 gap-3">
          <label class="space-y-1"><span class="block text-[11px] font-semibold text-slate-600">Name</span>
            <input v-model="form.name" maxlength="80" required class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="e.g. Debugging" data-testid="skill-name">
          </label>
          <label class="space-y-1"><span class="block text-[11px] font-semibold text-slate-600">Area</span>
            <select v-model="form.area" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white" data-testid="skill-area">
              <option v-for="a in AREAS" :key="a.value" :value="a.value">{{ a.label }} ({{ a.hint }})</option>
            </select>
          </label>
        </div>
        <label class="block space-y-1"><span class="block text-[11px] font-semibold text-slate-600">What it looks like when a learner has it (optional)</span>
          <textarea v-model="form.description" rows="2" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" />
        </label>
        <label class="block space-y-1"><span class="block text-[11px] font-semibold text-slate-600">Builds on (optional)</span>
          <select v-model="form.buildsOn" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white" data-testid="skill-builds-on">
            <option value="">Nothing earlier</option>
            <option v-for="s in fw.skills.filter(s => mode?.kind === 'add' || s.skill_id !== (mode as { skill: Skill }).skill.skill_id)" :key="s.skill_id" :value="s.skill_id">{{ s.name }}</option>
          </select>
        </label>
      </template>

      <label v-else-if="mode.kind === 'merge'" class="block space-y-1"><span class="block text-[11px] font-semibold text-slate-600">Merge into</span>
        <select v-model="form.into" required class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white" data-testid="skill-merge-into">
          <option value="" disabled>Choose a skill</option>
          <option v-for="s in fw.skills.filter(s => s.skill_id !== (mode as { skill: Skill }).skill.skill_id)" :key="s.skill_id" :value="s.skill_id">{{ s.name }}</option>
        </select>
        <span class="block text-xs text-slate-500">Tags and learners’ history move to the skill you choose.</span>
      </label>
      <p v-else class="text-sm text-slate-600">
        The skill leaves the framework and stops being taggable. Learners’ history is kept.
      </p>

      <label class="block space-y-1"><span class="block text-[11px] font-semibold text-slate-600">Why (optional{{ fw.can_approve ? '' : ', helps the approver' }})</span>
        <input v-model="form.reason" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm">
      </label>
      <div class="flex justify-end gap-2">
        <UButton color="neutral" variant="ghost" class="rounded-lg" @click="mode = null">
          Cancel
        </UButton>
        <UButton type="submit" :loading="busy" class="rounded-lg" data-testid="skill-submit">
          {{ fw.can_approve ? 'Save' : 'Send for approval' }}
        </UButton>
      </div>
    </form>

    <!-- Waiting for approval -->
    <section v-if="pending.length" class="bg-amber-50/60 rounded-2xl border border-amber-200 p-4 space-y-3" data-testid="pending-changes">
      <h2 class="text-sm font-semibold text-amber-900">
        Waiting for approval ({{ pending.length }})
      </h2>
      <ul class="space-y-3">
        <li v-for="c in pending" :key="c.change_id" class="bg-white rounded-xl border border-amber-100 p-3 space-y-2">
          <div class="flex flex-wrap items-start justify-between gap-2">
            <p class="text-sm text-slate-900">
              <span class="text-[10px] font-bold uppercase tracking-wide text-amber-800 mr-1">{{ KIND_LABEL[c.kind] }}</span>
              {{ describe(c) }}
            </p>
            <span class="text-xs text-slate-500">{{ c.is_mine ? 'You' : c.proposed_by }} · {{ day(c.proposed_at) }}</span>
          </div>
          <p v-if="c.reason" class="text-xs text-slate-600">
            “{{ c.reason }}”
          </p>
          <div v-if="fw?.can_approve" class="flex flex-wrap items-center gap-2">
            <input v-model="decisionNote[c.change_id]" maxlength="500" class="flex-1 min-w-48 px-3 py-1.5 rounded-lg border border-slate-200 text-xs" placeholder="Note (needed to reject)">
            <UButton size="xs" color="success" class="rounded-lg" :loading="busy" data-testid="approve-change" @click="decide(c, 'approve')">
              Approve
            </UButton>
            <UButton size="xs" color="error" variant="soft" class="rounded-lg" :disabled="(decisionNote[c.change_id] ?? '').trim().length < 3" @click="decide(c, 'reject')">
              Reject
            </UButton>
          </div>
          <UButton v-else-if="c.is_mine" size="xs" color="neutral" variant="ghost" class="rounded-lg" @click="withdraw(c)">
            Withdraw
          </UButton>
        </li>
      </ul>
    </section>

    <!-- The framework -->
    <div v-if="fw" class="grid gap-4 md:grid-cols-2">
      <section v-for="a in byArea" :key="a.value" class="bg-white rounded-2xl border border-slate-200 p-4 space-y-2" :data-testid="`area-${a.value}`">
        <h2 class="flex items-center justify-between">
          <span class="text-xs font-bold uppercase tracking-wide px-2 py-0.5 rounded-full border" :class="a.tone">{{ a.label }}</span>
          <span class="text-xs text-slate-400">{{ a.hint }}</span>
        </h2>
        <p v-if="!a.skills.length" class="text-xs text-slate-400">
          No skills yet.
        </p>
        <ul class="divide-y divide-slate-100">
          <li v-for="s in a.skills" :key="s.skill_id" class="py-2 space-y-0.5" data-testid="skill-row">
            <div class="flex items-start justify-between gap-2">
              <p class="text-sm font-semibold text-slate-900">
                {{ s.name }}
              </p>
              <span class="text-[11px] shrink-0" :class="s.activity_count ? 'text-slate-500' : 'text-amber-700'">
                {{ s.activity_count ? `${s.activity_count} activit${s.activity_count === 1 ? 'y' : 'ies'}` : 'No activities yet' }}
              </span>
            </div>
            <p v-if="s.builds_on_name" class="text-xs text-slate-500">
              Builds on {{ s.builds_on_name }}
            </p>
            <p v-if="s.description" class="text-xs text-slate-600">
              {{ s.description }}
            </p>
            <div v-if="fw.can_propose" class="flex gap-3 pt-1 text-xs font-semibold text-purple-700">
              <button type="button" @click="open({ kind: 'edit', skill: s })">
                Edit
              </button>
              <button v-if="fw.skills.length > 1" type="button" @click="open({ kind: 'merge', skill: s })">
                Merge
              </button>
              <button type="button" class="text-slate-500" @click="open({ kind: 'retire', skill: s })">
                Retire
              </button>
            </div>
          </li>
        </ul>
      </section>
    </div>
    <p v-if="fw && !fw.skills.length" class="text-sm text-slate-500">
      This program has no skills yet. Teachers build the framework from scratch: start with a few skills per area and grow it as you teach.
    </p>

    <section v-if="history.length" class="space-y-2">
      <button type="button" class="text-sm font-semibold text-slate-600" @click="showHistory = !showHistory">
        {{ showHistory ? 'Hide' : 'Show' }} recent decisions ({{ history.length }})
      </button>
      <ul v-if="showHistory" class="bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100">
        <li v-for="c in history" :key="c.change_id" class="p-3 text-sm flex flex-wrap justify-between gap-2">
          <span>
            <span
              class="text-[10px] font-bold uppercase tracking-wide mr-1"
              :class="c.status === 'applied' ? 'text-emerald-700' : c.status === 'rejected' ? 'text-rose-700' : 'text-slate-500'"
            >{{ c.status }}</span>
            {{ describe(c) }}
            <span v-if="c.decision_note" class="block text-xs text-slate-500">“{{ c.decision_note }}”</span>
          </span>
          <span class="text-xs text-slate-500">{{ c.proposed_by }} · {{ c.decided_by ? `${c.decided_by}, ` : '' }}{{ day(c.decided_at) }}</span>
        </li>
      </ul>
    </section>
  </div>
</template>
