<script setup lang="ts">
import type { InstructionData } from '~/features/activities/blocks/types'

defineProps<{ data: InstructionData }>()
</script>

<template>
  <p class="text-sm text-slate-800 whitespace-pre-line leading-relaxed">{{ data.text }}</p>
</template>
