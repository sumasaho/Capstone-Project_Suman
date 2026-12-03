import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError } from './api'
import type { AuthorizedClient } from './api'
import { deviceStatusLabels, deviceStatuses } from './types'
import type { Device, DeviceStatus } from './types'

interface StatusFormProps {
  device: Device
  updateStatus: AuthorizedClient['updateStatus']
  onClose: () => void
  onUpdated: (device: Device) => void
}

export function StatusForm({ device, updateStatus, onClose, onUpdated }: StatusFormProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const pending = useRef<AbortController | null>(null)
  const [status, setStatus] = useState(device.status)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const modal = dialog.current
    modal?.showModal()
    return () => {
      pending.current?.abort()
      modal?.close()
    }
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current || status === device.status) return

    const controller = new AbortController()
    pending.current = controller
    setBusy(true)
    setError('')
    try {
      const updated = await updateStatus(device.device_id, status, controller.signal)
      if (!controller.signal.aborted) onUpdated(updated)
    } catch (reason) {
      if (controller.signal.aborted) return
      if (reason instanceof ApiError && reason.status === 403) {
        setError('Your account does not have permission to change device status.')
      } else if (reason instanceof ApiError && reason.status === 404) {
        setError('This device is no longer available. Refresh the inventory.')
      } else if (reason instanceof ApiError && reason.status === 422) {
        setError('Choose a valid status and try again.')
      } else {
        setError('Could not update the device. Check the API connection and try again.')
      }
    } finally {
      pending.current = null
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return (
    <dialog
      ref={dialog}
      className="device-dialog"
      aria-labelledby="status-form-title"
      onCancel={(event) => {
        event.preventDefault()
        if (!busy) onClose()
      }}
    >
      <form onSubmit={submit} aria-busy={busy}>
        <div className="dialog-heading">
          <div>
            <h2 id="status-form-title">Change device status</h2>
            <p>{device.name} ({device.device_id})</p>
          </div>
          <button type="button" className="icon-button" onClick={onClose} disabled={busy} aria-label="Close form">×</button>
        </div>
        <div className="form-fields">
          <label htmlFor="change-device-status">Status</label>
          <select
            id="change-device-status"
            value={status}
            onChange={(event) => setStatus(event.target.value as DeviceStatus)}
            disabled={busy}
            autoFocus
          >
            {deviceStatuses.map((value) => <option key={value} value={value}>{deviceStatusLabels[value]}</option>)}
          </select>
        </div>
        {error && <p className="form-error" role="alert">{error}</p>}
        <div className="dialog-actions">
          <button type="button" className="button secondary" onClick={onClose} disabled={busy}>Cancel</button>
          <button type="submit" className="button primary" disabled={busy || status === device.status}>
            {busy ? 'Saving…' : 'Save status'}
          </button>
        </div>
      </form>
    </dialog>
  )
}
