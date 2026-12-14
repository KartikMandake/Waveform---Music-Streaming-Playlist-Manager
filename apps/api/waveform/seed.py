"""Idempotent original catalog seed; useful from PowerShell or `make seed`."""
import argparse
import asyncio
import json
import time

from waveform.catalog.ingestion import enqueue_catalog, ingestion_status
from waveform.core.config import get_settings
from waveform.core.resources import Resources


async def seed(wait=False, timeout=240, repair=False):
    resources = Resources(get_settings())
    try:
        result = await enqueue_catalog(resources, repair=repair)
        print(json.dumps(result), flush=True)
        if wait:
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                status = await ingestion_status(resources)
                if status["status"] == "ready":
                    print(json.dumps({"status": "ready", "tracks": status["ready_count"]}), flush=True)
                    return
                if any(job["status"] == "failed" and job["attempts"] >= 3 for job in status["jobs"]):
                    raise RuntimeError("Catalog ingestion failed; inspect the worker logs and retry seed --repair")
                await asyncio.sleep(2)
            raise TimeoutError("Catalog is still preparing; check GET /catalog/status")
    finally:
        await resources.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--repair", action="store_true", help="Verify existing objects and repair missing generated media")
    arguments = parser.parse_args()
    asyncio.run(seed(arguments.wait, arguments.timeout, arguments.repair))
