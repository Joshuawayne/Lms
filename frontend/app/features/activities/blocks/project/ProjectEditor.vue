<script setup lang="ts">
import { ref, watch } from 'vue'
import type { ProjectData } from '~/features/activities/blocks/types'

const model = defineModel<ProjectData>({ required: true })
const milestones = ref(model.value.milestones.join('\n'))
watch(milestones, (v) => {
  model.value.milestones = v.split('\n').map(m => m.trim()).filter(Boolean).slice(0, 12)
})
</script>

<template>
  <div class="space-y-2">
    <textarea v-model="model.brief" rows="3" maxlength="4000" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="The project brief" />
    <textarea v-model="milestones" rows="3" class="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm" placeholder="Milestones, one per line" />
    <label class="flex items-center gap-2 text-xs text-slate-700">
      <input v-model="model.group_work" type="checkbox" class="rounded border-slate-300"> Group work (each learner's contribution is still recorded)
    </label>
  </div>
</template>
