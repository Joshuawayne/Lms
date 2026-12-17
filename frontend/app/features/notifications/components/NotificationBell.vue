<!--
  Notification bell for the portal headers (parent, teacher, admin).

  Shows the unread count and the latest messages in a small panel. Opening a message marks it read
  and follows its link: our own pages in the app, a live class in a new tab.
-->
<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { timeAgo, useNotifications, type NotificationItem } from '~/features/notifications/composables/useNotifications'

const props = defineProps<{ allLink?: string, dark?: boolean }>()

const { items, unread, markRead } = useNotifications({ poll: true, limit: 10 })
const open = ref(false)
const root = ref<HTMLElement | null>(null)

async function follow(item: NotificationItem) {
  if (!item.read_at) await markRead([item.id])
  open.value = false
  if (!item.link_url) return
  if (item.link_is_external) {
    const win = window.open(item.link_url, '_blank', 'noopener,noreferrer')
    if (win) win.opener = null
  } else {
    await navigateTo(item.link_url)
  }
}

function onDocumentClick(e: MouseEvent) {
  if (open.value && root.value && !root.value.contains(e.target as Node)) open.value = false
}
function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') open.value = false
}
onMounted(() => {
  document.addEventListener('click', onDocumentClick)
  document.addEventListener('keydown', onKey)
})
onBeforeUnmount(() => {
  document.removeEventListener('click', onDocumentClick)
  document.removeEventListener('keydown', onKey)
})
</script>

<template>
  <div ref="root" class="relative" data-testid="notification-bell">
    <button
      type="button"
      class="relative grid place-items-center size-8 rounded-lg border focus-visible:outline-2 focus-visible:outline-purple-500"
      :class="props.dark ? 'border-slate-700 text-slate-200 hover:bg-slate-800' : 'border-slate-200 bg-white text-slate-600 hover:text-slate-900'"
      :aria-label="unread ? `Notifications, ${unread} unread` : 'Notifications'"
      :aria-expanded="open"
      @click="open = !open"
    >
      <UIcon name="i-lucide-bell" class="size-4" />
      <span
        v-if="unread"
        class="absolute -top-1.5 -right-1.5 min-w-[1.1rem] h-[1.1rem] px-1 rounded-full bg-rose-500 text-white text-[10px] font-bold grid place-items-center"
        data-testid="unread-count"
      >{{ unread > 9 ? '9+' : unread }}</span>
    </button>

    <div
      v-if="open"
      class="absolute right-0 mt-2 w-[22rem] max-w-[calc(100vw-2rem)] rounded-2xl border border-slate-200 bg-white text-slate-900 shadow-xl z-50 overflow-hidden"
      role="dialog"
      aria-label="Notifications"
    >
      <div class="flex items-center justify-between px-4 py-3 border-b border-slate-100">
        <p class="text-sm font-semibold">
          Notifications
        </p>
        <button v-if="unread" type="button" class="text-xs font-semibold text-emerald-700 hover:underline" @click="markRead()">
          Mark all read
        </button>
      </div>
      <ul v-if="items.length" class="max-h-96 overflow-y-auto divide-y divide-slate-100">
        <li v-for="n in items" :key="n.id">
          <button
            type="button"
            class="w-full text-left px-4 py-3 hover:bg-slate-50 flex gap-3"
            :class="n.read_at ? '' : 'bg-emerald-50/50'"
            data-testid="notification-item"
            @click="follow(n)"
          >
            <span class="mt-1.5 size-2 rounded-full shrink-0" :class="n.read_at ? 'bg-transparent' : 'bg-emerald-500'" aria-hidden="true" />
            <span class="min-w-0 space-y-0.5">
              <span class="block text-sm font-semibold text-slate-900">{{ n.title }}</span>
              <span class="block text-xs text-slate-600 line-clamp-2">{{ n.body }}</span>
              <span class="block text-[11px] text-slate-400">
                {{ timeAgo(n.created_at) }}<template v-if="n.link_label"> · {{ n.link_label }}</template>
              </span>
            </span>
          </button>
        </li>
      </ul>
      <p v-else class="px-4 py-6 text-sm text-slate-500 text-center">
        Nothing new. Updates about your classes and applications appear here.
      </p>
      <NuxtLink
        v-if="props.allLink"
        :to="props.allLink"
        class="block px-4 py-2.5 text-center text-xs font-semibold text-slate-600 border-t border-slate-100 hover:bg-slate-50"
        @click="open = false"
      >
        All notifications and email settings
      </NuxtLink>
    </div>
  </div>
</template>
