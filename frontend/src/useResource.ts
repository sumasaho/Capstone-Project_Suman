import { useEffect, useState } from 'react'
import { ApiError } from './api'

export type Resource<T> =
  | { state: 'loading' }
  | { state: 'ready'; value: T }
  | { state: 'error'; message: string }

export function useResource<T>(
  load: ((signal: AbortSignal) => Promise<T>) | null,
  revision: number,
  delay = 0,
): Resource<T> {
  const [result, setResult] = useState<Resource<T>>({ state: 'loading' })

  useEffect(() => {
    if (!load) return

    const controller = new AbortController()
    setResult({ state: 'loading' })
    const timer = window.setTimeout(async () => {
      try {
        const value = await load(controller.signal)
        if (!controller.signal.aborted) setResult({ state: 'ready', value })
      } catch (error) {
        if (!controller.signal.aborted) {
          const message = error instanceof ApiError && error.status === 403
            ? 'Your account does not have permission to view this data.'
            : 'Could not load data from NetPulse. Check the API connection and refresh.'
          setResult({ state: 'error', message })
        }
      }
    }, delay)

    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [load, revision, delay])

  return result
}
