<!--
  Consents — /parent/consents

  Every consent decision the parent has made, per child, with its history. Optional consents can
  be withdrawn or given at any time; withdrawing never affects the child's place. Consents needed
  for taking part are shown but changed with the school, so a child is never left without care
  arrangements by accident.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import { generateKey } from '~/stores/applicationDraft'
import { friendlyDay } from '~/features/people/composables/useChildOverview'

definePageMeta({ layout: 'parent', middleware: 'parent' })
useHead({ title: 'Consents — Jjenga Code' })

type History = components['schemas']['PortalConsentHistoryResponse']
type Consent = components['schemas']['GuardianConsentResponse']
type Family = components['schemas']['PortalFamilyContextResponse']
type DocList = components['schemas']['PublishedLegalDocumentListResponse']
type Doc = components['schemas']['PublishedLegalDocumentResponse']

const { $api } = useNuxtApp()
const history = ref<History | null>(null)
const family = ref<Family | null>(null)
const documents = ref<Doc[]>([])
const error = ref<string | null>(null)
const busy = ref<string | null>(null)
const rowError = ref<{ id: string, message: string } | null>(null)
const withdrawing = ref<string | null>(null)
const reason = ref('')

const childName = computed(() => {
  const map = new Map<string, string>()
  for (const l of family.value?.authorized_learners ?? []) map.set(l.id, l.preferred_name || l.first_name)
  return (id: string | null | undefined) => (id ? map.get(id) ?? 'Your child' : 'Family-wide')
})

// Latest decision per child and purpose.
const groups = computed(() => {
  const latest = new Map<string, Consent>()
  for (const c of history.value?.consents ?? []) {
    const key = `${c.learner_profile_id ?? ''}:${c.purpose_code}`
    const prev = latest.get(key)
    if (!prev || prev.decided_at < c.decided_at) latest.set(key, c)
  }
  const byChild = new Map<string, Consent[]>()
  for (const c of latest.values()) {
    const k = c.learner_profile_id ?? ''
    byChild.set(k, [...(byChild.get(k) ?? []), c])
  }
  return [...byChild.entries()].map(([learnerId, items]) => ({
    learnerId,
    name: childName.value(learnerId || null),
    items: items.sort((a, b) => a.purpose_title.localeCompare(b.purpose_title)),
  }))
})

const STATUS: Record<string, { label: string, cls: string }> = {
  granted: { label: 'Agreed', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  denied: { label: 'Not agreed', cls: 'bg-stone-100 text-stone-700 border-stone-200' },
  withdrawn: { label: 'Withdrawn', cls: 'bg-stone-100 text-stone-700 border-stone-200' },
}

async function load() {
  try {
    const [h, f, d] = await Promise.all([
      $api<History>('/api/v1/me/consents', { method: 'GET' }),
      $api<Family>('/api/v1/me/family', { method: 'GET' }),
      $api<DocList>('/api/v1/documents', { method: 'GET' }),
    ])
    history.value = h
    family.value = f
    documents.value = d.items
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'We could not load your consents.'
  }
}

function activeVersionFor(c: Consent): string | null {
  const doc = documents.value.find(d => d.slug === c.document_slug)
  return doc?.active_version.id ?? null
}

async function withdraw(c: Consent) {
  busy.value = c.id
  rowError.value = null
  try {
    await $api(`/api/v1/me/consents/${c.id}/withdraw`, {
      method: 'POST',
      body: { withdrawal_reason: reason.value.trim() || null },
    })
    withdrawing.value = null
    reason.value = ''
    await load()
  } catch (err: unknown) {
    rowError.value = { id: c.id, message: readApiProblem(err)?.detail ?? 'That did not work. Please try again.' }
  } finally {
    busy.value = null
  }
}

async function grant(c: Consent) {
  const version = activeVersionFor(c)
  if (!version || !c.learner_profile_id) {
    rowError.value = { id: c.id, message: 'Please ask the school to update this consent.' }
    return
  }
  busy.value = c.id
  rowError.value = null
  try {
    await $api('/api/v1/me/consents', {
      method: 'POST',
      body: {
        learner_profile_id: c.learner_profile_id,
        purpose_code: c.purpose_code,
        document_version_id: version,
        status: 'granted',
        idempotency_key: generateKey(),
      },
    })
    await load()
  } catch (err: unknown) {
    rowError.value = { id: c.id, message: readApiProblem(err)?.detail ?? 'That did not work. Please try again.' }
  } finally {
    busy.value = null
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-6">
    <section class="space-y-1">
      <h1 class="text-2xl font-bold text-slate-900">
        Consents
      </h1>
      <p class="text-sm text-slate-600 max-w-prose">
        You decide. Optional consents can be changed at any time and changing them never affects your
        child's place. Every change is recorded with the date.
      </p>
    </section>

    <UAlert v-if="error" color="error" variant="subtle" :description="error" />
    <div v-if="!history && !error" class="text-sm text-slate-500">
      Loading…
    </div>

    <section v-for="g in groups" :key="g.learnerId" class="space-y-2" data-testid="consent-group">
      <h2 class="text-sm font-semibold uppercase tracking-wide text-slate-500">
        {{ g.name }}
      </h2>
      <ul class="space-y-2">
        <li v-for="c in g.items" :key="c.id" class="rounded-2xl border border-stone-200 bg-white p-4 space-y-2" data-testid="consent-row">
          <div class="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p class="font-semibold text-slate-900">
                {{ c.purpose_title }}
              </p>
              <p class="text-xs text-slate-500">
                {{ c.document_slug }} v{{ c.version_number }} · decided {{ friendlyDay(c.decided_at) }}
              </p>
            </div>
            <span class="inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold border" :class="STATUS[c.status]?.cls">
              {{ STATUS[c.status]?.label ?? c.status }}
            </span>
          </div>

          <p v-if="c.is_mandatory" class="text-xs text-slate-500">
            Needed for your child to take part. To change it, please talk to the school.
          </p>
          <template v-else>
            <div v-if="withdrawing === c.id" class="space-y-2">
              <input v-model="reason" type="text" maxlength="500" placeholder="Reason (optional)" class="w-full rounded-xl border border-stone-300 px-3 py-2 text-sm">
              <div class="flex gap-2">
                <UButton size="sm" color="error" variant="soft" :loading="busy === c.id" @click="withdraw(c)">
                  Withdraw consent
                </UButton>
                <UButton size="sm" color="neutral" variant="ghost" @click="withdrawing = null">
                  Cancel
                </UButton>
              </div>
            </div>
            <div v-else class="flex gap-2">
              <UButton v-if="c.status === 'granted'" size="sm" color="neutral" variant="outline" @click="withdrawing = c.id">
                Withdraw
              </UButton>
              <UButton v-else size="sm" color="primary" variant="soft" :loading="busy === c.id" @click="grant(c)">
                Give consent
              </UButton>
            </div>
          </template>
          <p v-if="rowError?.id === c.id" class="text-xs text-rose-700">
            {{ rowError.message }}
          </p>
        </li>
      </ul>
    </section>

    <p v-if="history && !groups.length" class="rounded-2xl border border-dashed border-stone-300 bg-white p-5 text-sm text-slate-600">
      No consent decisions on file yet. Choices you made with an application appear here once the school has matched that application to your family.
    </p>

    <section v-if="history?.document_acceptances.length" class="space-y-2">
      <h2 class="text-sm font-semibold uppercase tracking-wide text-slate-500">
        Documents you accepted
      </h2>
      <ul class="divide-y divide-stone-200 rounded-2xl border border-stone-200 bg-white text-sm">
        <li v-for="a in history.document_acceptances" :key="a.id" class="px-4 py-3 flex justify-between gap-3">
          <span>{{ a.document_title }} v{{ a.version_number }}</span>
          <span class="text-xs text-slate-500">{{ friendlyDay(a.accepted_at) }}</span>
        </li>
      </ul>
    </section>
  </div>
</template>
