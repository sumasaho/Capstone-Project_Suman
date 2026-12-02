import asyncio
from pprint import pprint
from time import perf_counter

from app.services.probe import simulate_device_probe


async def main() -> None:
    device_ids = ("RTR-101", "SW-102", "SRV-103")

    started_at = perf_counter()
    sequential_results = [await simulate_device_probe(device_id) for device_id in device_ids]
    sequential_seconds = perf_counter() - started_at

    started_at = perf_counter()
    concurrent_results = await asyncio.gather(
        *(simulate_device_probe(device_id) for device_id in device_ids)
    )
    concurrent_seconds = perf_counter() - started_at

    print(f"Sequential probes ({sequential_seconds:.3f} seconds)")
    pprint(sequential_results, sort_dicts=False)
    print(f"\nConcurrent probes ({concurrent_seconds:.3f} seconds)")
    pprint(concurrent_results, sort_dicts=False)


if __name__ == "__main__":
    asyncio.run(main())
