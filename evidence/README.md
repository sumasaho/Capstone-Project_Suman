# NetPulse verification evidence

The [HTTP transcript](api-verification.json) records actual responses from a local Uvicorn process. The [test output](pytest.txt) records the result of `python -m pytest -q`.

| Submission item | Evidence |
| --- | --- |
| Six Swagger operations | The [Swagger screenshot](swagger-endpoints.png) shows all six endpoints. The transcript's `openapi_operations` lists the operations and response codes. |
| Successful registration | The first `POST /devices` returns `201` with the `RTR-101` device. |
| Exactly one alert | The `After first offline update` and `After repeated offline update` responses contain the same single alert. |
| Passing service tests | `pytest.txt` shows six passing tests. |
| Layer responsibilities | The [architecture section](../README.md#architecture) describes the route, service, repository, and event modules. |

The transcript also records empty device and alert lists after restarting Uvicorn, a registration with an initial offline status that produces zero alerts, and the result of eight concurrent updates to offline.
