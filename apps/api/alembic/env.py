import asyncio
from alembic import context
from sqlalchemy import text
from waveform.core.engine import database_engine
from waveform.core.config import get_settings
from waveform.core.database import Base
from waveform.catalog import models  # Register catalog metadata for migrations.
from waveform.auth import models as auth_models
from waveform.library import models as library_models
from waveform.history import models as history_models
from waveform.mood import models as mood_models

target_metadata = Base.metadata


def run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def online():
    engine = database_engine(get_settings().database_url.get_secret_value())
    try:
        async with engine.connect() as connection:
            # Session lock spans Alembic transactions. Retry boundedly during overlapping deploys.
            for attempt in range(60):
                if await connection.scalar(text("SELECT pg_try_advisory_lock(72866101)")):
                    break
                await connection.rollback()
                await asyncio.sleep(1)
            else:
                raise RuntimeError("Another deployment holds the migration lock")
            await connection.commit()
            try:
                await connection.run_sync(run_migrations)
            finally:
                await connection.rollback()
                await connection.execute(text("SELECT pg_advisory_unlock(72866101)"))
                await connection.commit()
    finally:
        await engine.dispose()


if context.is_offline_mode():
    context.configure(url=get_settings().database_url.get_secret_value(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(online())
