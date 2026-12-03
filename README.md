# NetPulse - Network Monitoring Architecture

Author - **Suman Kalyan Sahoo**

NetPulse is a FastAPI backend for registering routers, switches, and servers, tracking their reported status, and recording an alert when a device goes from online to offline. Hands-on 3 stores devices and alerts in SQLite. Inventory, status, and alert history survive a Uvicorn restart.

## Run locally

Use Python 3.11 or later. Run these commands from the project root.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

On Windows PowerShell, use `py -m venv .venv` and `.venv\Scripts\Activate.ps1` for the first two commands.

At startup, the app creates or opens `netpulse.db` in the working directory. Run Uvicorn from this directory to reuse saved data. The database and its SQLite sidecar files are Git-ignored.

Open [Swagger UI](http://127.0.0.1:8000/docs) to execute requests. The [OpenAPI document](http://127.0.0.1:8000/openapi.json) describes the request and response schemas.

| Method | Path | Success | Purpose |
| --- | --- | --- | --- |
| POST | `/devices` | `201 Created` | Register a device. A duplicate ID returns `409`. |
| GET | `/devices` | `200 OK` | List saved devices in registration order. |
| GET | `/devices/summary` | `200 OK` | Return total, online, and offline counts and sorted unique device types. |
| GET | `/devices/{device_id}` | `200 OK` | Retrieve one device. An unknown ID returns `404`. |
| PATCH | `/devices/{device_id}/status` | `200 OK` | Update a device's status. An unknown ID returns `404`. |
| GET | `/devices/{device_id}/probe` | `200 OK` | Simulate a probe for an existing device. An unknown ID returns `404`. |
| GET | `/alerts` | `200 OK` | List saved offline alerts with UTC timestamps. |
| GET | `/health` | `200 OK` | Return `{"status":"ok"}`. |

Status defaults to `online` on registration. Invalid status, device type, or IPv4 address returns `422`.

## Verify persistence in Swagger UI

1. With an empty lab database, open **POST /devices**, select **Try it out**, and submit each request separately. Expect `201 Created` for both. If these IDs already exist, use fresh IDs and compare the change in counts against your existing inventory.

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

2. Execute **GET /devices** and **GET /devices/{device_id}** to read the saved records. **GET /devices/summary** reports two online devices and types `["router", "switch"]` for the empty-start walkthrough.
3. In **PATCH /devices/{device_id}/status**, enter `RTR-101` and submit `{"status":"offline"}`. The summary now reports one online and one offline device. **GET /alerts** shows one new alert. Repeating the offline PATCH leaves the alert list unchanged.
4. Execute **GET /devices/{device_id}/probe** for `RTR-101`. The response returns `{"device_id":"RTR-101","reachable":true,"simulated":true}`. The router stays offline and the alert list is unchanged.
5. Stop and restart Uvicorn from the same project root. Repeat **GET /devices**, **GET /devices/summary**, and **GET /alerts**. The original records, counts, and alert timestamp are still present.

Registering a device with an initial `offline` status creates zero alerts. Setting a device back to `online` allows a later change to `offline` to create a new alert.

## Architecture

```mermaid
flowchart LR
    HTTP[HTTP request] --> R[FastAPI routes]
    R --> S[DeviceService]
    S --> C[DeviceRepository protocol]
    C --> D[SQLAlchemy repository]
    D --> T[Request session]
    T --> DB[(SQLite)]
    S --> E[Offline alert event]
    E --> C
    R --> P[Async probe simulation]
```

- **Service** enforces unique IDs and the online-to-offline alert rule. It builds summaries from a repository list using a dictionary and a set. FastAPI's centralized handlers map domain errors to `409` and `404`.
- **Repository** implements the existing `DeviceRepository` contract. It stages the device update and alert together, and SQLite serializes writes so overlapping offline updates produce one alert.
- **Session** belongs to the request. Its function-scoped dependency commits successful work before the response is sent, rolls back on error, and always closes the session. This lets a status change and its alert succeed or fail together.

The repository contract exposes `atomic()`, `add_device()`, `list_devices()`, `get_device()`, `update_status()`, `save_alert()`, and `list_alerts()`. The Hands-on 2 in-memory implementation remains available to the original service tests.

## Python runtime

Uvicorn is the **ASGI server** and FastAPI is the **ASGI application**. ASGI lets the simulated probe await its I/O delay while the event loop handles other requests. FastAPI runs the synchronous SQLAlchemy handlers and the probe's synchronous device lookup in worker threads. WSGI is the older synchronous interface for handing an HTTP request to a Python application and returning a response. [ASGI introduction](https://asgi.readthedocs.io/en/latest/introduction.html) · [FastAPI dependency documentation](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)

## Tests and demos

Run these commands from the project root.

```sh
python -m pytest -q
python -m examples.sqlite_crud_demo
python -m examples.async_probe_demo
```

The SQLite tests use temporary files, including the rollback test that flushes both writes and raises an exception before commit. The CRUD demo creates, reads, updates, and deletes a sample device in a temporary SQLite database. The public API exposes create, read, and status update operations. The async demo compares sequential and concurrent simulated probes.

## Submission evidence

Open an image to view it at full resolution. The [evidence README](evidence/README.md) includes the full Swagger walkthrough, the HTTP and terminal transcripts, the test-isolation check, and the earlier Hands-on 2 evidence.

[![Swagger UI showing the eight NetPulse endpoints](evidence/hands-on-3/swagger-endpoints.png)](evidence/hands-on-3/swagger-endpoints.png)

[![Swagger showing a saved router and switch](evidence/hands-on-3/swagger-devices.png)](evidence/hands-on-3/swagger-devices.png)

[![Swagger summary showing two devices with one offline](evidence/hands-on-3/swagger-summary.png)](evidence/hands-on-3/swagger-summary.png)

[![Swagger showing one offline alert after the repeated status update](evidence/hands-on-3/swagger-alerts.png)](evidence/hands-on-3/swagger-alerts.png)

[![Swagger showing the same devices after Uvicorn restarted](evidence/hands-on-3/swagger-devices-after-restart.png)](evidence/hands-on-3/swagger-devices-after-restart.png)

[![Swagger showing the same alert and timestamp after Uvicorn restarted](evidence/hands-on-3/swagger-alerts-after-restart.png)](evidence/hands-on-3/swagger-alerts-after-restart.png)

[![Terminal output showing 15 passing tests](evidence/hands-on-3/pytest.png)](evidence/hands-on-3/pytest.png)

[![Terminal output showing Hands-on 3 implementation commit f481d70](evidence/hands-on-3/git-commit.png)](evidence/hands-on-3/git-commit.png)
