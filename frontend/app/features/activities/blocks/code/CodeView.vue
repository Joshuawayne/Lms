<script setup lang="ts">
import { ref } from 'vue'
import type { CodeData } from '~/features/activities/blocks/types'

defineProps<{ data: CodeData }>()
const shown = ref(0)
</script>

<template>
  <div class="space-y-2">
    <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{{ data.language }}</p>
    <pre v-if="data.starter" class="text-xs font-mono bg-slate-900 text-slate-100 rounded-lg p-3 overflow-x-auto">{{ data.starter }}</pre>
    <ul v-if="shown" class="space-y-1">
      <li v-for="(h, i) in data.hints.slice(0, shown)" :key="i" class="text-xs text-slate-700 bg-amber-50 border border-amber-100 rounded-lg px-3 py-1.5">Hint {{ i + 1 }}: {{ h }}</li>
    </ul>
    <button v-if="shown < data.hints.length" type="button" class="text-xs font-semibold text-amber-700" @click="shown += 1">
      {{ shown ? 'Another hint' : 'Show a hint' }}
    </button>
  </div>
</template>
