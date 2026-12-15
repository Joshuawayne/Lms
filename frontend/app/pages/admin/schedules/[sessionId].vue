<!--
  Session Register Screen — /admin/schedules/:sessionId

  Administrator view of one session's attendance register. The register itself (statuses,
  "not recorded" kept distinct from "absent", one-tap "mark the rest present", recap hint) lives in
  the shared SessionRegister component, which the teacher portal uses too.
  Attendance is context, not judgment: it never feeds a score (plan.md growth model).
-->
<script setup lang="ts">
import { ref } from 'vue'
import SessionRegister from '~/features/attendance/components/SessionRegister.vue'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

const route = useRoute()
const sessionId = String(route.params.sessionId)
const classId = ref<string | null>(null)
const className = ref<string | null>(null)

function learnerLink(line: { learner_profile_id?: string | null }): string | null {
  return line.learner_profile_id ? `/admin/learners/${line.learner_profile_id}` : null
}

function onLoaded(data: { session: { class_id: string }, class_name: string }) {
  classId.value = data.session.class_id
  className.value = data.class_name
}

useHead({
  title: () => className.value ? `${className.value} register` : 'Session register — Jjenga Code Admin',
})
</script>

<template>
  <AdminPageShell dense>
    <div class="flex items-center gap-2 text-xs">
      <NuxtLink
        :to="classId ? `/admin/classes/${classId}` : '/admin/programs'"
        class="text-purple-600 hover:text-purple-700 font-semibold flex items-center gap-1"
      >
        <UIcon name="i-lucide-arrow-left" class="w-4 h-4" />
        Back to class
      </NuxtLink>
    </div>

    <SessionRegister
      :endpoint="`/api/v1/admin/sessions/${sessionId}/attendance`"
      :learner-link="learnerLink"
      @loaded="onLoaded"
    />
  </AdminPageShell>
</template>
