import type {
  AuthSession,
  Device,
  DeviceAnalytics,
  DeviceFilters,
  DeviceInput,
  DeviceStatus,
  UserProfile,
} from './types'

export class ApiError extends Error {
  constructor(public readonly status: number) {
    super(`NetPulse API returned ${status}`)
    this.name = 'ApiError'
  }
}

type ApiPath = `/${string}`

async function apiRequest<T>(path: ApiPath, options: RequestInit, token?: string): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...options,
    headers: {
      Accept: 'application/json',
      ...(options.body && { 'Content-Type': 'application/json' }),
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    cache: 'no-store',
    credentials: 'omit',
    redirect: 'error',
  })

  if (!response.ok) {
    throw new ApiError(response.status)
  }

  return response.json() as Promise<T>
}

export async function authenticate(
  username: string,
  password: string,
  signal: AbortSignal,
): Promise<AuthSession> {
  const { access_token: token } = await apiRequest<{ access_token: string }>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
    signal,
  })
  const profile = await apiRequest<UserProfile>('/auth/me', { signal }, token)
  return { token, profile }
}

export function createAuthorizedClient(token: string, onUnauthorized: () => void) {
  async function request<T>(path: ApiPath, options: RequestInit): Promise<T> {
    try {
      return await apiRequest<T>(path, options, token)
    } catch (error) {
      if (!options.signal?.aborted && error instanceof ApiError && error.status === 401) {
        onUnauthorized()
      }
      throw error
    }
  }

  return {
    listDevices(filters?: DeviceFilters, signal?: AbortSignal) {
      const query = new URLSearchParams()
      if (filters?.search.trim()) query.set('search', filters.search.trim())
      if (filters?.status) query.set('status', filters.status)
      if (filters?.device_type) query.set('device_type', filters.device_type)
      const search = query.toString()
      return request<Device[]>(search ? `/devices?${search}` : '/devices', { signal })
    },

    getAnalytics(signal?: AbortSignal) {
      return request<DeviceAnalytics>('/analytics/devices', { signal })
    },

    registerDevice(device: DeviceInput, signal?: AbortSignal) {
      return request<Device>('/devices', {
        method: 'POST',
        body: JSON.stringify(device),
        signal,
      })
    },

    updateStatus(deviceId: string, status: DeviceStatus, signal?: AbortSignal) {
      return request<Device>(`/devices/${encodeURIComponent(deviceId)}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status }),
        signal,
      })
    },
  }
}

export type AuthorizedClient = ReturnType<typeof createAuthorizedClient>
