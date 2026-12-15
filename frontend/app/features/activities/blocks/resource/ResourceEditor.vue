<script setup lang="ts">
import type { ResourceData } from '~/features/activities/blocks/types'

const model = defineModel<ResourceData>({ required: true })
</script>

<template>
  <div class="grid sm:grid-cols-2 gap-2">
    <input v-model="model.title" maxlength="120" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Title, e.g. Arduino pin guide">
    <input v-model="model.url" maxlength="500" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="https://…">
    <input v-model="model.note" maxlength="300" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm sm:col-span-2" placeholder="Why it helps (optional)">
  </div>
</template>
