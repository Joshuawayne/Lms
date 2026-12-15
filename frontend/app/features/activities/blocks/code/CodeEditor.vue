<script setup lang="ts">
import { ref, watch } from 'vue'
import type { CodeData } from '~/features/activities/blocks/types'

const model = defineModel<CodeData>({ required: true })
const LANGUAGES = ['scratch', 'blockly', 'python', 'arduino', 'html', 'javascript', 'other']
const hints = ref(model.value.hints.join('\n'))
watch(hints, (v) => {
  model.value.hints = v.split('\n').map(h => h.trim()).filter(Boolean).slice(0, 12)
})
</script>

<template>
  <div class="space-y-2">
    <select v-model="model.language" class="px-2 py-2 rounded-lg border border-slate-200 text-sm bg-white" aria-label="Language">
      <option v-for="l in LANGUAGES" :key="l" :value="l">{{ l }}</option>
    </select>
    <textarea v-model="model.starter" rows="6" maxlength="20000" spellcheck="false" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-xs font-mono bg-slate-50" placeholder="Starter code (optional) — never run by the system" />
    <textarea v-model="hints" rows="2" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Hints, one per line — revealed one at a time" />
  </div>
</template>
