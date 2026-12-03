import { deviceTypeLabels } from './types'
import type { DeviceAnalytics } from './types'
import type { Resource } from './useResource'

interface AnalyticsProps {
  resource: Resource<DeviceAnalytics>
}

function AnalyticsState({ resource }: AnalyticsProps) {
  if (resource.state === 'error') return <p className="state-message error" role="alert">{resource.message}</p>
  return <p className="state-message" role="status">Loading analytics…</p>
}

const alertTime = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

export function Analytics({ resource }: AnalyticsProps) {
  const analytics = resource.state === 'ready' ? resource.value : null
  const scale = Math.max(1, ...(analytics?.device_counts_by_type.map((group) => group.total_count) ?? []))

  return (
    <div className="analytics-grid">
      <section className="panel analytics-panel" id="device-analytics" aria-labelledby="device-analytics-title">
        <div className="panel-title">
          <div>
            <h2 id="device-analytics-title">Device Analytics</h2>
            <p>Inventory by device type and status</p>
          </div>
          <div className="legend" aria-label="Chart legend">
            <span className="online">Online</span>
            <span className="offline">Offline</span>
          </div>
        </div>
        {analytics ? (
          analytics.total_devices === 0 ? <p className="state-message">No devices to chart.</p> : (
            <ul className="chart" aria-label="Devices grouped by type">
              {analytics.device_counts_by_type.map((group) => (
                <li key={group.device_type}>
                  <div className="bar-heading">
                    <strong>{deviceTypeLabels[group.device_type]}</strong>
                    <span>{group.total_count} {group.total_count === 1 ? 'device' : 'devices'}</span>
                  </div>
                  <div className="bar-track" aria-hidden="true">
                    <span className="bar-online" style={{ width: `${group.online_count / scale * 100}%` }} />
                    <span className="bar-offline" style={{ width: `${group.offline_count / scale * 100}%` }} />
                  </div>
                  <div className="bar-labels">
                    <span>{group.online_count} online</span>
                    <span>{group.offline_count} offline</span>
                  </div>
                </li>
              ))}
            </ul>
          )
        ) : <AnalyticsState resource={resource} />}
      </section>

      <section className="panel analytics-panel" id="alert-analytics" aria-labelledby="alert-analytics-title">
        <div className="panel-title">
          <div>
            <h2 id="alert-analytics-title">Alert Analytics</h2>
            <p>Repeated outages and recent activity</p>
          </div>
        </div>
        {analytics ? (
          <>
            <dl className="alert-metrics">
              <div><dt>Total Alerts</dt><dd>{analytics.total_alerts}</dd></div>
              <div><dt>Devices with Repeated Alerts</dt><dd>{analytics.repeated_alert_devices.length}</dd></div>
            </dl>
            <h3 className="subheading">Repeated-alert devices</h3>
            {analytics.repeated_alert_devices.length ? (
              <table className="compact-table">
                <thead><tr><th scope="col">Device ID</th><th scope="col">Device</th><th scope="col">Alerts</th></tr></thead>
                <tbody>
                  {analytics.repeated_alert_devices.map((entry) => (
                    <tr key={entry.device_id}>
                      <td className="monospace">{entry.device_id}</td>
                      <td>{entry.device_name}</td>
                      <td>{entry.alert_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : <p className="quiet">No devices have more than one alert.</p>}
            <h3 className="subheading">Latest alerts</h3>
            {analytics.latest_alerts.length ? (
              <ul className="alert-list">
                {analytics.latest_alerts.map((alert) => (
                  <li key={alert.id}>
                    <div className="alert-heading">
                      <strong>{alert.device_name ?? alert.device_id}</strong>
                      <time dateTime={alert.timestamp}>{alertTime.format(new Date(alert.timestamp))}</time>
                    </div>
                    <p>{alert.message}</p>
                  </li>
                ))}
              </ul>
            ) : <p className="quiet">No offline alerts have been recorded.</p>}
          </>
        ) : <AnalyticsState resource={resource} />}
      </section>
    </div>
  )
}
