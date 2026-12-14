"""Run the cloud ingestion consumer on the operator's laptop, then exit."""
import argparse
import asyncio
from contextlib import suppress

from arq.worker import create_worker
from waveform.seed import seed
from waveform_worker.settings import WorkerSettings


async def ingest(timeout):
    # Object verification is idempotent; repair restores jobs lost with a volatile broker.
    worker = create_worker(WorkerSettings, handle_signals=False, max_jobs=1,
                           health_check_key='waveform:operator:health')
    task = asyncio.create_task(worker.async_run())
    operation = asyncio.create_task(seed(wait=True, timeout=timeout, repair=True))
    try:
        done, _ = await asyncio.wait({task, operation}, return_when=asyncio.FIRST_COMPLETED)
        if task in done:
            await task
            raise RuntimeError('Ingestion consumer stopped before catalog verification')
        await operation
    finally:
        operation.cancel()
        with suppress(asyncio.CancelledError):
            await operation
        await worker.close()
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--timeout', type=int, default=1800)
    args = parser.parse_args()
    asyncio.run(ingest(args.timeout))
