<script setup lang="ts">
import type { VideoData } from '~/features/activities/blocks/types'

defineProps<{ data: VideoData }>()
function clock(s: number) {
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}
</script>

<template>
  <div class="space-y-2">
    <a :href="data.url" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-2 text-sm font-semibold text-purple-700">
      <UIcon name="i-lucide-play-circle" class="w-5 h-5" /> Watch the video
    </a>
    <ol v-if="data.prompts.length" class="space-y-1">
      <li v-for="(p, i) in data.prompts" :key="i" class="text-sm text-slate-700"><span class="font-mono text-xs text-slate-500 mr-2">{{ clock(p.at_seconds) }}</span>{{ p.prompt }}</li>
    </ol>
  </div>
</template>
