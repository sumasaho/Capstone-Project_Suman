import type { Device, DeviceAnalytics, DeviceFilters, DeviceInput } from './types'

export class ApiError extends Error {
  constructor(public readonly status: number) {
    super(`NetPulse API returned ${status}`)
    this.name = 'ApiError'
  }
}

async function apiRequest<T>(path: `/${string}`, options: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...options,
    headers: {
      Accept: 'application/json',
      ...(options.body && { 'Content-Type': 'application/json' }),
    },
    credentials: 'omit',
    redirect: 'error',
  })

  if (!response.ok) {
    throw new ApiError(response.status)
  }

  return response.json() as Promise<T>
}

export function listDevices(filters?: DeviceFilters, signal?: AbortSignal): Promise<Device[]> {
  const query = new URLSearchParams()
  if (filters?.search.trim()) query.set('search', filters.search.trim())
  if (filters?.status) query.set('status', filters.status)
  if (filters?.device_type) query.set('device_type', filters.device_type)
  const search = query.toString()
  return apiRequest(search ? `/devices?${search}` : '/devices', { signal })
}

export function getAnalytics(signal?: AbortSignal): Promise<DeviceAnalytics> {
  return apiRequest('/analytics/devices', { signal })
}

export function registerDevice(device: DeviceInput, signal?: AbortSignal): Promise<Device> {
  return apiRequest('/devices', {
    method: 'POST',
    body: JSON.stringify(device),
    signal,
  })
}
