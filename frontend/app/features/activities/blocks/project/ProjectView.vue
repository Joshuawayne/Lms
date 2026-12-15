<script setup lang="ts">
import type { ProjectData } from '~/features/activities/blocks/types'

defineProps<{ data: ProjectData }>()
</script>

<template>
  <div class="space-y-2">
    <p class="text-sm text-slate-800 whitespace-pre-line">{{ data.brief }}</p>
    <ol v-if="data.milestones.length" class="space-y-1">
      <li v-for="(m, i) in data.milestones" :key="i" class="flex items-start gap-2 text-sm text-slate-700">
        <span class="w-5 h-5 shrink-0 rounded-full bg-purple-100 text-purple-800 text-[11px] font-semibold flex items-center justify-center">{{ i + 1 }}</span>{{ m }}
      </li>
    </ol>
    <p v-if="data.group_work" class="text-[11px] text-slate-500">Group project — be ready to explain your own part.</p>
  </div>
</template>
