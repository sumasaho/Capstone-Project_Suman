import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError } from './api'
import type { AuthorizedClient } from './api'
import { deviceTypeLabels, deviceTypes } from './types'
import type { Device, DeviceType } from './types'

interface DeviceFormProps {
  registerDevice: AuthorizedClient['registerDevice']
  onClose: () => void
  onRegistered: (device: Device) => void
}

function isIPv4(value: string): boolean {
  const octets = value.split('.')
  return octets.length === 4 && octets.every((octet) => (
    /^(?:0|[1-9][0-9]{0,2})$/.test(octet) && Number(octet) <= 255
  ))
}

export function DeviceForm({ registerDevice, onClose, onRegistered }: DeviceFormProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const pendingRequest = useRef<AbortController | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const modal = dialog.current
    modal?.showModal()
    return () => {
      pendingRequest.current?.abort()
      modal?.close()
    }
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pendingRequest.current) return

    const data = new FormData(event.currentTarget)
    const deviceId = String(data.get('device_id') ?? '').trim()
    const name = String(data.get('name') ?? '').trim()
    const ipAddress = String(data.get('ip_address') ?? '').trim()
    const deviceType = String(data.get('device_type') ?? '') as DeviceType

    if (!/^[A-Za-z0-9_-]{1,64}$/.test(deviceId)) {
      setError('Use 1–64 letters, numbers, hyphens, or underscores for the device ID.')
      return
    }
    if (!name || Array.from(name).length > 100 || !deviceTypes.includes(deviceType)) {
      setError('Enter a device name of up to 100 characters and select a device type.')
      return
    }
    if (!isIPv4(ipAddress)) {
      setError('Enter a valid IPv4 address, such as 192.168.80.10.')
      return
    }

    const controller = new AbortController()
    pendingRequest.current = controller
    setBusy(true)
    setError('')
    try {
      const device = await registerDevice({
        device_id: deviceId,
        name,
        device_type: deviceType,
        ip_address: ipAddress,
      }, controller.signal)
      if (!controller.signal.aborted) onRegistered(device)
    } catch (reason) {
      if (controller.signal.aborted) return
      if (reason instanceof ApiError && reason.status === 409) {
        setError('A device already uses this ID. Enter a unique device ID.')
      } else if (reason instanceof ApiError && reason.status === 422) {
        setError('Check the device fields and try again.')
      } else if (reason instanceof ApiError && reason.status === 403) {
        setError('Your account does not have permission to register devices.')
      } else {
        setError('Could not register the device. Check the API connection and try again.')
      }
    } finally {
      pendingRequest.current = null
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return (
    <dialog
      ref={dialog}
      className="device-dialog"
      aria-labelledby="device-form-title"
      onCancel={(event) => {
        event.preventDefault()
        if (!busy) onClose()
      }}
    >
      <form onSubmit={submit}>
        <div className="dialog-heading">
          <div>
            <h2 id="device-form-title">Add Device</h2>
            <p>Register a device in the network inventory.</p>
          </div>
          <button className="icon-button" type="button" onClick={onClose} disabled={busy} aria-label="Close form">×</button>
        </div>
        <fieldset disabled={busy} className="form-fields">
          <label htmlFor="reg-device-id">Device ID</label>
          <input id="reg-device-id" name="device_id" placeholder="RTR-106" maxLength={64} autoFocus required />
          <label htmlFor="reg-name">Device name</label>
          <input id="reg-name" name="name" placeholder="Chennai-Edge-Router" required />
          <label htmlFor="reg-type">Device type</label>
          <select id="reg-type" name="device_type" defaultValue="" required>
            <option value="" disabled>Choose a type</option>
            {deviceTypes.map((type) => <option key={type} value={type}>{deviceTypeLabels[type]}</option>)}
          </select>
          <label htmlFor="reg-ip">IP address</label>
          <input id="reg-ip" name="ip_address" placeholder="192.168.80.10" inputMode="decimal" required />
        </fieldset>
        {error && <p className="form-error" role="alert">{error}</p>}
        <div className="dialog-actions">
          <button type="button" className="button secondary" onClick={onClose} disabled={busy}>Cancel</button>
          <button type="submit" className="button primary" disabled={busy}>{busy ? 'Registering…' : 'Register device'}</button>
        </div>
      </form>
    </dialog>
  )
}
