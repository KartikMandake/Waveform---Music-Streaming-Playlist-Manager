import asyncio
import json
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

from waveform.core.logging import JsonFormatter
from waveform.core.privacy import retention_loop
from waveform.core.telemetry import SafeLogExporter
from waveform.mood.parser import LocalMoodParser, MoodService


def test_trace_export_does_not_include_transcripts_or_exception_attributes(caplog):
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(SafeLogExporter()))
    logger = logging.getLogger('waveform.traces')
    logger.addHandler(caplog.handler)  # Application logging intentionally stops propagation.
    try:
        with caplog.at_level(logging.INFO, logger='waveform.traces'):
            with provider.get_tracer('test').start_as_current_span('db.SELECT') as span:
                span.set_attribute('private_text', 'PRIVATE_MOOD_SENTINEL')
            record = next(record for record in caplog.records if record.name == 'waveform.traces')
            output = JsonFormatter().format(record)
    finally:
        logger.removeHandler(caplog.handler)
        provider.shutdown()
    assert 'PRIVATE_MOOD_SENTINEL' not in output
    payload = json.loads(output)
    assert payload['operation'] == 'db.SELECT'
    assert len(payload['trace_id']) == 32 and len(payload['span_id']) == 16


@pytest.mark.asyncio
async def test_retention_recovers_from_database_failure_and_stops_on_cancel(monkeypatch):
    import waveform.core.privacy as module
    sweep = AsyncMock(side_effect=[ConnectionError('private connection details'), 2])
    monkeypatch.setattr(module, 'sweep_moods', sweep)
    calls = 0
    async def sleep(seconds):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise asyncio.CancelledError()
    monkeypatch.setattr(module.asyncio, 'sleep', sleep)
    with pytest.raises(asyncio.CancelledError):
        await retention_loop(SimpleNamespace(settings=SimpleNamespace(retention_interval_seconds=60)))
    assert sweep.await_count == 2


@pytest.mark.asyncio
async def test_provider_recovers_after_circuit_cooldown(monkeypatch):
    import waveform.mood.parser as module
    clock = [10.0]
    monkeypatch.setattr(module.time, 'monotonic', lambda: clock[0])
    local = LocalMoodParser(lambda: None)
    expected = await local.parse('calming')
    remote = SimpleNamespace(parse=AsyncMock(side_effect=[ValueError('schema failure'), expected]))
    service = MoodService(local, remote, cooldown=30)
    assert (await service.parse('calming'))[2] is True
    assert (await service.parse('calming'))[2] is True
    assert remote.parse.await_count == 1
    clock[0] = 41
    mood, provider, degraded = await service.parse('calming')
    assert mood == expected and provider == 'gemini' and degraded is False
    assert remote.parse.await_count == 2
