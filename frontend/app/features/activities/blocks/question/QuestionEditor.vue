<script setup lang="ts">
import type { QuestionData } from '~/features/activities/blocks/types'

const model = defineModel<QuestionData>({ required: true })
const LETTERS = 'abcdefgh'

function setKind(kind: QuestionData['kind']) {
  model.value.kind = kind
  if (kind === 'short_answer') {
    model.value.options = []
    delete model.value.correct_option_id
  } else if (model.value.options.length < 2) {
    model.value.options = [{ id: 'a', text: '' }, { id: 'b', text: '' }]
  }
}
function addOption() {
  const used = model.value.options.map(o => o.id)
  const id = [...LETTERS].find(l => !used.includes(l))
  if (id) model.value.options.push({ id, text: '' })
}
function removeOption(id: string) {
  model.value.options = model.value.options.filter(o => o.id !== id)
  if (model.value.correct_option_id === id) delete model.value.correct_option_id
}
</script>

<template>
  <div class="space-y-2">
    <textarea v-model="model.prompt" rows="2" maxlength="1000" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Question" />
    <div class="flex gap-1.5">
      <button v-for="k in (['single_choice', 'short_answer'] as const)" :key="k" type="button" class="px-2.5 py-1 rounded-lg border text-[11px] font-semibold" :class="model.kind === k ? 'bg-slate-800 text-white border-slate-800' : 'bg-white text-slate-600 border-slate-200'" @click="setKind(k)">
        {{ k === 'single_choice' ? 'Multiple choice' : 'Short answer' }}
      </button>
    </div>
    <template v-if="model.kind === 'single_choice'">
      <div v-for="o in model.options" :key="o.id" class="flex items-center gap-2">
        <input type="radio" :checked="model.correct_option_id === o.id" :aria-label="`Correct answer: ${o.text || o.id}`" @change="model.correct_option_id = o.id">
        <input v-model="o.text" maxlength="200" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" :placeholder="`Option ${o.id.toUpperCase()}`">
        <button type="button" class="p-1 text-slate-400 hover:text-rose-600" aria-label="Remove option" :disabled="model.options.length <= 2" @click="removeOption(o.id)"><UIcon name="i-lucide-x" class="w-4 h-4" /></button>
      </div>
      <div class="flex items-center justify-between">
        <button v-if="model.options.length < 8" type="button" class="text-xs font-semibold text-purple-700" @click="addOption">+ Option</button>
        <span class="text-[11px] text-slate-400">Tick the correct answer (optional) — used for feedback, never a score.</span>
      </div>
    </template>
    <input v-model="model.feedback" maxlength="300" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Feedback shown after answering (optional)">
  </div>
</template>
