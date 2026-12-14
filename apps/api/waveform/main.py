import logging
import re
import time
import asyncio
from contextlib import suppress
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from waveform.core.config import get_settings
from waveform.core.health import check_dependencies
from waveform.core.logging import configure_logging
from waveform.core.resources import Resources
from waveform.catalog.ingestion import enqueue_catalog
from waveform.catalog.router import router as catalog_router
from waveform.catalog.media import router as media_router
from waveform.auth.router import router as auth_router
from waveform.library.router import router as library_router
from waveform.library.playlists import router as playlist_router
from waveform.history.router import router as history_router
from waveform.mood.router import router as mood_router
from waveform.recommend.router import router as recommend_router
from waveform.core.privacy import retention_loop
from opentelemetry import trace


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    app.state.resources = Resources(get_settings())
    retention = asyncio.create_task(retention_loop(app.state.resources))
    try:
        if get_settings().auto_seed:
            try:
                await enqueue_catalog(app.state.resources)
                from waveform.auth.demo import ensure_demo_profiles
                await ensure_demo_profiles(app.state.resources)
            except Exception:
                logging.getLogger("waveform").error("Catalog could not be queued at startup; retry the seed command when dependencies recover")
        yield
    finally:
        retention.cancel()
        with suppress(asyncio.CancelledError):
            await retention
        await app.state.resources.close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Waveform API", version="0.1.0", root_path=settings.api_root_path, lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID", "Range"], expose_headers=["X-Request-ID", "Content-Length", "Content-Range", "Accept-Ranges"])
    app.include_router(catalog_router)
    app.include_router(media_router)
    for router in (auth_router,library_router,playlist_router,history_router,mood_router,recommend_router):
        app.include_router(router)

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        supplied = request.headers.get("X-Request-ID", "")
        request_id = supplied if re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", supplied) else uuid4().hex
        request.state.request_id = request_id
        start = time.perf_counter()
        tracer = getattr(request.app.state.resources,"tracer",trace.get_tracer("waveform"))
        with tracer.start_as_current_span("http.request",record_exception=False,set_status_on_exception=False) as span:
            try:
                if request.url.path in ("/aura/play", "/mood/parse", "/tracks/search", "/home"):
                    resources = request.app.state.resources
                    async with resources.inference_slots:
                        response = await call_next(request)
                else:
                    response = await call_next(request)
                span.set_attribute("http.request.method",request.method)
                span.set_attribute("http.response.status_code",response.status_code)
                span.set_attribute("http.route",getattr(request.scope.get("route"),"path","unmatched"))
            except Exception:
                span.set_status(trace.StatusCode.ERROR)
                raise
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "microphone=(self), camera=(), geolocation=()"
        response.headers["Cache-Control"] = response.headers.get("Cache-Control","no-store")
        if settings.environment != "local":
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        logging.getLogger("waveform.requests").info("http_request", extra={
            "request_id": request_id, "method": request.method,
            "path": getattr(request.scope.get("route"),"path","unmatched"), "status": response.status_code,
            "duration_ms": round((time.perf_counter() - start) * 1000, 2),
        })
        return response

    @app.get("/healthz", tags=["operations"])
    async def healthz():
        # Liveness is independent of dependencies: outage must not trigger restart loops.
        return {"status": "ok", "service": "waveform-api", "phase": 5, "release": settings.release_sha}

    @app.get("/readyz", tags=["operations"])
    async def readyz(request: Request):
        checks = await check_dependencies(request.app.state.resources)
        ready = all(check["status"] in ("ok","optional") for check in checks.values())
        return JSONResponse(status_code=200 if ready else 503, content={"status": "ready" if ready else "not_ready", "checks": checks})

    return app


app = create_app()
