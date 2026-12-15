<script setup lang="ts">
import type { ResourceData } from '~/features/activities/blocks/types'

defineProps<{ data: ResourceData }>()
</script>

<template>
  <a :href="data.url" target="_blank" rel="noopener noreferrer" class="flex items-start gap-2 p-3 rounded-lg border border-slate-200 hover:border-purple-300">
    <UIcon name="i-lucide-external-link" class="w-4 h-4 mt-0.5 text-purple-600 shrink-0" />
    <span>
      <span class="block text-sm font-semibold text-slate-900">{{ data.title }}</span>
      <span v-if="data.note" class="block text-xs text-slate-500">{{ data.note }}</span>
    </span>
  </a>
</template>
