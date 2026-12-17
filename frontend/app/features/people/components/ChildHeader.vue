<!--
  Child page header for the family portal: the child's name, a back link and the section tabs
  (Overview, Projects, Portfolio, Goals, Attendance, Reports). Tabs scroll sideways on phones.
-->
<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ learnerId: string, name: string | null }>()

const tabs = computed(() => {
  const base = `/parent/children/${props.learnerId}`
  return [
    { to: base, label: 'Overview', exact: true },
    { to: `${base}/projects`, label: 'Projects' },
    { to: `${base}/portfolio`, label: 'Portfolio' },
    { to: `${base}/goals`, label: 'Goals' },
    { to: `${base}/attendance`, label: 'Attendance' },
    { to: `${base}/reports`, label: 'Reports' },
    { to: `${base}/sign-in`, label: 'Sign-in' },
  ]
})
</script>

<template>
  <div class="space-y-3">
    <NuxtLink to="/parent" class="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800">
      <UIcon name="i-lucide-arrow-left" class="size-4" /> My family
    </NuxtLink>
    <h1 class="text-2xl font-bold text-slate-900">
      {{ name ?? 'Your child' }}
    </h1>
    <nav class="flex gap-2 overflow-x-auto pb-1" aria-label="Child sections" data-testid="child-tabs">
      <NuxtLink
        v-for="t in tabs"
        :key="t.to"
        :to="t.to"
        class="px-3 py-1.5 rounded-full text-sm font-semibold whitespace-nowrap border border-stone-200 bg-white text-slate-600 hover:text-slate-900"
        :exact-active-class="t.exact ? '!bg-emerald-600 !text-white !border-emerald-600' : undefined"
        :active-class="t.exact ? undefined : '!bg-emerald-600 !text-white !border-emerald-600'"
      >
        {{ t.label }}
      </NuxtLink>
    </nav>
  </div>
</template>
