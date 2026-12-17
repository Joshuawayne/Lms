<!--
  Conversation starters for home, drawn from the child's actual work. They ask about effort and
  strategy ("how did you figure that out?") rather than marks — the kind of interest from a parent
  that helps children keep going when something is hard.
-->
<script setup lang="ts">
defineProps<{ prompts: string[], firstName: string }>()
</script>

<template>
  <section class="rounded-2xl border border-amber-200 bg-amber-50 p-4 sm:p-5 space-y-3" data-testid="conversation-starters">
    <div class="flex items-center gap-2">
      <UIcon name="i-lucide-messages-square" class="size-5 text-amber-700" />
      <h2 class="font-semibold text-amber-950">
        Talk with {{ firstName }} this week
      </h2>
    </div>
    <ul class="space-y-2">
      <li v-for="(p, i) in prompts" :key="i" class="flex gap-2 text-sm text-amber-950 leading-relaxed">
        <span class="mt-1.5 size-1.5 rounded-full bg-amber-500 shrink-0" aria-hidden="true" />
        <span>{{ p }}</span>
      </li>
    </ul>
    <p class="text-xs text-amber-800">
      Notice the effort and the thinking, not only the result. Questions work better than quizzes.
    </p>
  </section>
</template>
