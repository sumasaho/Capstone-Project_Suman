import asyncio

from app.services.probe import simulate_device_probe


def test_simulated_probe_returns_device_id_and_flags() -> None:
    assert asyncio.run(simulate_device_probe("RTR-101")) == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }
