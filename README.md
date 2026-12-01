# NetPulse - Network Monitoring Architecture

Author - **Suman Kalyan Sahoo**

NetPulse is a FastAPI lab for registering routers, switches, and servers, tracking their reported status, and recording an alert when a device goes offline. It runs as one process and keeps its data in memory. It does not probe devices. Restarting the process clears all devices and alerts.

## Run locally

Use Python 3.11 or later. From the project root, create a virtual environment and start the server.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

On Windows PowerShell, use `py -m venv .venv` and `.venv\Scripts\Activate.ps1` for the first two commands. In VS Code, use **Python: Select Interpreter** to choose the interpreter in `.venv`.

Open [Swagger UI](http://127.0.0.1:8000/docs) or the [OpenAPI document](http://127.0.0.1:8000/openapi.json). FastAPI builds the OpenAPI document from route declarations, Pydantic schemas, status codes, and documented error responses. Swagger UI reads that document to display examples and send requests.

![NetPulse Swagger UI showing all six API endpoints](evidence/swagger-endpoints.png)

| Method | Path | Success | Purpose |
| --- | --- | --- | --- |
| POST | `/devices` | `201 Created` | Register a device. A duplicate ID returns `409`. |
| GET | `/devices` | `200 OK` | List registered devices. |
| GET | `/devices/{device_id}` | `200 OK` | Retrieve one device. A missing ID returns `404`. |
| PATCH | `/devices/{device_id}/status` | `200 OK` | Update a device's status. A missing ID returns `404`. |
| GET | `/alerts` | `200 OK` | List offline alerts with UTC timestamps. |
| GET | `/health` | `200 OK` | Return `{"status":"ok"}`. |

Device types are `router`, `switch`, and `server`. Status is `online` or `offline` and defaults to `online` on registration. Invalid request data, including an invalid IPv4 address, returns `422`.

## Verify the offline alert in Swagger UI

1. Start with a fresh server. Expand **POST /devices**, select **Try it out**, and execute this request. Expect HTTP `201`.

   ```json
   {
     "device_id": "RTR-101",
     "name": "Branch Router",
     "device_type": "router",
     "ip_address": "192.168.10.1",
     "status": "online"
   }
   ```

2. Expand **PATCH /devices/{device_id}/status**. Enter `RTR-101` as the path parameter and execute `{"status":"offline"}`. Expect HTTP `200` with status `offline`.
3. Execute **GET /alerts** and check for one `RTR-101` alert with a UTC timestamp. Repeat the PATCH and then GET again. The same alert remains the only entry. Repeating the registration returns HTTP `409`.

Registering a device with an initial `offline` status creates zero alerts. Setting a device back to `online` allows a later change to `offline` to create a new alert.

## Architecture

```mermaid
flowchart LR
    HTTP[HTTP request] --> R[FastAPI routes]
    R --> S[Device service]
    S --> D[Device repository]
    S --> E[Offline alert event]
    E --> D
    D --> M[In-memory devices and alerts]
```

- **Routes** validate HTTP requests, return response models, and translate domain errors into `404` and `409`.
- **Service** enforces unique IDs, handles missing devices, and detects changes from `online` to `offline`.
- **Repository** owns the device dictionary and alert list. It returns copies and uses a lock to serialize the reads and writes that make up a status transition.
- **Event** builds the alert message, assigns a UTC timestamp, and saves it through the repository.

These modules run together as one deployable ASGI application. `app/main.py` wires a single repository instance into the service for all device and alert routes. A future database repository can implement the same `DeviceRepository` interface and use a transaction for `atomic()`. The composition in `app/main.py` would change while the service retains the same rules.

## Tests and submission evidence

Run the six isolated service tests from the project root.

```sh
python -m pytest -q
```

The [submission evidence](evidence/) records the six OpenAPI operations, the successful registration, both offline updates, the single alert, and the pytest result.
