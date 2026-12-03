export const deviceTypes = ['router', 'switch', 'server'] as const
export const deviceStatuses = ['online', 'offline'] as const

export type DeviceType = (typeof deviceTypes)[number]
export type DeviceStatus = (typeof deviceStatuses)[number]

export const deviceTypeLabels = { router: 'Router', switch: 'Switch', server: 'Server' }
export const deviceStatusLabels = { online: 'Online', offline: 'Offline' }

export interface DeviceInput {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
}

export interface Device extends DeviceInput {
  status: DeviceStatus
}

export interface DeviceFilters {
  search: string
  status: DeviceStatus | ''
  device_type: DeviceType | ''
}

export const emptyFilters: DeviceFilters = { search: '', status: '', device_type: '' }

export interface DeviceTypeCounts {
  device_type: DeviceType
  total_count: number
  online_count: number
  offline_count: number
}

interface DeviceAlertCount {
  device_id: string
  device_name: string
  alert_count: number
}

interface LatestAlert {
  id: number
  device_id: string
  device_name: string | null
  message: string
  timestamp: string
}

export interface DeviceAnalytics {
  total_devices: number
  online_count: number
  offline_count: number
  device_counts_by_type: DeviceTypeCounts[]
  total_alerts: number
  alert_counts_by_device: DeviceAlertCount[]
  repeated_alert_devices: DeviceAlertCount[]
  latest_alerts: LatestAlert[]
}

export interface UserProfile {
  id: number
  username: string
  role: 'admin' | 'viewer'
  is_active: boolean
  created_at: string
}

export interface AuthSession {
  token: string
  profile: UserProfile
}
