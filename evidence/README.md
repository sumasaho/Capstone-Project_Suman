# NetPulse verification evidence

Author - **Suman Kalyan Sahoo**

The [HTTP transcript](api-verification.json) records responses from local Uvicorn processes. It covers all eight API operations, duplicate and missing IDs, invalid status, unchanged device status and alerts after the probe, and empty in-memory storage after a restart.

| Submission item | Recorded result |
| --- | --- |
| Swagger API documentation | Eight operations, including the device summary and simulated probe. |
| Two registered devices | Router `RTR-101` and switch `SW-102` both return `201` on registration. The inventory lists both devices. |
| Device summary | Two devices and sorted types `["router", "switch"]`. Counts change from two online to one online and one offline. |
| One offline alert | Repeating the offline update returns the same single alert. Eight concurrent offline updates also create one alert in a separate run. |
| Simulated probe | The probe returns `reachable: true` and `simulated: true`. The stored router status and alert list are identical before and after the request. |
| Domain errors and validation | Duplicate ID returns `409`, missing ID returns `404`, and invalid status returns `422`. |
| Async demo | Both runs return the same three results. The [terminal output](async-probe-demo.txt) records the elapsed times. |
| Tests | The [pytest output](pytest.txt) shows nine passing tests. |
| Restart and Git | The transcript's `restart` section records the empty lists and zero counts. See the [restart note](../README.md#in-memory-reset) and [Git commit history](https://github.com/sumasaho/Capstone_Project_1/commits/main/). |

## Swagger screenshots

Open any image at full resolution.

[![Swagger UI showing the summary and simulated probe operations](swagger-endpoints.png)](swagger-endpoints.png)

[![Swagger response showing 201 Created for RTR-101](swagger-register-router.png)](swagger-register-router.png)

[![Swagger response showing 201 Created for SW-102](swagger-register-switch.png)](swagger-register-switch.png)

[![Swagger response showing both registered devices](swagger-devices.png)](swagger-devices.png)

[![Swagger summary showing both devices online](swagger-summary-online.png)](swagger-summary-online.png)

[![Swagger response showing one online device and one offline device](swagger-summary.png)](swagger-summary.png)

[![Swagger response showing a single offline alert](swagger-alerts.png)](swagger-alerts.png)

[![Swagger response showing a successful simulated probe for RTR-101](swagger-probe.png)](swagger-probe.png)

## Terminal output

[![Actual async demo output for three sequential and three concurrent probes](async-probe-demo.png)](async-probe-demo.png)

[![Actual pytest output showing nine passing tests](pytest.png)](pytest.png)
