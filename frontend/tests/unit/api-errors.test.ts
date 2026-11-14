import { describe, expect, it } from 'vitest'
import { isTimeoutError, readApiProblem } from '../../app/api/errors'

describe('API problem handling', () => {
  it('preserves useful problem fields and the server request ID', () => {
    expect(readApiProblem({ data: {
      title: 'Service Unavailable', status: 503, detail: 'Try again later.',
      request_id: 'request-123', private_field: 'discard-this',
    } })).toEqual({
      title: 'Service Unavailable', status: 503, detail: 'Try again later.',
      request_id: 'request-123',
    })
  })

  it('lets network failures use the interface fallback', () => {
    expect(readApiProblem(new Error('Network failure'))).toBeUndefined()
  })

  it('rejects malformed error bodies', () => {
    expect(readApiProblem({ data: { title: 'Failure', status: '503' } })).toBeUndefined()
    expect(readApiProblem({ data: { title: 'Not an error', status: 200 } })).toBeUndefined()
    expect(readApiProblem({ data: [] })).toBeUndefined()
  })

  it('ignores malformed optional fields', () => {
    expect(readApiProblem({ data: { title: 'Failure', status: 500, detail: {}, request_id: [] } }))
      .toEqual({ title: 'Failure', status: 500, detail: undefined, request_id: undefined })
  })
})

describe('isTimeoutError', () => {
  it('identifies AbortError and TimeoutError by name', () => {
    expect(isTimeoutError({ name: 'AbortError' })).toBe(true)
    expect(isTimeoutError({ name: 'TimeoutError' })).toBe(true)
  })

  it('identifies abort/timeout messages in error or cause', () => {
    expect(isTimeoutError(new Error('The operation was aborted'))).toBe(true)
    expect(isTimeoutError(new Error('Request timed out'))).toBe(true)
    expect(isTimeoutError({ message: 'Request canceled' })).toBe(true)
    expect(isTimeoutError({ message: 'FetchError', cause: { name: 'AbortError' } })).toBe(true)
    expect(isTimeoutError({ message: 'FetchError', cause: new Error('The request timed out') })).toBe(true)
  })

  it('returns false for non-timeout errors or non-objects', () => {
    expect(isTimeoutError(new Error('Something else'))).toBe(false)
    expect(isTimeoutError(null)).toBe(false)
    expect(isTimeoutError(undefined)).toBe(false)
    expect(isTimeoutError('error string')).toBe(false)
    expect(isTimeoutError({ name: 'ValidationError' })).toBe(false)
  })
})
