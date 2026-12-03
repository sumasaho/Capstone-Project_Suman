# NetPulse - Network Monitoring Architecture

Author - **Suman Kalyan Sahoo**

NetPulse is a FastAPI backend for registering routers, switches, and servers, tracking their reported status, and recording an alert when a device goes from online to offline. SQLite preserves devices and alerts across Uvicorn restarts. The React dashboard registers and filters devices and visualizes SQLite analytics from the live API. Structured JSON logs connect request and service events through `X-Request-ID`.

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
| GET | `/analytics/devices` | `200 OK` | Return grouped device totals, alert counts, repeated alerts, and latest alerts. |
| GET | `/health` | `200 OK` | Return `{"status":"ok"}`. |

Status defaults to `online` on registration. Invalid status, device type, or IPv4 address returns `422`.

## Run the React dashboard

With FastAPI running, use another terminal from the project root.

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
npm run build
```

Open [the dashboard](http://127.0.0.1:5173/). Vite proxies `/api/` to FastAPI on port 8000. Set `NETPULSE_API_TARGET` when using a different backend port. The dashboard shows full-inventory totals and sends the search and filters to the backend. Add Device uses the existing registration endpoint. Registration requires an ID, name, device type, and IPv4 address. Status defaults to online.

`GET /devices` accepts `status`, `device_type`, `search`, `limit`, and `offset`. Search matches names and IP addresses case-insensitively. Filters combine before results are ordered by device ID and paginated. An omitted limit and offset returns all matches. Offset alone uses a page size of 20. Limits must be 1–100 and offsets must be nonnegative.

## Seed data and inspect SQLite analytics

Run these from the project root. Both seeds skip records they previously created.

```sh
python scripts/seed_devices.py
python scripts/seed_alerts.py
python scripts/inspect_analytics.py
```

The device seed contains the 15 assignment records. The alert seed backs up SQLite before inserting four marked demo alerts. To remove those specific alerts, run `python scripts/seed_alerts.py --cleanup`. Cleanup also makes a backup first. Both commands preserve learner devices and alerts.

Analytics uses `GROUP BY` for device and status totals, a left join to retain devices without alerts, an inner join and `HAVING COUNT(*) > 1` for repeated alerts, and a ranked subquery to find the latest alert per device. The query plan uses the device primary-key index, an automatic SQLite join index, and temporary grouping or ordering structures. The current lab data fits those existing access paths.

## Trace an offline alert

1. In Swagger UI, open **POST /devices** and register a fresh router. If `RTR-401` is already present, choose an unused ID and use it throughout the walkthrough.

   ```json
   {
     "device_id": "RTR-401",
     "name": "Branch Router",
     "device_type": "router",
     "ip_address": "192.168.10.41",
     "status": "online"
   }
   ```

2. Change it to `offline` and send a request ID. Curl prints the response headers and body.

   ```sh
   curl -i -X PATCH 'http://127.0.0.1:8000/devices/RTR-401/status' \
     -H 'Content-Type: application/json' \
     -H 'X-Request-ID: lab-trace-401' \
     -d '{"status":"offline"}'
   ```

   In PowerShell, run the same request and read the response header.

   ```powershell
   $response = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/devices/RTR-401/status' `
     -Method Patch -Headers @{'X-Request-ID'='lab-trace-401'} `
     -ContentType 'application/json' -Body '{"status":"offline"}'
   $response.Headers['X-Request-ID']
   ```

3. Verify the `200` response includes `X-Request-ID: lab-trace-401`. Find that value in the console and check the `device_status_changed`, `offline_alert_created`, and `request_completed` events.
4. Call **GET /alerts** and check for one new alert for the router. Repeat the offline PATCH and check that the same alert is still the only one for that device. **GET /devices/summary** still reflects the saved inventory, and **GET /devices/{device_id}/probe** leaves the status and alerts unchanged.
5. Request an unknown device to see a `404` and a `device_not_found` warning with the same ID as its completion event.

   ```sh
   curl -i 'http://127.0.0.1:8000/devices/unknown-404' -H 'X-Request-ID: lab-trace-301'
   ```

Registering a device with an initial `offline` status creates zero alerts. Returning a device to `online` allows a later offline transition to create a new alert.

## Structured logging

`request_id` identifies the HTTP request across its response and log events. A supplied `X-Request-ID` is accepted if it contains 1–64 ASCII letters, digits, underscores, or hyphens. NetPulse generates a 32-character hex ID when the header is absent or invalid. `device_id` identifies the saved asset and can appear across many requests.

Application events go to stdout as one JSON object per line. Each event includes `event`, `level`, and an ISO UTC `timestamp`. Request events add `request_id`. Device events include a safe `device_id`, and `request_completed` includes `method`, `path`, `status_code`, and `duration_ms`.

| Level | Examples |
| --- | --- |
| INFO | Registration requested, device registered, status changed, offline alert created, and request completed. |
| WARNING | Known domain errors such as a missing device or duplicate ID. The warning includes `error_type`. |
| ERROR | Unexpected errors. The application logs the exception type and stack locations. |

Use the final `request_completed.status_code` to confirm the request outcome. Business events record progress as changes are staged. The request-scoped session commits successful writes before the response is sent.

NetPulse logs a route template when available and omits query strings and request bodies from its JSON events. The redaction processor masks the values of top-level `password`, `token`, `api_key`, `authorization`, and `secret` fields regardless of case. Treat it as a fallback and keep credentials, personal data, entire payloads, and nested sensitive objects out of logs. Uvicorn also emits its own plain-text diagnostics. Add `--no-access-log` to suppress its access lines. [structlog context variables](https://www.structlog.org/en/stable/contextvars.html) · [structlog and Python logging](https://www.structlog.org/en/stable/standard-library.html)

## Architecture

```mermaid
flowchart LR
    HTTP[HTTP request] --> M[Request tracing middleware]
    M --> R[FastAPI routes]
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

The tests use temporary SQLite files and cover request IDs, JSON logs, log redaction, the one-alert rule, and rollback of both writes after a failure. The CRUD demo creates, reads, updates, and deletes a sample device in a temporary SQLite database. The public API exposes create, read, and status update operations. The async demo compares sequential and concurrent simulated probes.

## Submission evidence

Open an image at full resolution. The [evidence README](evidence/README.md) also links to the complete transcripts, test-isolation check, and Hands-on 2 and 3 evidence.

[![Swagger UI showing the eight existing endpoints](evidence/hands-on-4/swagger-endpoints.png)](evidence/hands-on-4/swagger-endpoints.png)

[![PATCH response and JSON events linked by the same request ID](evidence/hands-on-4/request-trace.png)](evidence/hands-on-4/request-trace.png)

[![One persisted offline alert after a repeated PATCH](evidence/hands-on-4/alert-persistence.png)](evidence/hands-on-4/alert-persistence.png)

[![The JSON redaction test masking the fake token](evidence/hands-on-4/redaction.png)](evidence/hands-on-4/redaction.png)

[![Passing Hands-on 4 pytest result](evidence/hands-on-4/pytest.png)](evidence/hands-on-4/pytest.png)

[![Git output showing the Hands-on 4 implementation commit 658ff76](evidence/hands-on-4/git-commit.png)](evidence/hands-on-4/git-commit.png)
