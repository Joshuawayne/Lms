<!--
  Teacher register — /teacher/attendance/:sessionId

  The teacher takes or corrects the register for a session of a class they lead, using the same
  SessionRegister component as administrators but the teacher endpoint (names and attendance only).
  Above it, "Observe today" proposes who to watch this session; tapping a name in the register
  opens that learner's growth page with the observation form for this session.
-->
<script setup lang="ts">
import { ref } from 'vue'
import type { components } from '~/api/generated/types'
import SessionRegister from '~/features/attendance/components/SessionRegister.vue'
import ObserveToday from '~/features/guidance/components/ObserveToday.vue'

type Guidance = components['schemas']['ClassGuidanceResponse']

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

const route = useRoute()
const sessionId = String(route.params.sessionId)
const classId = ref<string | null>(null)
const className = ref<string | null>(null)
const sessionOn = ref<string | null>(null)
const sessionStatus = ref<string | null>(null)
const guidance = ref<Guidance | null>(null)
const { $api } = useNuxtApp()

async function loadGuidance(id: string) {
  try {
    guidance.value = await $api<Guidance>(`/api/v1/teacher/classes/${id}/guidance`, { method: 'GET' })
  } catch {
    guidance.value = null // guidance is optional; the register still works without it
  }
}

function onLoaded(data: { session: { class_id: string, scheduled_on: string, status: string }, class_name: string }) {
  const first = classId.value === null
  classId.value = data.session.class_id
  className.value = data.class_name
  sessionOn.value = data.session.scheduled_on
  sessionStatus.value = data.session.status
  // Reload after each save so the rotation reflects who attended.
  if (first || data.session.status === 'held') loadGuidance(data.session.class_id)
}

const now = new Date()
const todayIso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`

function learnerLink(line: { enrolment_id: string, enrolment_status: string }): string | null {
  if (line.enrolment_status !== 'active') return null
  if (!sessionOn.value || sessionOn.value > todayIso || sessionStatus.value === 'cancelled') {
    return `/teacher/learners/${line.enrolment_id}`
  }
  return `/teacher/learners/${line.enrolment_id}?session=${sessionId}&on=${sessionOn.value}`
}

useHead({
  title: () => className.value ? `${className.value} register — Jjenga Code Teacher` : 'Register — Jjenga Code Teacher',
})
</script>

<template>
  <div class="space-y-6">
    <NuxtLink
      :to="classId ? `/teacher/classes/${classId}` : '/teacher'"
      class="text-xs text-purple-600 hover:text-purple-700 font-semibold inline-flex items-center gap-1"
    >
      <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
      {{ className || 'Back' }}
    </NuxtLink>

    <ObserveToday
      v-if="guidance && guidance.learners.length && sessionOn && sessionOn <= todayIso && sessionStatus !== 'cancelled'"
      :focus="guidance.focus"
      :session-id="sessionId"
      :session-on="sessionOn"
    />

    <SessionRegister
      :endpoint="`/api/v1/teacher/sessions/${sessionId}/attendance`"
      :learner-link="learnerLink"
      @loaded="onLoaded"
    />
    <p class="text-[11px] text-slate-400 text-center">Tap a learner's name to note an observation for this session.</p>
    <div v-if="sessionStatus === 'held'" class="text-center">
      <NuxtLink :to="`/teacher/reflection?session=${sessionId}`" class="inline-flex items-center gap-1.5 text-xs font-semibold text-amber-700 hover:text-amber-800" data-testid="reflect-on-session">
        <UIcon name="i-lucide-lock" class="w-3.5 h-3.5" />
        Reflect privately on this session
      </NuxtLink>
    </div>
  </div>
</template>
