# NetPulse verification evidence

Author - **Suman Kalyan Sahoo**

## Hands-on 4 structured logging and request tracing

The [API walkthrough](hands-on-4/api-verification.json) verifies the existing endpoints, the request header, and the single saved alert. The [correlated JSON logs](hands-on-4/trace-verification.log) record the three events for the same PATCH.

| Submission item | Recorded result |
| --- | --- |
| Existing endpoints | Swagger lists all eight API operations from Hands-on 3. |
| Request correlation | The PATCH response returns the same request ID as the status change, alert creation, and completion events. |
| Alert persistence | The first status change creates one alert. Repeating it leaves the saved alert count unchanged. |
| Redaction | The [rendered JSON](hands-on-4/redaction.json) contains `"token": "***"` and preserves the sample device ID. |
| Tests | The [pytest output](hands-on-4/pytest.txt) shows the passing suite. The [test-isolation check](hands-on-4/test-isolation.json) records identical live API data and SQLite contents before and after pytest. |
| Git | The terminal records implementation commit `658ff76`. |

[![Swagger UI showing the eight existing NetPulse operations](hands-on-4/swagger-endpoints.png)](hands-on-4/swagger-endpoints.png)

[![PATCH response and JSON events with the same request ID](hands-on-4/request-trace.png)](hands-on-4/request-trace.png)

[![One persisted offline alert before and after the repeated PATCH](hands-on-4/alert-persistence.png)](hands-on-4/alert-persistence.png)

[![Redaction test and actual masked JSON event](hands-on-4/redaction.png)](hands-on-4/redaction.png)

[![Passing Hands-on 4 pytest output](hands-on-4/pytest.png)](hands-on-4/pytest.png)

[![Git output showing the Hands-on 4 implementation commit 658ff76](hands-on-4/git-commit.png)](hands-on-4/git-commit.png)

## Hands-on 3 SQLite persistence

The [Swagger HTTP transcript](hands-on-3/api-verification.json) records all eight operations across two Uvicorn runs against the same SQLite file.

| Submission item | Recorded result |
| --- | --- |
| Swagger API documentation | All eight Hands-on 2 operations remain available with the same response contracts. |
| Two saved devices and summary | Router `RTR-101` and switch `SW-102` are registered and listed. The summary changes from two online to one online and one offline. |
| One offline alert | Repeating the offline update returns the same single alert. The simulated probe leaves the inventory and alerts unchanged. |
| Persistence | The device list, summary, and alert timestamp match after Uvicorn restarts. |
| Tests and rollback | The [pytest output](hands-on-3/pytest.txt) records 15 passing tests. The [runtime verification](hands-on-3/runtime-verification.json) records identical live API responses before and after the tests and after restart. |
| CRUD | The [CRUD demo output](hands-on-3/sqlite-crud-demo.txt) shows all four operations using a temporary SQLite file. |
| Runtime | The [README runtime note](../README.md#python-runtime) explains Uvicorn, FastAPI, ASGI, and WSGI. |
| Git | Implementation commit `f481d70` uses the assignment's commit message. |

### Swagger screenshots

Open an image at full resolution.

[![Swagger UI showing eight operations](hands-on-3/swagger-endpoints.png)](hands-on-3/swagger-endpoints.png)

[![Swagger showing two saved devices](hands-on-3/swagger-devices.png)](hands-on-3/swagger-devices.png)

[![Swagger summary showing both devices online](hands-on-3/swagger-summary-online.png)](hands-on-3/swagger-summary-online.png)

[![Swagger summary showing one online device and one offline device](hands-on-3/swagger-summary.png)](hands-on-3/swagger-summary.png)

[![Swagger showing a single offline alert](hands-on-3/swagger-alerts.png)](hands-on-3/swagger-alerts.png)

[![Swagger response showing the non-mutating simulated probe](hands-on-3/swagger-probe.png)](hands-on-3/swagger-probe.png)

[![Swagger showing both devices after Uvicorn restarted](hands-on-3/swagger-devices-after-restart.png)](hands-on-3/swagger-devices-after-restart.png)

[![Swagger showing the same single alert after Uvicorn restarted](hands-on-3/swagger-alerts-after-restart.png)](hands-on-3/swagger-alerts-after-restart.png)

[![Swagger showing the same device summary after Uvicorn restarted](hands-on-3/swagger-summary-after-restart.png)](hands-on-3/swagger-summary-after-restart.png)

### Terminal output

[![Terminal output showing 15 passing tests](hands-on-3/pytest.png)](hands-on-3/pytest.png)

[![Terminal output showing Hands-on 3 implementation commit f481d70](hands-on-3/git-commit.png)](hands-on-3/git-commit.png)

## Hands-on 2 in-memory milestone

The earlier [HTTP transcript](api-verification.json) records the in-memory implementation and confirms its data cleared on restart. Its [pytest output](pytest.txt) records nine passing tests. The [async demo output](async-probe-demo.txt) shows identical results from sequential and concurrent runs. See the [Git commit history](https://github.com/sumasaho/Capstone_Project_1/commits/main/) for both milestones.

[![Hands-on 2 Swagger endpoints](swagger-endpoints.png)](swagger-endpoints.png)

[![Hands-on 2 Swagger router registration](swagger-register-router.png)](swagger-register-router.png)

[![Hands-on 2 Swagger switch registration](swagger-register-switch.png)](swagger-register-switch.png)

[![Hands-on 2 Swagger inventory](swagger-devices.png)](swagger-devices.png)

[![Hands-on 2 Swagger summary with two devices online](swagger-summary-online.png)](swagger-summary-online.png)

[![Hands-on 2 Swagger summary with one offline device](swagger-summary.png)](swagger-summary.png)

[![Hands-on 2 Swagger offline alert](swagger-alerts.png)](swagger-alerts.png)

[![Hands-on 2 simulated probe](swagger-probe.png)](swagger-probe.png)

[![Hands-on 2 async probe demo](async-probe-demo.png)](async-probe-demo.png)

[![Hands-on 2 pytest result](pytest.png)](pytest.png)
