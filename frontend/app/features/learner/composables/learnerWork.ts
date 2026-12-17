/**
 * Shared bits for the learner's work pages: friendly words for each state and a small batched
 * event logger (activity opened, answer changed) that never blocks the child's work.
 */
import type { components } from '~/api/generated/types'

export type LearnerAssignment = components['schemas']['LearnerAssignmentSummaryResponse']
export type AssignmentState = LearnerAssignment['state']

export const STATE_LABEL: Record<AssignmentState, { text: string, tone: string }> = {
  to_do: { text: 'Ready to start', tone: 'bg-sky-100 text-sky-800' },
  in_progress: { text: 'Keep going', tone: 'bg-amber-100 text-amber-900' },
  waiting: { text: 'With your teacher', tone: 'bg-violet-100 text-violet-800' },
  improve: { text: 'Make it better', tone: 'bg-orange-100 text-orange-900' },
  done: { text: 'Done', tone: 'bg-emerald-100 text-emerald-800' },
  closed: { text: 'Closed', tone: 'bg-stone-200 text-stone-700' },
}

/** Order for lists: things the child can act on first. */
export const STATE_ORDER: AssignmentState[] = ['improve', 'in_progress', 'to_do', 'waiting', 'done', 'closed']

export function sortByState(items: LearnerAssignment[]): LearnerAssignment[] {
  return [...items].sort((a, b) => STATE_ORDER.indexOf(a.state) - STATE_ORDER.indexOf(b.state))
}

export function dueLabel(due?: string | null): string | null {
  if (!due) return null
  const d = new Date(`${due}T00:00:00`)
  return `Due ${d.toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' })}`
}

type ClientEvent = components['schemas']['EventIn']

/** Collects learning events and sends them in small batches. Failures are ignored on purpose. */
export function useLearningEvents() {
  const { $api } = useNuxtApp()
  let queue: ClientEvent[] = []
  let timer: ReturnType<typeof setTimeout> | null = null

  async function flush() {
    if (timer) {
      clearTimeout(timer)
      timer = null
    }
    if (!queue.length) return
    const events = queue.slice(0, 50)
    queue = queue.slice(50)
    try {
      await $api('/api/v1/learner/events', { method: 'POST', body: { events } })
    } catch {
      // Event logging must never get in the child's way.
    }
  }

  function log(event: ClientEvent) {
    queue.push(event)
    if (queue.length >= 20) void flush()
    else if (!timer) timer = setTimeout(() => void flush(), 4000)
  }

  return { log, flush }
}
