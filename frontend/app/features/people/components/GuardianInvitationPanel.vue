<!--
  Family portal invitation (admin, on the guardian page).

  A parent gets portal access by invitation once their relationship to a child is verified with
  record access. If the guardian's identity was not confirmed when the profile was made, the
  administrator records how it was checked here. The link is shown ONCE — copy it and send it to
  the parent (WhatsApp, SMS or email). Issuing a new link cancels the previous one.
-->
<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'

const props = defineProps<{ guardianId: string, version: string }>()

type Status = components['schemas']['InvitationStatusResponse']
type Issued = components['schemas']['IssuedInvitationResponse']

const { $api } = useNuxtApp()
const status = ref<Status | null>(null)
const issued = ref<Issued | null>(null)
const identityNote = ref('')
const validDays = ref(7)
const busy = ref(false)
const error = ref<string | null>(null)
const copied = ref(false)

const STATE: Record<Status['state'], string> = {
  none: 'Not invited yet',
  pending: 'Invitation sent — waiting for the parent',
  expired: 'Invitation expired',
  revoked: 'Invitation replaced',
  accepted: 'Parent has a portal account',
}

async function load() {
  try {
    status.value = await $api<Status>(`/api/v1/admin/guardians/${props.guardianId}/invitation`, { method: 'GET' })
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not load invitation status.'
  }
}

function fullLink(path: string) {
  return `${window.location.origin}${path}`
}

async function invite() {
  busy.value = true
  error.value = null
  copied.value = false
  try {
    issued.value = await $api<Issued>(`/api/v1/admin/guardians/${props.guardianId}/invitation`, {
      method: 'POST',
      body: { valid_days: validDays.value, identity_note: identityNote.value.trim() || null },
    })
    identityNote.value = ''
    await load()
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not create the invitation.'
  } finally {
    busy.value = false
  }
}

async function copy() {
  if (!issued.value) return
  await navigator.clipboard.writeText(fullLink(issued.value.invite_path))
  copied.value = true
}

onMounted(load)
watch(() => props.version, load)
</script>

<template>
  <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4" data-testid="invitation-panel">
    <div class="flex flex-wrap items-start justify-between gap-2">
      <div>
        <h2 class="text-base font-heading font-semibold text-slate-900">
          Family portal access
        </h2>
        <p class="text-xs text-slate-500">
          Parents see released and finished work only — never raw observations or drafts.
        </p>
      </div>
      <span v-if="status" class="inline-flex px-2 py-0.5 rounded-md text-[11px] font-semibold border" :class="status.state === 'accepted' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : status.state === 'pending' ? 'bg-sky-50 text-sky-700 border-sky-200' : 'bg-slate-50 text-slate-600 border-slate-200'">
        {{ STATE[status.state] }}
      </span>
    </div>

    <div v-if="issued" class="rounded-xl bg-amber-50 border border-amber-200 p-3 space-y-2 text-xs text-amber-950" data-testid="invite-link">
      <p v-if="issued.email_queued" class="font-semibold">
        Emailed to {{ issued.email }}. You can also share the link yourself (WhatsApp or SMS) — it is shown only once and works until {{ new Date(issued.expires_at).toLocaleDateString() }}.
      </p>
      <p v-else class="font-semibold">
        Send this link to {{ issued.email }}. It is shown only once and works until {{ new Date(issued.expires_at).toLocaleDateString() }}.
      </p>
      <p class="font-mono break-all bg-white rounded-lg border border-amber-200 p-2">
        {{ fullLink(issued.invite_path) }}
      </p>
      <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-copy" @click="copy">
        {{ copied ? 'Copied' : 'Copy link' }}
      </UButton>
    </div>

    <template v-if="status && status.state !== 'accepted'">
      <p v-if="!status.can_invite" class="text-xs text-slate-600">
        Verify this guardian's relationship to a child (with record access) below before inviting them.
      </p>
      <div v-else class="space-y-3">
        <label v-if="!status.identity_verified" class="block space-y-1 text-xs">
          <span class="font-semibold text-slate-700">How did you confirm this guardian's identity?</span>
          <input v-model="identityNote" type="text" maxlength="500" class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="e.g. National ID seen at the office on 12 Dec">
        </label>
        <div class="flex flex-wrap items-end gap-3">
          <label class="block space-y-1 text-xs">
            <span class="font-semibold text-slate-700">Link valid for</span>
            <select v-model.number="validDays" class="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm">
              <option :value="3">3 days</option>
              <option :value="7">7 days</option>
              <option :value="14">14 days</option>
            </select>
          </label>
          <UButton size="sm" color="primary" icon="i-lucide-mail-plus" :loading="busy" data-testid="create-invite" @click="invite">
            {{ status.state === 'none' ? 'Create invitation link' : 'Create a new link' }}
          </UButton>
        </div>
      </div>
    </template>
    <p v-if="error" class="text-xs text-rose-700">
      {{ error }}
    </p>
  </div>
</template>
