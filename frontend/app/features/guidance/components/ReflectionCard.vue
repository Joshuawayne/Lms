<!--
  ReflectionCard — one private reflection with its prompts, plus edit and archive.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import type { components } from '~/api/generated/types'
import ReflectionForm from '~/features/guidance/components/ReflectionForm.vue'
import { apiErrorDetail, formatShortDay } from '~/features/assessments/composables/useObservationFramework'

type Reflection = components['schemas']['ReflectionResponse']
type Prompts = components['schemas']['ReflectionPromptsResponse']

const props = defineProps<{ reflection: Reflection, prompts: Prompts[] }>()
const emit = defineEmits<{ changed: [] }>()

const { $api } = useNuxtApp()
const editing = ref(false)
const error = ref<string | null>(null)
const prompt = computed(() => props.prompts.find(p => p.kind === props.reflection.kind) ?? null)
const context = computed(() => {
  const r = props.reflection
  if (r.kind === 'session') return `${r.class_name ?? 'Class'} · session ${formatShortDay(r.session_on)}${r.session_topic ? ` · ${r.session_topic}` : ''}`
  if (r.kind === 'learner_support') return `${r.learner_name ?? 'Learner'} · ${r.class_name ?? ''}`
  return r.class_name ?? 'My teaching'
})

async function archive() {
  error.value = null
  try {
    await $api(`/api/v1/teacher/reflections/${props.reflection.id}/archive`, { method: 'POST' })
    emit('changed')
  } catch (err: unknown) {
    error.value = apiErrorDetail(err, 'Could not archive this reflection.')
  }
}
</script>

<template>
  <ReflectionForm
    v-if="editing"
    :prompts="prompts"
    :kind="reflection.kind"
    :context="context"
    :existing="reflection"
    @saved="editing = false; emit('changed')"
    @cancel="editing = false"
  />
  <article v-else class="bg-white rounded-xl border border-slate-200 p-4 space-y-2" :class="reflection.archived ? 'opacity-60' : ''" data-testid="reflection-card">
    <div class="flex flex-wrap items-baseline justify-between gap-2">
      <p class="text-xs text-slate-500">
        <span class="font-semibold text-slate-700">{{ formatShortDay(reflection.reflected_on) }}</span> · {{ prompt?.label }} · {{ context }}
        <span v-if="reflection.archived" class="ml-1 px-1.5 py-0.5 rounded bg-slate-100 text-slate-500 text-[10px] font-semibold">archived</span>
      </p>
      <div v-if="!reflection.archived" class="flex gap-3 text-xs font-semibold">
        <button type="button" class="text-purple-700" @click="editing = true">Edit</button>
        <button type="button" class="text-slate-500" @click="archive">Archive</button>
      </div>
    </div>
    <div v-if="prompt" class="space-y-1.5 text-sm text-slate-800">
      <p v-if="reflection.what_worked"><span class="block text-[11px] font-semibold text-slate-500">{{ prompt.what_worked }}</span>{{ reflection.what_worked }}</p>
      <p v-if="reflection.what_to_change"><span class="block text-[11px] font-semibold text-slate-500">{{ prompt.what_to_change }}</span>{{ reflection.what_to_change }}</p>
      <p v-if="reflection.notes"><span class="block text-[11px] font-semibold text-slate-500">{{ prompt.notes }}</span>{{ reflection.notes }}</p>
    </div>
    <p v-if="error" class="text-xs text-rose-700">{{ error }}</p>
  </article>
</template>
