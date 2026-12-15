<script setup lang="ts">
import type { ReflectionData } from '~/features/activities/blocks/types'

defineProps<{ data: ReflectionData }>()
</script>

<template>
  <div class="space-y-2">
    <div v-for="(p, i) in data.prompts" :key="i" class="space-y-1">
      <p class="text-sm font-semibold text-slate-800">{{ p }}</p>
      <div class="h-10 rounded-lg border border-dashed border-slate-300" />
    </div>
  </div>
</template>
