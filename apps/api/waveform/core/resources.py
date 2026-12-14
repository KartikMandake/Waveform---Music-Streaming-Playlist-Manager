import asyncio
from redis.asyncio import ConnectionPool
from waveform.core.engine import database_engine

from waveform.core.config import Settings
from waveform.core.storage import create_storage_client
from waveform.core.rate_limit import RateLimiter
from waveform.mood.parser import GeminiMoodParser, LocalMoodParser, MoodService
from waveform.recommend.embedding import get_embedding_provider
from waveform.core.telemetry import provider, trace_database, TracedRedis


class Resources:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.telemetry = provider(settings.otel_endpoint)
        self.tracer = self.telemetry.get_tracer("waveform")
        self.database = database_engine(
            settings.database_url.get_secret_value(), pool_pre_ping=True, pool_size=3, max_overflow=2,
            connect_args={"timeout": 2 if settings.environment == 'local' else 10},
        )
        trace_database(self.database,self.tracer)
        self.redis = TracedRedis(connection_pool=ConnectionPool.from_url(
            settings.redis_url.get_secret_value(), socket_connect_timeout=2, socket_timeout=2, max_connections=12), tracer=self.tracer)
        self.storage = create_storage_client(settings)
        self.rate_limiter = RateLimiter(settings.ai_requests_per_minute)
        self.inference_slots = asyncio.Semaphore(settings.inference_concurrency)
        from waveform.auth.oidc import OIDCProvider
        self.oidc = OIDCProvider(settings)
        local_parser = LocalMoodParser(lambda: get_embedding_provider(settings.model_directory))
        self.mood_parser = MoodService(local_parser, GeminiMoodParser(settings) if settings.gemini_api_key.get_secret_value() else None,timeout=settings.llm_timeout_seconds)

    async def close(self):
        await self.redis.aclose()
        await self.redis.connection_pool.disconnect()
        await self.database.dispose()
        self.storage.close()
        self.telemetry.shutdown()
