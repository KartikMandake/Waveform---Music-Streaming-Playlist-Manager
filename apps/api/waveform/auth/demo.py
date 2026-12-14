"""Seed two distinct local identities once, without overwriting later user edits."""
from datetime import datetime, timedelta, timezone
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.auth.models import User
from waveform.catalog.models import Track
from waveform.catalog.recipes import RECIPES
from waveform.history.models import ListeningEvent
from waveform.history.service import fingerprint
from waveform.library.models import Playlist, PlaylistTrack, UserTrack

PROFILES = (
    {"email":"calm@waveform.local","name":"Quiet hours","indices":[0,1,3,4,2,5],"saved":[0,1,4],"playlist":[0,3,4],"valence":.65,"energy":.25},
    {"email":"energy@waveform.local","name":"Keep moving","indices":[8,10,6,7,11,9],"saved":[6,8,10],"playlist":[6,8,10],"valence":.8,"energy":.85},
)


async def ensure_demo_profiles(resources):
    if resources.settings.environment != "local":
        return
    async with AsyncSession(resources.database) as session, session.begin():
        found = set((await session.scalars(select(Track.id).where(Track.id.in_([recipe.id for recipe in RECIPES])))).all())
        for profile in PROFILES:
            user_id = uuid5(NAMESPACE_URL,f"waveform:user:{profile['email']}")
            preferences = {"audio_quality":"auto","ai_sensitivity":.7,"mood_calibration":{"valence":profile["valence"],"energy":profile["energy"]}}
            await session.execute(insert(User).values(id=user_id,email=profile["email"],preferences=preferences,current_aura_state={},recommendation_version=0,demo_seeded=False).on_conflict_do_nothing(index_elements=[User.email]))
            user = await session.get(User,user_id,with_for_update=True)
            if user.demo_seeded or len(found) != len(RECIPES):
                continue
            for index in profile["saved"]:
                await session.execute(insert(UserTrack).values(user_id=user_id,track_id=RECIPES[index].id).on_conflict_do_nothing())
            for position,index in enumerate(profile["indices"]):
                track_id = RECIPES[index].id
                moment = datetime.now(timezone.utc)-timedelta(days=position+1)
                for kind,seconds,completion,offset in (("play",0,0,0),("complete",24,1,24)):
                    payload = {"source":"demo-v1","track":str(track_id),"type":kind}
                    await session.execute(insert(ListeningEvent).values(id=uuid5(user_id,f"demo-v1:{track_id}:{kind}"),user_id=user_id,track_id=track_id,event_type=kind,position_ms=seconds*1000,completion_rate=completion,mood_context={},payload_hash=fingerprint(payload),occurred_at=moment+timedelta(seconds=offset)).on_conflict_do_nothing())
            playlist_id = uuid5(user_id,"demo-playlist-v1")
            await session.execute(insert(Playlist).values(id=playlist_id,user_id=user_id,name=profile["name"],description="A starting collection, ready to make your own.").on_conflict_do_nothing())
            for position,index in enumerate(profile["playlist"]):
                await session.execute(insert(PlaylistTrack).values(playlist_id=playlist_id,track_id=RECIPES[index].id,position=position).on_conflict_do_nothing(index_elements=[PlaylistTrack.playlist_id,PlaylistTrack.track_id]))
            user.demo_seeded = True
            user.recommendation_version += 1
