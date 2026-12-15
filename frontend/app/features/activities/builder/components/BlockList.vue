<!--
  BlockList — the builder's ordered list of blocks: add any reserved block family, edit it with
  its registered editor, reorder, duplicate or remove. Every change autosaves the draft.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { BLOCKS, BLOCK_ORDER } from '~/features/activities/blocks/registry'
import { newBlockId, type Block, type BlockType } from '~/features/activities/blocks/types'

const blocks = defineModel<Block[]>({ required: true })
const adding = ref(false)

const targets = computed(() =>
  blocks.value.map((b, i) => ({ id: b.id, label: `${i + 1}. ${BLOCKS[b.type].label}` })),
)

function add(type: BlockType) {
  const def = BLOCKS[type]
  blocks.value.push({ id: newBlockId(blocks.value.map(b => b.id)), type, data: def.defaults() } as Block)
  adding.value = false
}
function move(i: number, delta: number) {
  const j = i + delta
  if (j < 0 || j >= blocks.value.length) return
  const [item] = blocks.value.splice(i, 1)
  if (item) blocks.value.splice(j, 0, item)
}
function duplicate(i: number) {
  const src = blocks.value[i]
  if (!src) return
  const copy = JSON.parse(JSON.stringify(src)) as Block
  copy.id = newBlockId(blocks.value.map(b => b.id))
  blocks.value.splice(i + 1, 0, copy)
}
function remove(i: number) {
  blocks.value.splice(i, 1)
}
</script>

<template>
  <div class="space-y-3" data-testid="block-list">
    <p v-if="!blocks.length" class="bg-white rounded-xl border border-dashed border-slate-300 p-6 text-center text-xs text-slate-500">
      Empty so far. Add an instruction, a question, a project brief…
    </p>
    <section v-for="(b, i) in blocks" :key="b.id" class="bg-white rounded-xl border border-slate-200 p-4 space-y-2" :data-testid="`block-${b.type}`">
      <div class="flex items-center gap-2">
        <span class="text-[11px] font-semibold text-slate-400 w-5">{{ i + 1 }}</span>
        <UIcon :name="BLOCKS[b.type].icon" class="w-4 h-4 text-purple-600" />
        <span class="text-xs font-semibold text-slate-700">{{ BLOCKS[b.type].label }}</span>
        <div class="ml-auto flex items-center">
          <button type="button" class="p-1 text-slate-400 hover:text-slate-700" aria-label="Move up" @click="move(i, -1)"><UIcon name="i-lucide-arrow-up" class="w-4 h-4" /></button>
          <button type="button" class="p-1 text-slate-400 hover:text-slate-700" aria-label="Move down" @click="move(i, 1)"><UIcon name="i-lucide-arrow-down" class="w-4 h-4" /></button>
          <button type="button" class="p-1 text-slate-400 hover:text-slate-700" aria-label="Duplicate block" @click="duplicate(i)"><UIcon name="i-lucide-copy" class="w-4 h-4" /></button>
          <button type="button" class="p-1 text-slate-400 hover:text-rose-600" aria-label="Remove block" @click="remove(i)"><UIcon name="i-lucide-trash-2" class="w-4 h-4" /></button>
        </div>
      </div>
      <component
        :is="BLOCKS[b.type].editor"
        v-model="b.data"
        v-bind="b.type === 'decision' ? { targets: targets.filter(t => t.id !== b.id) } : {}"
      />
    </section>

    <div v-if="adding" class="bg-white rounded-xl border border-purple-200 p-3 grid sm:grid-cols-2 lg:grid-cols-4 gap-2" data-testid="block-picker">
      <button v-for="t in BLOCK_ORDER" :key="t" type="button" class="text-left p-2.5 rounded-lg border border-slate-200 hover:border-purple-400" :data-testid="`add-${t}`" @click="add(t)">
        <span class="flex items-center gap-1.5 text-xs font-semibold text-slate-800"><UIcon :name="BLOCKS[t].icon" class="w-4 h-4 text-purple-600" />{{ BLOCKS[t].label }}</span>
        <span class="block text-[11px] text-slate-500 mt-0.5">{{ BLOCKS[t].hint }}</span>
      </button>
    </div>
    <button v-else-if="blocks.length < 60" type="button" class="w-full py-2.5 rounded-xl border-2 border-dashed border-purple-200 text-sm font-semibold text-purple-700 hover:bg-purple-50" data-testid="add-block" @click="adding = true">
      + Add block
    </button>
  </div>
</template>
