<!--
  Teacher register — /teacher/attendance/:sessionId

  The teacher takes or corrects the register for a session of a class they lead, using the same
  SessionRegister component as administrators but the teacher endpoint (names and attendance only).
-->
<script setup lang="ts">
import { ref } from 'vue'
import SessionRegister from '~/features/attendance/components/SessionRegister.vue'

definePageMeta({
  layout: 'teacher',
  middleware: 'teacher',
})

const route = useRoute()
const sessionId = String(route.params.sessionId)
const classId = ref<string | null>(null)
const className = ref<string | null>(null)

function onLoaded(data: { session: { class_id: string }, class_name: string }) {
  classId.value = data.session.class_id
  className.value = data.class_name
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

    <SessionRegister
      :endpoint="`/api/v1/teacher/sessions/${sessionId}/attendance`"
      @loaded="onLoaded"
    />
  </div>
</template>
