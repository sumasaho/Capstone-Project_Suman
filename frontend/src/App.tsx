import { useCallback, useState } from 'react'
import { Analytics } from './Analytics'
import type { AuthorizedClient } from './api'
import { AuthProvider, useAuth } from './Auth'
import { Brand } from './Brand'
import { DeviceForm } from './DeviceForm'
import { LoginPage } from './LoginPage'
import { StatusForm } from './StatusForm'
import {
  deviceStatusLabels,
  deviceStatuses,
  deviceTypeLabels,
  deviceTypes,
  emptyFilters,
} from './types'
import type { Device, DeviceFilters, UserProfile } from './types'
import { useResource } from './useResource'
import type { Resource } from './useResource'

function Summary({ inventory }: { inventory: Resource<Device[]> }) {
  const devices = inventory.state === 'ready' ? inventory.value : null
  const online = devices?.filter((device) => device.status === 'online').length

  return (
    <section aria-label="Inventory totals" className="summary">
      <dl className="metrics">
        <div className="metric total">
          <dt>Total Devices <span className="metric-dot" /></dt>
          <dd>{devices?.length ?? '—'}</dd>
        </div>
        <div className="metric online">
          <dt>Online Devices <span className="metric-dot" /></dt>
          <dd>{online ?? '—'}</dd>
        </div>
        <div className="metric offline">
          <dt>Offline Devices <span className="metric-dot" /></dt>
          <dd>{devices && online !== undefined ? devices.length - online : '—'}</dd>
        </div>
      </dl>
      {inventory.state === 'error' && <p className="state-message error" role="alert">{inventory.message}</p>}
      {inventory.state === 'loading' && <span className="sr-only" role="status">Loading inventory totals…</span>}
    </section>
  )
}

interface InventoryProps {
  resource: Resource<Device[]>
  filters: DeviceFilters
  filtered: boolean
  onFilters: (filters: DeviceFilters) => void
  onChangeStatus?: (device: Device) => void
}

function Inventory({ resource, filters, filtered, onFilters, onChangeStatus }: InventoryProps) {
  return (
    <section id="inventory" className="panel inventory" aria-labelledby="inventory-title">
      <div className="panel-title inventory-title">
        <h2 id="inventory-title">Device Inventory</h2>
        {resource.state === 'ready' && (
          <span className="row-count" aria-live="polite">
            {resource.value.length} {resource.value.length === 1 ? 'device' : 'devices'}
          </span>
        )}
      </div>
      <div className="filters" role="group" aria-label="Inventory filters">
        <label className="search-label">
          Search
          <input
            type="search"
            placeholder="Name or IP address"
            value={filters.search}
            onChange={(event) => onFilters({ ...filters, search: event.target.value })}
          />
        </label>
        <label>
          Status
          <select value={filters.status} onChange={(event) => onFilters({ ...filters, status: event.target.value as DeviceFilters['status'] })}>
            <option value="">All statuses</option>
            {deviceStatuses.map((status) => <option key={status} value={status}>{deviceStatusLabels[status]}</option>)}
          </select>
        </label>
        <label>
          Device type
          <select value={filters.device_type} onChange={(event) => onFilters({ ...filters, device_type: event.target.value as DeviceFilters['device_type'] })}>
            <option value="">All types</option>
            {deviceTypes.map((type) => <option key={type} value={type}>{deviceTypeLabels[type]}</option>)}
          </select>
        </label>
        <button type="button" className="button secondary clear-filters" onClick={() => onFilters(emptyFilters)} disabled={!filtered && !filters.search}>
          Clear Filters
        </button>
      </div>
      {resource.state === 'loading' && <p className="state-message" role="status">Loading devices…</p>}
      {resource.state === 'error' && <p className="state-message error" role="alert">{resource.message}</p>}
      {resource.state === 'ready' && resource.value.length === 0 && (
        <p className="state-message" role="status">
          {filtered ? 'No devices match these filters.' : 'No devices have been registered yet.'}
        </p>
      )}
      {resource.state === 'ready' && resource.value.length > 0 && (
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Device inventory table">
          <table className="inventory-table">
            <thead>
              <tr>
                <th scope="col">Device ID</th>
                <th scope="col">Device name</th>
                <th scope="col">Device type</th>
                <th scope="col">IP address</th>
                <th scope="col">Status</th>
                {onChangeStatus && <th scope="col">Actions</th>}
              </tr>
            </thead>
            <tbody>
              {resource.value.map((device) => (
                <tr key={device.device_id}>
                  <td className="monospace">{device.device_id}</td>
                  <td className="device-name">{device.name}</td>
                  <td><span className="type-pill">{deviceTypeLabels[device.device_type]}</span></td>
                  <td className="monospace">{device.ip_address}</td>
                  <td><span className={`device-status ${device.status}`}>{deviceStatusLabels[device.status]}</span></td>
                  {onChangeStatus && (
                    <td>
                      <button
                        className="button secondary device-action"
                        type="button"
                        aria-label={`Change status for ${device.name}`}
                        onClick={() => onChangeStatus(device)}
                      >
                        Change status
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

interface DashboardProps {
  profile: UserProfile
  client: AuthorizedClient
  signOut: () => void
}

function Dashboard({ profile, client, signOut }: DashboardProps) {
  const [filters, setFilters] = useState<DeviceFilters>(emptyFilters)
  const [revision, setRevision] = useState(0)
  const [showForm, setShowForm] = useState(false)
  const [statusDevice, setStatusDevice] = useState<Device | null>(null)
  const [notice, setNotice] = useState('')
  const canWrite = profile.role === 'admin'
  const filtered = Boolean(filters.search.trim() || filters.status || filters.device_type)
  const loadAll = useCallback((signal: AbortSignal) => client.listDevices(undefined, signal), [client])
  const loadFiltered = useCallback((signal: AbortSignal) => client.listDevices(filters, signal), [client, filters])
  const inventory = useResource(loadAll, revision)
  const filteredInventory = useResource(filtered ? loadFiltered : null, revision, 240)
  const analytics = useResource(client.getAnalytics, revision)

  function refresh() {
    setRevision((value) => value + 1)
  }

  function deviceRegistered(device: Device) {
    setShowForm(false)
    setNotice(`${device.name} was registered.`)
    refresh()
  }

  function statusChanged(device: Device) {
    setStatusDevice(null)
    setNotice(`${device.name} is now ${device.status}.`)
    refresh()
  }

  function openStatus(device: Device) {
    setNotice('')
    setStatusDevice(device)
  }

  return (
    <>
      <a href="#main" className="skip-link">Skip to content</a>
      <div className="layout">
        <aside className="sidebar">
          <a href="#overview" className="brand-link" aria-label="NetPulse overview"><Brand /></a>
          <nav aria-label="Dashboard sections">
            <a href="#overview"><span aria-hidden="true">◇</span>Overview</a>
            <a href="#device-analytics"><span aria-hidden="true">▥</span>Device Analytics</a>
            <a href="#alert-analytics"><span aria-hidden="true">◉</span>Alert Analytics</a>
            <a href="#inventory"><span aria-hidden="true">▤</span>Device Inventory</a>
          </nav>
          <p className={`connection ${inventory.state}`} role="status">
            <span />
            {inventory.state === 'ready' ? 'API connected' : inventory.state === 'error' ? 'API unavailable' : 'Connecting to API'}
          </p>
          <div className="account">
            <div className="account-name">
              <strong>{profile.username}</strong>
              <span className="account-role">{canWrite ? 'Admin' : 'Viewer'}</span>
            </div>
            <button type="button" className="button account-button" onClick={signOut}>Log out</button>
          </div>
        </aside>
        <main id="main" className="main">
          <header id="overview" className="page-header">
            <div>
              <h1>Network Overview</h1>
              <p>Device inventory and offline alert activity</p>
            </div>
            <div className="header-actions">
              <button type="button" className="button secondary" onClick={refresh}>Refresh</button>
              {canWrite && (
                <button type="button" className="button primary" onClick={() => { setNotice(''); setShowForm(true) }}>
                  <span className="button-plus" aria-hidden="true">+</span> Add Device
                </button>
              )}
            </div>
          </header>
          {notice && <p role="status" className="notice">{notice}</p>}
          <Summary inventory={inventory} />
          <Analytics resource={analytics} />
          <Inventory
            resource={filtered ? filteredInventory : inventory}
            filters={filters}
            filtered={filtered}
            onFilters={setFilters}
            onChangeStatus={canWrite ? openStatus : undefined}
          />
        </main>
      </div>
      {canWrite && showForm && (
        <DeviceForm
          registerDevice={client.registerDevice}
          onClose={() => setShowForm(false)}
          onRegistered={deviceRegistered}
        />
      )}
      {canWrite && statusDevice && (
        <StatusForm
          device={statusDevice}
          updateStatus={client.updateStatus}
          onClose={() => setStatusDevice(null)}
          onUpdated={statusChanged}
        />
      )}
    </>
  )
}

function AppContent() {
  const { session, client, signOut } = useAuth()
  if (!session || !client) return <LoginPage />
  return <Dashboard profile={session.profile} client={client} signOut={signOut} />
}

export function App() {
  return <AuthProvider><AppContent /></AuthProvider>
}
