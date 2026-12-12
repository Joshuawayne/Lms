<!--
  Quiet reminder of Jjenga Code's growth model for administrators.

  The product secret is not gamification: keep competency evidence, process
  observations, and admin records separate; favour agency and iteration over
  ranking; keep enrolment and assessment decisions human-owned.
-->
<script setup lang="ts">
const principles = [
  {
    icon: 'i-lucide-compass',
    title: 'Agency over ranking',
    body: 'Admissions and coaching compare a learner to their own path — not peer leaderboards or character scores.',
  },
  {
    icon: 'i-lucide-layers',
    title: 'Separate evidence domains',
    body: 'Keep project work, competency evidence, and values observations distinct. Never collapse them into one aptitude rating.',
  },
  {
    icon: 'i-lucide-hand-heart',
    title: 'Human decisions stay human',
    body: 'Tools may assist review; placement, authority verification, and published progress always require an accountable person.',
  },
  {
    icon: 'i-lucide-refresh-cw',
    title: 'Normalize iteration',
    body: 'Debugging and revision are part of building. Missing or interrupted work is not proof of low ability.',
  },
]
</script>

<template>
  <section
    class="rounded-2xl border border-purple-200/70 bg-gradient-to-br from-purple-50/90 via-white to-slate-50 p-5 sm:p-6 shadow-xs"
    aria-labelledby="admin-growth-heading"
  >
    <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3 mb-5">
      <div class="space-y-1">
        <p class="text-[11px] font-bold uppercase tracking-wider text-purple-700">
          Growth model
        </p>
        <h2 id="admin-growth-heading" class="text-base font-heading font-semibold text-slate-900">
          How Jjenga Code reviews families and progress
        </h2>
        <p class="text-xs text-slate-600 max-w-xl leading-relaxed">
          Use this portal to protect verified relationships and honest evidence —
          curiosity, practice, and next steps — not fabricated urgency or guaranteed outcomes.
        </p>
      </div>
      <NuxtLink
        to="/admin/applications"
        class="inline-flex items-center gap-1.5 text-xs font-semibold text-purple-700 hover:text-purple-800 shrink-0"
      >
        Review with care
        <UIcon name="i-lucide-arrow-right" class="w-3.5 h-3.5" />
      </NuxtLink>
    </div>

    <ul class="grid grid-cols-1 sm:grid-cols-2 gap-3">
      <li
        v-for="item in principles"
        :key="item.title"
        class="flex gap-3 rounded-xl bg-white/80 border border-slate-200/80 p-3.5"
      >
        <div class="w-9 h-9 rounded-lg bg-purple-100 text-purple-700 flex items-center justify-center shrink-0">
          <UIcon :name="item.icon" class="w-4 h-4" />
        </div>
        <div class="min-w-0 space-y-0.5">
          <p class="text-xs font-semibold text-slate-900">{{ item.title }}</p>
          <p class="text-[11px] text-slate-600 leading-relaxed">{{ item.body }}</p>
        </div>
      </li>
    </ul>
  </section>
</template>
