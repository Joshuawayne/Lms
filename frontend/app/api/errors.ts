export interface ApiProblem {
  title: string
  status: number
  detail?: string
  request_id?: string
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

/** Read a problem response while allowing ordinary network failures to fall back safely. */
export function readApiProblem(error: unknown): ApiProblem | undefined {
  if (!isRecord(error) || !isRecord(error.data)) return undefined

  const data = error.data
  if (
    typeof data.title !== 'string'
    || typeof data.status !== 'number'
    || !Number.isInteger(data.status)
    || data.status < 400
    || data.status > 599
  ) return undefined

  return {
    title: data.title,
    status: data.status,
    detail: typeof data.detail === 'string' ? data.detail : undefined,
    request_id: typeof data.request_id === 'string' ? data.request_id : undefined,
  }
}

/** Determine whether an error was caused by a client-side network or fetch timeout / abort. */
export function isTimeoutError(error: unknown): boolean {
  if (!isRecord(error)) return false
  if (error.name === 'TimeoutError' || error.name === 'AbortError') return true
  if (typeof error.message === 'string' && /timeout|timed?\s*out|abort|cancel/i.test(error.message)) return true
  if (isRecord(error.cause)) {
    if (error.cause.name === 'TimeoutError' || error.cause.name === 'AbortError') return true
    if (typeof error.cause.message === 'string' && /timeout|timed?\s*out|abort|cancel/i.test(error.cause.message)) return true
  }
  return false
}
