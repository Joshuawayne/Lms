/**
 * useObservationFramework — the seven competencies, eight values and the "how they worked" area,
 * each with a "look for" prompt. Loaded once per session from the backend (the single source of
 * truth) and shared between the observation form and the growth view.
 */
import type { components } from '~/api/generated/types'

export type ObservationFramework = components['schemas']['ObservationFrameworkResponse']
export type FocusArea = components['schemas']['FocusAreaResponse']
export type ObservationDomain = FocusArea['domain']

export const DOMAIN_LABELS: Record<ObservationDomain, string> = {
  competency: 'Competency',
  value: 'Value',
  process: 'How they worked',
}

export function todayIso(): string {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
}

export function formatShortDay(iso: string | null | undefined): string {
  if (!iso) return '—'
  if (iso === todayIso()) return 'Today'
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}

export function apiErrorDetail(err: unknown, fallback: string): string {
  return (err as { data?: { detail?: string } })?.data?.detail || fallback
}

export function useObservationFramework() {
  const { $api } = useNuxtApp()
  const framework = useState<ObservationFramework | null>('observation-framework', () => null)
  const error = ref<string | null>(null)

  async function ensure(): Promise<ObservationFramework | null> {
    if (framework.value) return framework.value
    try {
      framework.value = await $api<ObservationFramework>('/api/v1/teacher/observation-framework', { method: 'GET' })
    } catch (err: unknown) {
      error.value = apiErrorDetail(err, 'Could not load the observation framework.')
    }
    return framework.value
  }

  function areasFor(domain: ObservationDomain): FocusArea[] {
    const f = framework.value
    if (!f) return []
    if (domain === 'competency') return f.competencies
    if (domain === 'value') return f.values
    return [f.process]
  }

  return { framework, error, ensure, areasFor }
}
