<!--
  ReportStatusBadge — draft / submitted / returned / released, with plain wording.
-->
<script setup lang="ts">
const props = defineProps<{ status: 'draft' | 'submitted' | 'returned' | 'released' }>()
const LABELS = { draft: 'Draft', submitted: 'Waiting for review', returned: 'Returned to teacher', released: 'Released' }
const STYLES = {
  draft: 'bg-slate-100 text-slate-700',
  submitted: 'bg-sky-100 text-sky-800',
  returned: 'bg-amber-100 text-amber-800',
  released: 'bg-emerald-100 text-emerald-800',
}
</script>

<template>
  <span class="px-1.5 py-0.5 rounded text-[10px] font-semibold whitespace-nowrap" :class="STYLES[props.status]">{{ LABELS[props.status] }}</span>
</template>
