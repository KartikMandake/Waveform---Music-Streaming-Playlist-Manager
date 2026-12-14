"""Real database retention and owner-scoped deletion using disposable identities."""
import json
import subprocess
from pathlib import Path
from uuid import uuid4
import httpx

with httpx.Client(base_url='http://127.0.0.1:4173/api', timeout=40) as client:
    identities = []
    for _ in range(2):
        response = client.post('/auth/login', json={'email': f'privacy-{uuid4().hex}@waveform.local'})
        response.raise_for_status()
        identity = response.json()
        headers = {'Authorization': 'Bearer '+identity['access_token']}
        result = client.post('/aura/play', json={'text': 'calming peaceful music', 'consent': True}, headers=headers)
        result.raise_for_status()
        track_id = result.json()['queue'][0]['id']
        event = client.post('/events', headers={**headers,'Idempotency-Key':uuid4().hex}, json={'events':[{'id':str(uuid4()),'track_id':track_id,'event_type':'play','mood_context':{'energy':.2}}]})
        event.raise_for_status()
        identities.append((identity['user']['id'], headers))
    owner, other = identities
    response = client.delete('/me/mood-data', headers=owner[1])
    assert response.status_code == 204
    assert client.get('/home', headers=owner[1]).json()['current_mood'] is None
    assert client.get('/home', headers=other[1]).json()['current_mood'] is not None
    assert client.delete('/me/mood-data').status_code == 401
    script = '''import asyncio
from datetime import datetime,timedelta,timezone
from uuid import UUID
from sqlalchemy import select,update,func
from sqlalchemy.ext.asyncio import AsyncSession
from waveform.core.config import Settings
from waveform.core.resources import Resources
from waveform.core.privacy import sweep_moods
from waveform.auth.models import User
from waveform.mood.models import MoodSession
from waveform.history.models import ListeningEvent
async def main():
    resources=Resources(Settings())
    try:
        old=datetime.now(timezone.utc)-timedelta(days=31)
        owner=UUID("OWNER_ID"); other=UUID("OTHER_ID")
        async with AsyncSession(resources.database) as session,session.begin():
            assert await session.scalar(select(func.count()).select_from(MoodSession).where(MoodSession.user_id==owner))==0
            assert await session.scalar(select(func.count()).select_from(MoodSession).where(MoodSession.user_id==other))>0
            assert (await session.scalar(select(ListeningEvent).where(ListeningEvent.user_id==owner))).mood_context=={}
            assert (await session.scalar(select(ListeningEvent).where(ListeningEvent.user_id==other))).mood_context=={'energy':.2}
            await session.execute(update(MoodSession).where(MoodSession.user_id==other).values(created_at=old))
            await session.execute(update(ListeningEvent).where(ListeningEvent.user_id==other).values(occurred_at=old))
            user=await session.get(User,other,with_for_update=True)
            user.current_aura_state={**user.current_aura_state,"updated_at":old.isoformat()}
        await sweep_moods(resources)
        async with AsyncSession(resources.database) as session:
            assert await session.scalar(select(func.count()).select_from(MoodSession).where(MoodSession.user_id==other))==0
            assert (await session.get(User,other)).current_aura_state=={}
            assert (await session.scalar(select(ListeningEvent).where(ListeningEvent.user_id==other))).mood_context=={}
            assert await session.scalar(select(func.count()).select_from(ListeningEvent).where(ListeningEvent.user_id==other))==1
        print("PASS database mood deletion isolation and 30-day session/state retention")
    finally: await resources.close()
asyncio.run(main())
'''.replace('OWNER_ID', owner[0]).replace('OTHER_ID', other[0])
    result = subprocess.run(['docker','compose','exec','-T','api','python','-'], input=script, text=True, capture_output=True, timeout=60)
    if result.returncode:
        raise RuntimeError(result.stderr[-2000:])
    print(result.stdout)
    state = client.get('/home', headers=other[1]).json()
    assert state['current_mood'] is None and state['current_queue'] == []
    report = {'owner_scoped_delete': True, 'unauthenticated_delete_rejected': True, 'database_rows_removed': True, 'expired_mood_state_removed': True, 'stale_redis_state_not_restored': True, 'history_mood_metadata_redacted_without_deleting_playback':True}
    Path('docs/artifacts/phase-5-privacy-checks.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
