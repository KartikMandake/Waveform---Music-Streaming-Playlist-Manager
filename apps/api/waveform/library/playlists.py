from datetime import datetime, timezone
from random import SystemRandom
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, StringConstraints, field_validator
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.auth.models import User
from waveform.auth.security import current_user
from waveform.catalog.models import Track
from waveform.catalog.serialize import track_response
from waveform.library.models import Playlist, PlaylistTrack

router = APIRouter(tags=["playlists"])
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Description = Annotated[str, StringConstraints(max_length=500)]

class PlaylistCreate(BaseModel):
    name: Name
    description: Description = ""

class PlaylistUpdate(BaseModel):
    name: Name | None = None
    description: Description | None = None

class TrackIds(BaseModel):
    track_ids: list[UUID] = Field(max_length=500)

    @field_validator("track_ids")
    @classmethod
    def unique(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("A playlist cannot contain duplicate tracks")
        return value


async def owned(session, playlist_id, user_id, lock=False, allow_curated=False):
    filter_clause = or_(Playlist.user_id == user_id, Playlist.is_curated.is_(True)) if allow_curated else (Playlist.user_id == user_id)
    statement = select(Playlist).where(Playlist.id == playlist_id, filter_clause)
    if lock:
        statement = statement.with_for_update()
    playlist = await session.scalar(statement)
    if playlist is None:
        raise HTTPException(404, "Playlist not found")
    return playlist


def metadata(playlist, count):
    return {"id": str(playlist.id), "name": playlist.name, "description": playlist.description, "is_curated": bool(getattr(playlist, "is_curated", False)), "track_count": count, "created_at": playlist.created_at, "updated_at": playlist.updated_at}


async def detail(resources, playlist_id, user_id):
    async with AsyncSession(resources.database) as session:
        playlist = await owned(session, playlist_id, user_id, allow_curated=True)
        records = (await session.execute(select(Track, PlaylistTrack.position).join(PlaylistTrack, PlaylistTrack.track_id == Track.id).where(PlaylistTrack.playlist_id == playlist.id).order_by(PlaylistTrack.position))).all()
    return {**metadata(playlist, len(records)), "tracks": [track_response(track, resources.settings, position=position) for track, position in records]}


async def replace_tracks(session, playlist, ids):
    if len(ids) > 500:
        raise HTTPException(422, "A playlist can contain up to 500 tracks")
    if ids:
        found = (await session.scalars(select(Track.id).where(Track.id.in_(ids)))).all()
        if len(found) != len(ids):
            raise HTTPException(404, "One or more tracks are unavailable")
    await session.execute(delete(PlaylistTrack).where(PlaylistTrack.playlist_id == playlist.id))
    session.add_all([PlaylistTrack(playlist_id=playlist.id, track_id=track_id, position=index) for index, track_id in enumerate(ids)])
    playlist.updated_at = datetime.now(timezone.utc)


@router.get("/playlists")
async def playlists(request: Request, user: User = Depends(current_user)):
    async with AsyncSession(request.app.state.resources.database) as session:
        records = (await session.execute(select(Playlist, func.count(PlaylistTrack.track_id)).outerjoin(PlaylistTrack, PlaylistTrack.playlist_id == Playlist.id).where(or_(Playlist.user_id == user.id, Playlist.is_curated.is_(True))).group_by(Playlist.id).order_by(Playlist.is_curated.asc(), Playlist.updated_at.desc()))).all()
    return {"playlists": [metadata(playlist, count) for playlist, count in records]}


@router.post("/playlists", status_code=201)
async def create(body: PlaylistCreate, request: Request, user: User = Depends(current_user)):
    playlist_id = uuid4()
    async with AsyncSession(request.app.state.resources.database) as session, session.begin():
        session.add(Playlist(id=playlist_id, user_id=user.id, name=body.name, description=body.description))
    return await detail(request.app.state.resources, playlist_id, user.id)


@router.get("/playlists/{playlist_id}")
async def get_playlist(playlist_id: UUID, request: Request, user: User = Depends(current_user)):
    return await detail(request.app.state.resources, playlist_id, user.id)


@router.patch("/playlists/{playlist_id}")
async def rename(playlist_id: UUID, body: PlaylistUpdate, request: Request, user: User = Depends(current_user)):
    values = body.model_dump(exclude_unset=True)
    if any(value is None for value in values.values()):
        raise HTTPException(422, "Playlist fields cannot be null")
    async with AsyncSession(request.app.state.resources.database) as session, session.begin():
        playlist = await owned(session, playlist_id, user.id, lock=True)
        for key, value in values.items():
            setattr(playlist, key, value)
    return await detail(request.app.state.resources, playlist_id, user.id)


@router.delete("/playlists/{playlist_id}", status_code=204)
async def remove(playlist_id: UUID, request: Request, user: User = Depends(current_user)):
    async with AsyncSession(request.app.state.resources.database) as session, session.begin():
        playlist = await owned(session, playlist_id, user.id, lock=True)
        await session.delete(playlist)
    return Response(status_code=204)


@router.post("/playlists/{playlist_id}/tracks")
async def add_tracks(playlist_id: UUID, body: TrackIds, request: Request, user: User = Depends(current_user)):
    async with AsyncSession(request.app.state.resources.database) as session, session.begin():
        playlist = await owned(session, playlist_id, user.id, lock=True)
        ids = list((await session.scalars(select(PlaylistTrack.track_id).where(PlaylistTrack.playlist_id == playlist.id).order_by(PlaylistTrack.position))).all())
        await replace_tracks(session, playlist, ids + [track_id for track_id in body.track_ids if track_id not in ids])
    return await detail(request.app.state.resources, playlist_id, user.id)


@router.put("/playlists/{playlist_id}/tracks")
async def reorder(playlist_id: UUID, body: TrackIds, request: Request, user: User = Depends(current_user)):
    async with AsyncSession(request.app.state.resources.database) as session, session.begin():
        playlist = await owned(session, playlist_id, user.id, lock=True)
        ids = set((await session.scalars(select(PlaylistTrack.track_id).where(PlaylistTrack.playlist_id == playlist.id))).all())
        if ids != set(body.track_ids):
            raise HTTPException(422, "Reordering must include every existing track exactly once")
        await replace_tracks(session, playlist, body.track_ids)
    return await detail(request.app.state.resources, playlist_id, user.id)


@router.delete("/playlists/{playlist_id}/tracks/{track_id}")
async def remove_track(playlist_id: UUID, track_id: UUID, request: Request, user: User = Depends(current_user)):
    async with AsyncSession(request.app.state.resources.database) as session, session.begin():
        playlist = await owned(session, playlist_id, user.id, lock=True)
        ids = (await session.scalars(select(PlaylistTrack.track_id).where(PlaylistTrack.playlist_id == playlist.id).order_by(PlaylistTrack.position))).all()
        await replace_tracks(session, playlist, [item for item in ids if item != track_id])
    return await detail(request.app.state.resources, playlist_id, user.id)


@router.get("/playlists/{playlist_id}/queue")
async def queue(playlist_id: UUID, request: Request, shuffle: bool = False, user: User = Depends(current_user)):
    result = await detail(request.app.state.resources, playlist_id, user.id)
    tracks = result["tracks"]
    if shuffle:
        SystemRandom().shuffle(tracks)
    return {"playlist_id": str(playlist_id), "name": result["name"], "shuffled": shuffle, "queue": tracks}
