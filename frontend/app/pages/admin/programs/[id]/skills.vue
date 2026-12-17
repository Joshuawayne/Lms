<!--
  Admin program skills — /admin/programs/:id/skills
  The same framework editor teachers use; an administrator's changes and decisions apply at once.
-->
<script setup lang="ts">
import { computed } from 'vue'
import SkillFramework from '~/features/skills/components/SkillFramework.vue'

definePageMeta({ layout: 'admin', middleware: 'admin' })
useHead({ title: 'Program skills — Jjenga Code Admin' })

const route = useRoute()
const programId = computed(() => String(route.params.id))
</script>

<template>
  <div class="space-y-3">
    <div class="flex flex-wrap gap-4 text-sm font-semibold">
      <NuxtLink :to="`/admin/programs/${programId}/classes`" class="text-slate-500 hover:text-slate-900">Classes</NuxtLink>
      <span class="text-slate-900 border-b-2 border-purple-600">Skills</span>
      <NuxtLink :to="`/admin/programs/${programId}/meeting`" class="text-slate-500 hover:text-slate-900">Meeting view</NuxtLink>
    </div>
    <SkillFramework :key="programId" :program-id="programId" />
  </div>
</template>
