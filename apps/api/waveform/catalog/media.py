"""Private HLS delivery: every playlist, segment and artwork request is scoped."""
import asyncio
import re
import time
from pathlib import PurePosixPath
from urllib.parse import quote
from uuid import UUID

import jwt
from botocore.exceptions import ClientError
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.catalog.models import Track
from waveform.core.storage import presigned_object

router = APIRouter(tags=["media"])
ASSET = re.compile(r"(?:master\.m3u8|artwork\.svg|v(?:96|192)/(?:index\.m3u8|segment_\d+\.ts))\Z")


def issue_token(track_id, prefix, settings):
    expires = int(time.time()) + settings.media_token_seconds
    token = jwt.encode({"sub": str(track_id), "prefix": prefix, "exp": expires}, settings.media_signing_key.get_secret_value(), algorithm="HS256")
    return token, expires


def verify_token(token, track_id, settings):
    try:
        claims = jwt.decode(token, settings.media_signing_key.get_secret_value(), algorithms=["HS256"], options={"require": ["sub", "prefix", "exp"]})
        if claims["sub"] != str(track_id) or not re.fullmatch(rf"catalog/{track_id}/[a-f0-9]{{20}}/", claims["prefix"]):
            raise ValueError("Wrong scope")
        return claims
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(403, "Media link is invalid or expired. Request a fresh stream URL.") from None


def media_url(track_id, asset, token, settings=None):
    base = settings.api_public_url if settings and settings.api_public_url else '/api'
    return f"{base}/media/{track_id}/{quote(asset, safe='/')}?token={quote(token, safe='')}"


def rewrite_playlist(content, asset, track_id, token, settings=None, claims=None):
    lines = []
    parent = PurePosixPath(asset).parent
    for line in content.splitlines():
        if line and not line.startswith("#"):
            if ".." in line.split("/") or "\\" in line or ":" in line or line.startswith("/"):
                raise ValueError("Unsafe HLS child URI")
            child = str(parent / line)
            if not ASSET.fullmatch(child):
                raise ValueError("Unexpected HLS child asset")
            if settings and settings.media_delivery == 'presigned' and child.endswith('.ts'):
                line = presigned_object(settings, claims['prefix']+child, claims['exp']-int(time.time()))
            else:
                line = media_url(track_id, child, token, settings)
        lines.append(line)
    return "\n".join(lines) + "\n"


def track_prefix(track, settings):
    expected = f"s3://{settings.s3_bucket}/"
    if not track.hls_master_url.startswith(expected):
        raise HTTPException(500, "Track storage configuration does not match")
    prefix = track.hls_master_url.removeprefix(expected).removesuffix("master.m3u8")
    if not re.fullmatch(rf"catalog/{track.id}/[a-f0-9]{{20}}/", prefix):
        raise HTTPException(500, "Track storage reference is invalid")
    return prefix


@router.get("/tracks/{track_id}/stream")
async def stream_url(track_id: UUID, request: Request):
    resources = request.app.state.resources
    async with AsyncSession(resources.database) as session:
        track = await session.get(Track, track_id)
    if track is None:
        raise HTTPException(404, "Track not found")
    token, expires = issue_token(track_id, track_prefix(track, resources.settings), resources.settings)
    return {"url": media_url(track_id, "master.m3u8", token, resources.settings), "expires_at": expires}


@router.get("/media/{track_id}/{asset:path}")
async def media(track_id: UUID, asset: str, request: Request, token: str = ""):
    resources = request.app.state.resources
    claims = verify_token(token, track_id, resources.settings)
    if not ASSET.fullmatch(asset):
        raise HTTPException(404, "Media asset not found")
    arguments = {"Bucket": resources.settings.s3_bucket, "Key": claims["prefix"] + asset}
    range_header = request.headers.get("Range")
    if range_header and not asset.endswith(".m3u8"):
        if not re.fullmatch(r"bytes=(?:\d+-\d*|-\d+)", range_header):
            raise HTTPException(416, "Unsupported byte range")
        arguments["Range"] = range_header
    try:
        result = await asyncio.to_thread(resources.storage.get_object, **arguments)
    except ClientError as error:
        code = error.response["Error"]["Code"]
        raise HTTPException(416 if code == "InvalidRange" else 404 if code in ("NoSuchKey", "404") else 502, "Media is unavailable") from None
    body = result["Body"]
    if asset.endswith(".m3u8"):
        try:
            content = await asyncio.to_thread(body.read)
            rewritten = rewrite_playlist(content.decode("utf-8"), asset, track_id, token, resources.settings, claims)
            return Response(rewritten, media_type="application/vnd.apple.mpegurl", headers={"Cache-Control": "no-store"})
        finally:
            body.close()
    def chunks():
        try:
            yield from body.iter_chunks(chunk_size=65536)
        finally:
            body.close()
    headers = {"Cache-Control": f"private, max-age={max(0, min(60, claims['exp'] - int(time.time())))}", "Accept-Ranges": "bytes", "Content-Length": str(result["ContentLength"]), "X-Content-Type-Options": "nosniff"}
    if "ContentRange" in result:
        headers["Content-Range"] = result["ContentRange"]
    return StreamingResponse(chunks(), status_code=206 if "ContentRange" in result else 200, media_type=result["ContentType"], headers=headers)
