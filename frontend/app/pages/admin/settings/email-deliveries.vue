<!--
  Email delivery — /admin/settings/email-deliveries

  Every email the system has queued, with its delivery state as reported by the provider
  (delivered, bounced, complained). Bounced or complained addresses are suppressed automatically;
  a failed email can be sent again. Invitation links are never shown here.
-->
<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import type { components } from '~/api/generated/types'
import { readApiProblem } from '~/api/errors'
import AdminPageHeader from '~/components/admin/AdminPageHeader.vue'

definePageMeta({ layout: 'admin', middleware: 'admin' })
useHead({ title: 'Email delivery — Jjenga Code Admin' })

type Listing = components['schemas']['DeliveryListResponse']
type Row = components['schemas']['DeliveryResponse']

const { $api } = useNuxtApp()
const rows = ref<Row[]>([])
const filter = ref<string>('')
const error = ref<string | null>(null)
const busy = ref<string | null>(null)

const FILTERS = ['', 'pending', 'sent', 'delivered', 'failed', 'bounced', 'complained', 'suppressed', 'skipped', 'cancelled']
const EVENT_LABELS: Record<string, string> = {
  guardian_invitation: 'Family invitation',
  application_received: 'Application received',
  application_offered: 'Place offered',
  application_not_offered: 'Place not offered',
  records_open: 'Records open',
  live_class_started: 'Live class started',
}
const STATUS_STYLE: Record<string, string> = {
  delivered: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  sent: 'bg-sky-50 text-sky-700 border-sky-200',
  pending: 'bg-slate-50 text-slate-600 border-slate-200',
  sending: 'bg-slate-50 text-slate-600 border-slate-200',
  failed: 'bg-rose-50 text-rose-700 border-rose-200',
  bounced: 'bg-rose-50 text-rose-700 border-rose-200',
  complained: 'bg-amber-50 text-amber-800 border-amber-200',
}

async function load() {
  error.value = null
  try {
    rows.value = (await $api<Listing>('/api/v1/admin/email-deliveries', {
      method: 'GET',
      query: { limit: 100, ...(filter.value ? { status: filter.value } : {}) },
    })).items
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not load the delivery log.'
  }
}

async function retry(row: Row) {
  busy.value = row.id
  try {
    await $api(`/api/v1/admin/email-deliveries/${row.id}/retry`, { method: 'POST' })
    await load()
  } catch (err: unknown) {
    error.value = readApiProblem(err)?.detail ?? 'Could not queue it again.'
  } finally {
    busy.value = null
  }
}

function when(iso: string | null | undefined) {
  return iso ? new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—'
}

onMounted(load)
watch(filter, load)
</script>

<template>
  <div class="space-y-6">
    <AdminPageHeader title="Email delivery" description="Emails sent by the system and what the email provider reported back." />

    <div class="flex flex-wrap gap-2" role="group" aria-label="Filter by status">
      <button
        v-for="f in FILTERS"
        :key="f || 'all'"
        type="button"
        class="px-3 py-1 rounded-full text-xs font-semibold border"
        :class="filter === f ? 'bg-purple-600 text-white border-purple-600' : 'bg-white text-slate-600 border-slate-200 hover:text-slate-900'"
        @click="filter = f"
      >
        {{ f || 'All' }}
      </button>
    </div>

    <div v-if="error" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm">
      {{ error }}
    </div>

    <div class="bg-white rounded-2xl border border-slate-200 overflow-x-auto">
      <table class="w-full text-sm" data-testid="delivery-log">
        <thead class="bg-slate-50 text-xs text-slate-500 text-left">
          <tr>
            <th class="px-4 py-2.5 font-semibold">Message</th>
            <th class="px-4 py-2.5 font-semibold">To</th>
            <th class="px-4 py-2.5 font-semibold">Status</th>
            <th class="px-4 py-2.5 font-semibold">Queued</th>
            <th class="px-4 py-2.5 font-semibold">Delivered</th>
            <th class="px-4 py-2.5" />
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100">
          <tr v-for="r in rows" :key="r.id">
            <td class="px-4 py-2.5 font-medium text-slate-900">
              {{ EVENT_LABELS[r.event_type] ?? r.event_type }}
            </td>
            <td class="px-4 py-2.5 text-slate-600">
              {{ r.recipient_email }}
              <span v-if="r.suppressed" class="ml-1 text-[11px] font-semibold text-rose-600">suppressed</span>
            </td>
            <td class="px-4 py-2.5">
              <span class="inline-flex px-2 py-0.5 rounded-md border text-[11px] font-semibold" :class="STATUS_STYLE[r.email_status] ?? 'bg-slate-50 text-slate-600 border-slate-200'">
                {{ r.email_status }}
              </span>
              <span v-if="r.email_attempts > 1" class="ml-1 text-[11px] text-slate-400">{{ r.email_attempts }} tries</span>
              <p v-if="r.last_error" class="text-[11px] text-rose-600 mt-0.5">
                {{ r.last_error }}
              </p>
            </td>
            <td class="px-4 py-2.5 text-slate-500 whitespace-nowrap">
              {{ when(r.created_at) }}
            </td>
            <td class="px-4 py-2.5 text-slate-500 whitespace-nowrap">
              {{ when(r.delivered_at) }}
            </td>
            <td class="px-4 py-2.5 text-right">
              <UButton
                v-if="r.email_status === 'failed' && r.event_type !== 'guardian_invitation'"
                size="xs"
                color="neutral"
                variant="outline"
                :loading="busy === r.id"
                @click="retry(r)"
              >
                Send again
              </UButton>
            </td>
          </tr>
          <tr v-if="!rows.length">
            <td colspan="6" class="px-4 py-8 text-center text-slate-400 text-xs">
              No emails{{ filter ? ` with status “${filter}”` : '' }}.
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
