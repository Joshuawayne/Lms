<!--
  Program skill framework — /teacher/content/skills/:programId
  Teachers propose skills and changes; the program's lead teacher approves (see SkillFramework).
-->
<script setup lang="ts">
import { computed } from 'vue'
import SkillFramework from '~/features/skills/components/SkillFramework.vue'

definePageMeta({ layout: 'teacher', middleware: 'teacher' })
useHead({ title: 'Skill framework — Jjenga Code Teacher' })

const route = useRoute()
const programId = computed(() => String(route.params.programId))
</script>

<template>
  <div class="space-y-3">
    <NuxtLink to="/teacher/content/skills" class="text-xs font-semibold text-purple-700">← Skill frameworks</NuxtLink>
    <SkillFramework :key="programId" :program-id="programId" />
  </div>
</template>
