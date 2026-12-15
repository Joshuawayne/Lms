<script setup lang="ts">
import type { DecisionData } from '~/features/activities/blocks/types'

const model = defineModel<DecisionData>({ required: true })
defineProps<{ targets: { id: string, label: string }[] }>()
const LETTERS = 'abcdef'

function add() {
  const used = model.value.choices.map(c => c.id)
  const id = [...LETTERS].find(l => !used.includes(l))
  if (id) model.value.choices.push({ id, label: '', goto: 'end' })
}
</script>

<template>
  <div class="space-y-2">
    <textarea v-model="model.prompt" rows="2" maxlength="1000" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="The decision learners make" />
    <div v-for="(c, i) in model.choices" :key="c.id" class="flex flex-col sm:flex-row gap-2">
      <input v-model="c.label" maxlength="200" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" :placeholder="`Choice ${i + 1}`">
      <select v-model="c.goto" class="sm:w-56 px-2 py-2 rounded-lg border border-slate-200 text-sm bg-white" aria-label="Goes to">
        <option value="end">→ Finish the activity</option>
        <option v-for="t in targets" :key="t.id" :value="t.id">→ {{ t.label }}</option>
      </select>
      <button type="button" class="p-1 text-slate-400 hover:text-rose-600 self-center" aria-label="Remove choice" :disabled="model.choices.length <= 2" @click="model.choices.splice(i, 1)"><UIcon name="i-lucide-x" class="w-4 h-4" /></button>
    </div>
    <button v-if="model.choices.length < 6" type="button" class="text-xs font-semibold text-purple-700" @click="add">+ Choice</button>
  </div>
</template>
