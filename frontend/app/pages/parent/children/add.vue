<!--
  Add a child — /parent/children/add

  A signed-in parent applies for another child. Their own details come from their verified
  guardian profile; they give the child's name and age, choose a program, read and accept the
  required documents, and decide each optional consent themselves (nothing is pre-ticked).

  The application goes into the school's normal admissions review. The school then confirms the
  parent's relationship to this child before any of the child's records open here.
-->
<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import { generateKey } from '~/stores/applicationDraft'
import { useApplicationAvailability } from '~/features/programs/composables/useApplicationAvailability'

definePageMeta({ layout: 'parent', middleware: 'parent' })
useHead({ title: 'Add a child — Jjenga Code' })

type Family = components['schemas']['PortalFamilyContextResponse']
type ProgramList = components['schemas']['ProgramListResponse']
type Program = components['schemas']['ProgramSummaryResponse']
type DocList = components['schemas']['PublishedLegalDocumentListResponse']
type Doc = components['schemas']['PublishedLegalDocumentResponse']
type Relationship = components['schemas']['GuardianRelationship']
type Receipt = components['schemas']['ApplicationReceiptResponse']

const { $api } = useNuxtApp()

const family = ref<Family | null>(null)
const programs = ref<Program[]>([])
const documents = ref<Doc[]>([])
const loadError = ref<string | null>(null)

const form = reactive({
  programSlug: '',
  learnerName: '',
  learnerAge: null as number | null,
  relationship: 'parent' as Relationship,
  notes: '',
  declaration: false,
})
const accepted = reactive<Record<string, boolean>>({})
const decisions = reactive<Record<string, 'granted' | 'denied' | undefined>>({})
const openDoc = ref<string | null>(null)
const submitting = ref(false)
const submitError = ref<string | null>(null)
const receipt = ref<Receipt | null>(null)
let idempotencyKey = generateKey()

const RELATIONSHIPS: { value: Relationship, label: string }[] = [
  { value: 'parent', label: 'Parent' },
  { value: 'guardian', label: 'Guardian' },
  { value: 'grandparent', label: 'Grandparent' },
  { value: 'sibling', label: 'Older sibling' },
  { value: 'other', label: 'Other relative or carer' },
]

const guardian = computed(() => family.value?.guardian_profile ?? null)
const openPrograms = computed(() => programs.value.filter(p => useApplicationAvailability(p).canApply))
const selectedProgram = computed(() => openPrograms.value.find(p => p.slug === form.programSlug) ?? null)
const purposes = computed(() =>
  documents.value.flatMap(d => d.consent_purposes.filter(p => p.is_active).map(p => ({ doc: d, purpose: p }))),
)

const missing = computed(() => {
  const out: string[] = []
  if (!selectedProgram.value) out.push('Choose a program.')
  if (form.learnerName.trim().length < 2) out.push('Enter the child\'s full name.')
  if (!form.learnerAge || form.learnerAge < 1) out.push('Enter the child\'s age.')
  const p = selectedProgram.value
  if (p && form.learnerAge) {
    if (p.min_age_years && form.learnerAge < p.min_age_years) out.push(`This program is for ages ${p.min_age_years} and up.`)
    if (p.max_age_years && form.learnerAge > p.max_age_years) out.push(`This program is for ages up to ${p.max_age_years}.`)
  }
  for (const d of documents.value) {
    if (d.is_required && !accepted[d.id]) out.push(`Read and accept “${d.title}”.`)
  }
  for (const { purpose } of purposes.value) {
    const choice = decisions[purpose.id]
    if (!choice) out.push(`Choose yes or no for “${purpose.title}”.`)
    else if (purpose.is_mandatory && choice !== 'granted') out.push(`“${purpose.title}” is needed for your child to take part.`)
  }
  if (!form.declaration) out.push('Confirm the declaration.')
  return out
})

onMounted(async () => {
  try {
    const [fam, progs, docs] = await Promise.all([
      $api<Family>('/api/v1/me/family', { method: 'GET' }),
      $api<ProgramList>('/api/v1/programs', { method: 'GET', query: { page_size: 50 } }),
      $api<DocList>('/api/v1/documents', { method: 'GET' }),
    ])
    family.value = fam
    programs.value = progs.items
    documents.value = docs.items
    const first = openPrograms.value[0]
    if (openPrograms.value.length === 1 && first) form.programSlug = first.slug
  } catch (err: unknown) {
    loadError.value = readApiProblem(err)?.detail ?? 'We could not load this form. Please try again.'
  }
})

async function submit() {
  if (missing.value.length || !guardian.value || !selectedProgram.value) return
  submitting.value = true
  submitError.value = null
  try {
    receipt.value = await $api<Receipt>(`/api/v1/programs/${selectedProgram.value.slug}/applications`, {
      method: 'POST',
      body: {
        idempotency_key: idempotencyKey,
        guardian_name: guardian.value.full_name,
        guardian_email: guardian.value.email,
        guardian_phone: guardian.value.phone || null,
        guardian_relationship: form.relationship,
        learner_name: form.learnerName.trim(),
        learner_age_years: form.learnerAge,
        notes: form.notes.trim() || null,
        declaration_accepted: true,
        declaration_version: 1,
        document_acceptances: documents.value
          .filter(d => accepted[d.id])
          .map(d => ({ document_version_id: d.active_version.id, document_slug: d.slug, acceptance_context: { source: 'parent_portal' } })),
        consent_decisions: purposes.value.map(({ doc, purpose }) => ({
          purpose_code: purpose.code,
          document_version_id: doc.active_version.id,
          status: decisions[purpose.id],
          audit_metadata: { source: 'parent_portal' },
        })),
      },
    })
  } catch (err: unknown) {
    const problem = readApiProblem(err)
    if (problem?.status === 409) {
      idempotencyKey = generateKey()
      submitError.value = 'This looks like a different application with the same key. Please submit again.'
    } else {
      submitError.value = problem?.detail ?? 'Something went wrong. You can safely try again.'
    }
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="space-y-6">
    <NuxtLink to="/parent" class="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800">
      <UIcon name="i-lucide-arrow-left" class="size-4" /> My family
    </NuxtLink>

    <div v-if="receipt" class="rounded-2xl border border-emerald-200 bg-emerald-50 p-5 space-y-2" data-testid="add-child-receipt">
      <h1 class="text-xl font-bold text-emerald-950">
        Application sent for {{ form.learnerName }}
      </h1>
      <p class="text-sm text-emerald-900">
        Reference <span class="font-mono font-semibold">{{ receipt.reference }}</span>. The school will review it,
        then confirm your relationship to {{ form.learnerName.split(' ')[0] }} before their records open to you.
        You can follow each step on your family page.
      </p>
      <UButton to="/parent" color="primary" class="rounded-full">
        Back to my family
      </UButton>
    </div>

    <template v-else>
      <section class="space-y-1">
        <h1 class="text-2xl font-bold text-slate-900">
          Add a child
        </h1>
        <p class="text-sm text-slate-600 max-w-prose">
          You decide what your child takes part in. Nothing below is chosen for you, and you can
          change optional consents later on the Consents page.
        </p>
      </section>

      <UAlert v-if="loadError" color="error" variant="subtle" :description="loadError" />

      <form v-if="family && !loadError" class="space-y-6" novalidate @submit.prevent="submit">
        <section class="rounded-2xl border border-stone-200 bg-white p-4 space-y-1 text-sm">
          <p class="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Your details
          </p>
          <p class="font-semibold text-slate-900">
            {{ guardian?.full_name }}
          </p>
          <p class="text-slate-600">
            {{ guardian?.email }}<template v-if="guardian?.phone">
              · {{ guardian.phone }}
            </template>
          </p>
        </section>

        <section class="rounded-2xl border border-stone-200 bg-white p-4 space-y-4">
          <p class="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Your child
          </p>
          <label class="block space-y-1">
            <span class="text-sm font-semibold text-slate-800">Program</span>
            <select v-model="form.programSlug" class="w-full rounded-xl border border-stone-300 bg-white px-3 py-2 text-sm" data-testid="program-select">
              <option value="" disabled>
                Choose a program
              </option>
              <option v-for="p in openPrograms" :key="p.id" :value="p.slug">
                {{ p.title }}<template v-if="p.min_age_years || p.max_age_years">
                  (ages {{ p.min_age_years ?? '' }}–{{ p.max_age_years ?? '' }})
                </template>
              </option>
            </select>
            <span v-if="!openPrograms.length" class="text-xs text-slate-500">No program is taking applications right now.</span>
          </label>
          <div class="grid gap-4 sm:grid-cols-[1fr_8rem]">
            <label class="block space-y-1">
              <span class="text-sm font-semibold text-slate-800">Child's full name</span>
              <input v-model="form.learnerName" type="text" maxlength="200" autocomplete="off" class="w-full rounded-xl border border-stone-300 px-3 py-2 text-sm" data-testid="learner-name">
            </label>
            <label class="block space-y-1">
              <span class="text-sm font-semibold text-slate-800">Age</span>
              <input v-model.number="form.learnerAge" type="number" min="1" max="99" class="w-full rounded-xl border border-stone-300 px-3 py-2 text-sm" data-testid="learner-age">
            </label>
          </div>
          <label class="block space-y-1">
            <span class="text-sm font-semibold text-slate-800">You are the child's</span>
            <select v-model="form.relationship" class="w-full rounded-xl border border-stone-300 bg-white px-3 py-2 text-sm">
              <option v-for="r in RELATIONSHIPS" :key="r.value" :value="r.value">{{ r.label }}</option>
            </select>
          </label>
          <label class="block space-y-1">
            <span class="text-sm font-semibold text-slate-800">Anything the teacher should know? <span class="font-normal text-slate-500">(optional)</span></span>
            <textarea v-model="form.notes" rows="3" maxlength="1000" class="w-full rounded-xl border border-stone-300 px-3 py-2 text-sm" placeholder="Interests, how they learn best, support they may need" />
          </label>
        </section>

        <section v-if="documents.length" class="rounded-2xl border border-stone-200 bg-white p-4 space-y-4">
          <p class="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Documents and consent
          </p>
          <div v-for="d in documents" :key="d.id" class="space-y-3 border-b border-stone-100 pb-4 last:border-0 last:pb-0">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <p class="font-semibold text-slate-900">
                {{ d.title }} <span class="text-xs font-normal text-slate-500">v{{ d.active_version.version_number }}</span>
              </p>
              <button type="button" class="text-sm font-semibold text-emerald-700 hover:underline" @click="openDoc = openDoc === d.id ? null : d.id">
                {{ openDoc === d.id ? 'Hide' : 'Read it' }}
              </button>
            </div>
            <div v-if="openDoc === d.id" class="max-h-64 overflow-y-auto rounded-xl bg-stone-50 border border-stone-200 p-3 text-sm text-slate-700 whitespace-pre-line">
              {{ d.active_version.content_text }}
            </div>
            <label v-if="d.is_required" class="flex items-start gap-2 text-sm text-slate-800">
              <input v-model="accepted[d.id]" type="checkbox" class="mt-1">
              <span>I have read and accept the {{ d.title }}.</span>
            </label>
            <label v-else class="flex items-start gap-2 text-sm text-slate-800">
              <input v-model="accepted[d.id]" type="checkbox" class="mt-1">
              <span>I have read the {{ d.title }}.</span>
            </label>
            <fieldset
              v-for="p in d.consent_purposes.filter(x => x.is_active)"
              :key="p.id"
              class="rounded-xl border border-stone-200 p-3 space-y-2"
              data-testid="consent-purpose"
            >
              <legend class="px-1 text-sm font-semibold text-slate-900">
                {{ p.title }}<span v-if="p.is_mandatory" class="ml-1 text-xs font-normal text-slate-500">(needed to take part)</span>
              </legend>
              <p class="text-sm text-slate-600">
                {{ p.description }}
              </p>
              <div class="flex gap-4 text-sm">
                <label class="inline-flex items-center gap-1.5">
                  <input v-model="decisions[p.id]" type="radio" :name="`consent-${p.id}`" value="granted"> Yes, I agree
                </label>
                <label class="inline-flex items-center gap-1.5">
                  <input v-model="decisions[p.id]" type="radio" :name="`consent-${p.id}`" value="denied"> No
                </label>
              </div>
            </fieldset>
          </div>
        </section>

        <label class="flex items-start gap-2 rounded-2xl border border-stone-200 bg-white p-4 text-sm text-slate-800">
          <input v-model="form.declaration" type="checkbox" class="mt-1" data-testid="declaration">
          <span>I confirm the information is accurate and that I have the authority to apply for this child. I understand the
            school will confirm my relationship to the child before their records open to me.</span>
        </label>

        <UAlert v-if="submitError" color="error" variant="subtle" :description="submitError" />
        <ul v-if="missing.length" class="text-xs text-slate-500 space-y-0.5" aria-live="polite">
          <li v-for="m in missing.slice(0, 4)" :key="m">
            • {{ m }}
          </li>
        </ul>
        <UButton type="submit" color="primary" size="lg" class="rounded-full" :loading="submitting" :disabled="missing.length > 0" data-testid="add-child-submit">
          Send application
        </UButton>
      </form>
    </template>
  </div>
</template>
