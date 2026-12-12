<!--
  Consistent page title row for administrator screens.

  Title + supporting sentence on the left; primary actions in the right slot.
-->
<script setup lang="ts">
defineProps<{
  title: string
  description?: string
}>()
</script>

<template>
  <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
    <div class="min-w-0 space-y-1.5">
      <h1 class="text-2xl sm:text-[1.75rem] font-heading font-bold text-slate-900 tracking-tight">
        {{ title }}
      </h1>
      <p v-if="description" class="text-sm text-slate-500 max-w-2xl leading-relaxed">
        {{ description }}
      </p>
    </div>
    <div
      v-if="$slots.actions"
      class="flex flex-wrap items-center gap-2 shrink-0"
    >
      <slot name="actions" />
    </div>
  </div>
</template>
