<!--
  Picture PIN — four pictures tapped in order, for learners aged 6–8.

  Used by the child to sign in and by the parent to set the PIN. The order of `pictures` must
  match the backend's picture set (`PICTURES` in people/domain/learner_logins.py).
-->
<script setup lang="ts">
import { computed } from 'vue'
import { PICTURE_ICONS, PICTURE_IDS } from '~/features/identity/composables/pictures'

const props = withDefaults(defineProps<{ pictures?: string[], length?: number }>(), {
  pictures: () => [...PICTURE_IDS],
  length: 4,
})
const model = defineModel<string[]>({ default: () => [] })

const full = computed(() => model.value.length >= props.length)

function tap(id: string) {
  if (!full.value) model.value = [...model.value, id]
}
function undo() {
  model.value = model.value.slice(0, -1)
}
function info(id: string) {
  return PICTURE_ICONS[id] ?? { icon: 'i-lucide-circle', label: id, colour: 'text-slate-500 bg-slate-50' }
}
</script>

<template>
  <div class="space-y-4" data-testid="picture-pin">
    <div class="flex items-center justify-center gap-2" aria-live="polite">
      <span
        v-for="i in props.length"
        :key="i"
        class="size-14 rounded-2xl border-2 grid place-items-center"
        :class="model[i - 1] ? `border-transparent ${info(model[i - 1] as string).colour}` : 'border-dashed border-stone-300 bg-white'"
      >
        <UIcon v-if="model[i - 1]" :name="info(model[i - 1] as string).icon" class="size-8" />
        <span v-else class="sr-only">Empty</span>
      </span>
      <button
        type="button"
        class="ml-1 size-10 rounded-full grid place-items-center text-slate-500 hover:bg-stone-100 disabled:opacity-30"
        :disabled="!model.length"
        aria-label="Remove the last picture"
        @click="undo"
      >
        <UIcon name="i-lucide-delete" class="size-6" />
      </button>
    </div>
    <div class="grid grid-cols-4 gap-2 sm:gap-3">
      <button
        v-for="id in props.pictures"
        :key="id"
        type="button"
        class="aspect-square rounded-2xl grid place-items-center border border-stone-200 hover:scale-105 active:scale-95 transition disabled:opacity-40"
        :class="info(id).colour"
        :disabled="full"
        :aria-label="info(id).label"
        :data-testid="`pic-${id}`"
        @click="tap(id)"
      >
        <UIcon :name="info(id).icon" class="size-9 sm:size-10" />
      </button>
    </div>
  </div>
</template>
