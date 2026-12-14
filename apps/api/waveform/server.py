"""Single-origin Render entry point: REST under /api and built React assets."""
from pathlib import Path
from starlette.applications import Starlette
from starlette.staticfiles import StaticFiles
from starlette.routing import Mount
from starlette.exceptions import HTTPException
from waveform.core.config import get_settings
from waveform.main import app as api


class SPA(StaticFiles):
    async def get_response(self,path,scope):
        try: return await super().get_response(path,scope)
        except HTTPException as error:
            if error.status_code != 404 or Path(path).suffix: raise
            return await super().get_response("index.html",scope)


app = Starlette(routes=[Mount("/api",api),Mount("/",SPA(directory=get_settings().web_directory,html=True))],lifespan=api.router.lifespan_context)

@app.middleware("http")
async def security_headers(request,call_next):
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self' blob:; worker-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    if get_settings().environment!="local": response.headers["Strict-Transport-Security"]="max-age=31536000"
    return response
