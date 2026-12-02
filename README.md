# NetPulse - Network Monitoring Architecture

Author - **Suman Kalyan Sahoo**

NetPulse is a FastAPI backend for registering routers, switches, and servers, tracking their reported status, and recording an alert when a device goes from online to offline. Hands-on 2 adds an inventory summary, centralized domain error handling, and a simulated asynchronous device probe.

## In-memory reset

NetPulse stores devices and alerts in memory. Restarting Uvicorn clears the inventory and alerts and resets the summary counts to zero.

## Run locally

Use Python 3.11 or later. From the project root, create a virtual environment and start the server.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

On Windows PowerShell, use `py -m venv .venv` and `.venv\Scripts\Activate.ps1` for the first two commands.

Open [Swagger UI](http://127.0.0.1:8000/docs) to execute requests or download the [OpenAPI document](http://127.0.0.1:8000/openapi.json).

| Method | Path | Success | Purpose |
| --- | --- | --- | --- |
| POST | `/devices` | `201 Created` | Register a device. A duplicate ID returns `409`. |
| GET | `/devices` | `200 OK` | List registered devices. |
| GET | `/devices/summary` | `200 OK` | Return total, online, and offline counts and sorted unique device types. |
| GET | `/devices/{device_id}` | `200 OK` | Retrieve one device. An unknown ID returns `404`. |
| PATCH | `/devices/{device_id}/status` | `200 OK` | Update a device's status. An unknown ID returns `404`. |
| GET | `/devices/{device_id}/probe` | `200 OK` | Simulate a probe for an existing device. An unknown ID returns `404`. |
| GET | `/alerts` | `200 OK` | List offline alerts with UTC timestamps. |
| GET | `/health` | `200 OK` | Return `{"status":"ok"}`. |

Status defaults to `online` on registration. Invalid status, device type, or IPv4 address returns `422`.

## Verify the workflow in Swagger UI

1. Start with a fresh server. In **POST /devices**, select **Try it out** and execute each request separately. Both return `201 Created`.

   ```json
   {
     "device_id": "RTR-101",
     "name": "Branch Router",
     "device_type": "router",
     "ip_address": "192.168.10.1",
     "status": "online"
   }
   ```

   ```json
   {
     "device_id": "SW-102",
     "name": "Floor Switch",
     "device_type": "switch",
     "ip_address": "192.168.10.2",
     "status": "online"
   }
   ```

2. Execute **GET /devices/summary**. Expect two devices, both online, with device types `["router", "switch"]`.
3. In **PATCH /devices/{device_id}/status**, enter `RTR-101` and execute `{"status":"offline"}`. The summary now reports one online and one offline device.
4. Execute **GET /alerts**. Repeat the offline PATCH and check the alerts again. The same single alert remains.
5. Execute **GET /devices/{device_id}/probe** for `RTR-101`. Expect `{"device_id":"RTR-101","reachable":true,"simulated":true}`. The simulated result is independent of reported status. The router stays offline and the alert list still contains one entry.

Registering a device with an initial `offline` status creates zero alerts. Setting a device back to `online` allows a later change to `offline` to create a new alert.

## Architecture

```mermaid
flowchart LR
    HTTP[HTTP request] --> R[FastAPI routes]
    R --> S[Device service]
    S --> C[DeviceRepository protocol]
    C --> D[In-memory repository]
    S --> E[Offline alert event]
    E --> C
    R --> P[Async probe simulation]
    S -. Domain errors .-> H[FastAPI exception handlers]
```

- **Routes** validate requests, return response models, and await the simulated probe. Central handlers in `app/main.py` map domain errors to `409` and `404`.
- **Service** enforces unique IDs, detects transitions to offline, and builds the summary from a repository snapshot using a list, dictionary, and set.
- **Repository** owns the device dictionary and alert list. It returns copies and locks the status transition and alert write to prevent duplicate alerts.
- **Probe** uses `asyncio.sleep(0.2)` for a deterministic I/O delay. The API and the demo share this function.

The repository contract exposes `add_device()`, `list_devices()`, `get_device()`, `update_status()`, `save_alert()`, and `list_alerts()`. The service uses `atomic()` to group operations that must run under the same lock.

## Tests and async demo

Run both commands from the project root. The isolated tests cover summaries, domain exceptions, alerts, and the probe. The demo prints the same three results for sequential and concurrent execution, along with the elapsed time for each run.

```sh
python -m pytest -q
python -m examples.async_probe_demo
```

## Submission evidence

Open an image to view it at full resolution. The [evidence README](evidence/README.md) links the raw API transcript, test output, async demo output, and Git commit history.

[![Swagger UI showing the summary and simulated probe operations](evidence/swagger-endpoints.png)](evidence/swagger-endpoints.png)

[![Swagger response showing both registered devices](evidence/swagger-devices.png)](evidence/swagger-devices.png)

[![Swagger response showing one online device and one offline device](evidence/swagger-summary.png)](evidence/swagger-summary.png)

[![Swagger response showing a single offline alert](evidence/swagger-alerts.png)](evidence/swagger-alerts.png)

[![Swagger response showing a successful simulated probe for RTR-101](evidence/swagger-probe.png)](evidence/swagger-probe.png)

See the [registration and initial summary screenshots](evidence/README.md#swagger-screenshots) for both `201 Created` responses and the summary before the offline update.

[![Actual async demo output for three sequential and three concurrent probes](evidence/async-probe-demo.png)](evidence/async-probe-demo.png)

[![Actual pytest output showing nine passing tests](evidence/pytest.png)](evidence/pytest.png)
