<!--
  Shared administrator page shell.

  Keeps every /admin route on one content width, vertical rhythm, and
  horizontal breathing room so list/detail screens feel like one product.
-->
<script setup lang="ts">
withDefaults(
  defineProps<{
    /** Tighten vertical gap for dense tables when needed. */
    dense?: boolean
  }>(),
  { dense: false },
)
</script>

<template>
  <div
    class="w-full max-w-7xl mx-auto"
    :class="dense ? 'space-y-5' : 'space-y-6 sm:space-y-8'"
  >
    <slot />
  </div>
</template>
