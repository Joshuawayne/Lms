<script setup lang="ts">
import type { DecisionData } from '~/features/activities/blocks/types'

defineProps<{ data: DecisionData }>()
const emit = defineEmits<{ choose: [goto: string] }>()
</script>

<template>
  <div class="space-y-2">
    <p class="text-sm font-semibold text-slate-900">{{ data.prompt }}</p>
    <div class="flex flex-wrap gap-2">
      <button v-for="c in data.choices" :key="c.id" type="button" class="px-3 py-2 rounded-lg border border-purple-200 bg-white text-sm font-semibold text-purple-800 hover:bg-purple-50" @click="emit('choose', c.goto)">
        {{ c.label }}
      </button>
    </div>
  </div>
</template>
