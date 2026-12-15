<script setup lang="ts">
import type { VideoData } from '~/features/activities/blocks/types'

const model = defineModel<VideoData>({ required: true })

function toClock(s: number) {
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}
function fromClock(v: string): number {
  const [m, s] = v.split(':').map(n => Number.parseInt(n, 10))
  return Math.max(0, (Number.isFinite(m) ? m! : 0) * 60 + (Number.isFinite(s) ? s! : 0))
}
</script>

<template>
  <div class="space-y-2">
    <input v-model="model.url" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Video link (https://…)">
    <div v-for="(p, i) in model.prompts" :key="i" class="flex items-center gap-2">
      <input :value="toClock(p.at_seconds)" class="w-20 px-2 py-2 rounded-lg border border-slate-200 text-sm" aria-label="Time (m:ss)" @change="p.at_seconds = fromClock(($event.target as HTMLInputElement).value)">
      <input v-model="p.prompt" maxlength="300" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Question or reflection prompt at this time">
      <button type="button" class="p-1 text-slate-400 hover:text-rose-600" aria-label="Remove prompt" @click="model.prompts.splice(i, 1)"><UIcon name="i-lucide-x" class="w-4 h-4" /></button>
    </div>
    <button v-if="model.prompts.length < 12" type="button" class="text-xs font-semibold text-purple-700" @click="model.prompts.push({ at_seconds: 0, prompt: '' })">+ Timed prompt</button>
  </div>
</template>
