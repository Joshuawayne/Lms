<script setup lang="ts">
import type { QuestionData } from '~/features/activities/blocks/types'

defineProps<{ data: QuestionData, revealAnswer?: boolean }>()
const answer = defineModel<string | undefined>('answer')
</script>

<template>
  <div class="space-y-2">
    <p class="text-sm font-semibold text-slate-900">{{ data.prompt }}</p>
    <div v-if="data.kind === 'single_choice'" class="space-y-1.5">
      <label v-for="o in data.options" :key="o.id" class="flex items-center gap-2 px-3 py-2 rounded-lg border text-sm cursor-pointer" :class="answer === o.id ? 'border-purple-400 bg-purple-50' : 'border-slate-200'">
        <input v-model="answer" type="radio" :value="o.id">
        <span>{{ o.text }}</span>
        <span v-if="revealAnswer && data.correct_option_id === o.id" class="ml-auto text-[10px] font-semibold text-emerald-700">answer</span>
      </label>
    </div>
    <textarea v-else v-model="answer" rows="2" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Your answer" />
    <p v-if="answer && data.feedback" class="text-xs text-slate-600 bg-slate-50 rounded-lg px-3 py-2">{{ data.feedback }}</p>
  </div>
</template>
