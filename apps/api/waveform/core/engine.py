"""Accept provider PostgreSQL URLs without weakening TLS validation."""
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine


def database_engine(secret, **kwargs):
    url = make_url(secret)
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+asyncpg")
    query = dict(url.query)
    sslmode = query.pop("sslmode", None)
    if sslmode:
        # Render's external endpoint requires TLS. Validate certificates/hostname.
        query["ssl"] = "verify-full" if sslmode in ("require", "verify-ca", "verify-full") else sslmode
    return create_async_engine(url.set(query=query), hide_parameters=True, **kwargs)
