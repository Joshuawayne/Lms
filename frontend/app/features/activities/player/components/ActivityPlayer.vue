<!--
  ActivityPlayer — plays an activity the way learners will see it: one block after another,
  decisions jump to their chosen block (or finish), questions can be answered and show their
  feedback. In preview the correct answers can be revealed to the teacher. Nothing is saved here.
-->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { BLOCKS } from '~/features/activities/blocks/registry'
import type { AnswerCheck, Block } from '~/features/activities/blocks/types'

const props = defineProps<{
  blocks: Block[]
  title: string
  revealAnswers?: boolean
  /** Learner "check my answers" results by question block id (never a score). */
  checks?: Record<string, AnswerCheck>
}>()
const answers = defineModel<Record<string, string | undefined>>('answers', { default: () => ({}) })

// Visit order: linear, except a decision jumps to its target; "end" finishes.
const path = ref<string[]>([])
const finished = ref(false)
const indexById = computed(() => new Map(props.blocks.map((b, i) => [b.id, i])))

function restart() {
  finished.value = false
  path.value = []
  advanceFrom(-1)
}

function advanceFrom(index: number) {
  // Show blocks until (and including) the next decision.
  for (let i = index + 1; i < props.blocks.length; i += 1) {
    const b = props.blocks[i]!
    path.value.push(b.id)
    if (b.type === 'decision') return
  }
  finished.value = true
}

function choose(blockId: string, goto: string) {
  const at = path.value.indexOf(blockId)
  path.value = path.value.slice(0, at + 1)
  finished.value = false
  if (goto === 'end') {
    finished.value = true
    return
  }
  const target = indexById.value.get(goto)
  if (target === undefined) {
    finished.value = true
    return
  }
  advanceFrom(target - 1)
}

const visible = computed(() => path.value.map(id => props.blocks[indexById.value.get(id)!]!).filter(Boolean))

watch(() => props.blocks, restart, { immediate: true, deep: true })
</script>

<template>
  <div class="space-y-3" data-testid="activity-player">
    <h2 class="text-lg font-heading font-bold text-slate-900">{{ title }}</h2>
    <section v-for="b in visible" :key="b.id" class="bg-white rounded-xl border border-slate-200 p-4">
      <component
        :is="BLOCKS[b.type].view"
        :data="b.data"
        v-bind="b.type === 'question' ? { revealAnswer: revealAnswers } : {}"
        :answer="b.type === 'question' ? answers[b.id] : undefined"
        @update:answer="(v: string | undefined) => (answers = { ...answers, [b.id]: v })"
        @choose="(goto: string) => choose(b.id, goto)"
      />
      <p
        v-if="checks?.[b.id]"
        class="mt-2 text-sm rounded-lg px-3 py-2"
        :class="checks[b.id]!.correct ? 'bg-emerald-50 text-emerald-800' : 'bg-amber-50 text-amber-900'"
        :data-testid="`check-${b.id}`"
      >
        <span class="font-semibold">{{ checks[b.id]!.correct ? 'Yes, that works!' : 'Not yet. Have another think.' }}</span>
        <span v-if="checks[b.id]!.feedback" class="ml-1">{{ checks[b.id]!.feedback }}</span>
      </p>
    </section>
    <div v-if="finished" class="flex items-center justify-between rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-3">
      <span class="text-sm font-semibold text-emerald-800">End of activity</span>
      <button type="button" class="text-xs font-semibold text-emerald-800" @click="restart">Start again</button>
    </div>
  </div>
</template>
