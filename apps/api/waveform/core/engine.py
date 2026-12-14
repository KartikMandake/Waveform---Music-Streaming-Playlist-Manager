"""Accept provider PostgreSQL URLs without weakening TLS validation."""
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine


def database_engine(secret, **kwargs):
    url = make_url(secret)
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+asyncpg")
    if url.host and url.host.endswith('.neon.tech') and '-pooler.' in url.host:
        raise ValueError('Use a direct Neon database URL: startup migrations and ingestion require session advisory locks')
    query = dict(url.query)
    channel_binding = query.pop("channel_binding", None)
    sslmode = query.pop("sslmode", None)
    if channel_binding not in (None, "disable", "prefer", "require"):
        raise ValueError('Unsupported database channel_binding mode')
    if channel_binding in ("prefer", "require"):
        # asyncpg does not accept libpq's channel_binding option. Neon documents
        # verified TLS as the alternative; always require certificate + hostname checks.
        sslmode = "verify-full"
    if sslmode:
        # Validate provider certificates and hostname, including Neon defaults.
        query["ssl"] = "verify-full" if sslmode in ("require", "verify-ca", "verify-full") else sslmode
    return create_async_engine(url.set(query=query), hide_parameters=True, **kwargs)
