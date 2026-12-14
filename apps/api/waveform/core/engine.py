"""Accept provider PostgreSQL URLs without weakening TLS validation."""
import ssl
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
    sslmode = query.pop("sslmode", query.pop("ssl", None))
    if channel_binding not in (None, "disable", "prefer", "require"):
        raise ValueError('Unsupported database channel_binding mode')
    if channel_binding in ("prefer", "require"):
        # asyncpg does not accept libpq's channel_binding option. Neon documents
        # verified TLS as the alternative; always require certificate + hostname checks.
        sslmode = "verify-full"
    if sslmode:
        if sslmode in ("require", "verify-ca", "verify-full"):
            # asyncpg's string modes look for ~/.postgresql/root.crt instead of
            # system roots. An explicit context works in both Docker and Windows.
            connect_args = dict(kwargs.pop('connect_args', {}))
            connect_args['ssl'] = ssl.create_default_context()
            kwargs['connect_args'] = connect_args
        else:
            query["ssl"] = sslmode
    return create_async_engine(url.set(query=query), hide_parameters=True, **kwargs)
