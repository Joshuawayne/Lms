<script setup lang="ts">
import { ref, watch } from 'vue'
import type { ReflectionData } from '~/features/activities/blocks/types'

const model = defineModel<ReflectionData>({ required: true })
const text = ref(model.value.prompts.join('\n'))
watch(text, (v) => {
  model.value.prompts = v.split('\n').map(p => p.trim()).filter(Boolean).slice(0, 12)
})
</script>

<template>
  <textarea v-model="text" rows="3" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Reflection prompts, one per line (What worked? What surprised you? What would you change?)" />
</template>
