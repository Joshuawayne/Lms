<script setup lang="ts">
import type { InstructionData } from '~/features/activities/blocks/types'

const model = defineModel<InstructionData>({ required: true })
</script>

<template>
  <textarea v-model="model.text" rows="3" maxlength="4000" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="What should learners know or do?" />
</template>
