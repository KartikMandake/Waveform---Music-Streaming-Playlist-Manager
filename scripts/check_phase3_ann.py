"""Confirm the real pgvector HNSW index is usable without changing global planning."""
import json
import subprocess
from pathlib import Path

script="""
import asyncio,json
from sqlalchemy import select,text
from waveform.catalog.models import Track
from waveform.core.config import get_settings
from waveform.core.resources import Resources
from waveform.recommend.embedding import VERSION
async def run():
    resources=Resources(get_settings())
    try:
        async with resources.database.connect() as connection:
            vector=(await connection.execute(select(Track.embedding).limit(1))).scalar_one()
            await connection.execute(text('SET LOCAL enable_seqscan = off'))
            await connection.execute(text('SET LOCAL hnsw.ef_search = 200'))
            await connection.execute(text("SET LOCAL hnsw.iterative_scan = 'strict_order'"))
            plan=(await connection.execute(text('EXPLAIN (FORMAT JSON) SELECT id FROM tracks WHERE bpm BETWEEN 45 AND 160 AND embedding_version=:version ORDER BY embedding <=> CAST(:query AS vector) LIMIT 200'),{'version':VERSION,'query':str(vector.tolist())})).scalar_one()
            if isinstance(plan,str): plan=json.loads(plan)
            print(json.dumps(plan))
    finally: await resources.close()
asyncio.run(run())
"""
result=subprocess.run(["docker","compose","exec","-T","api","python","-"],input=script,text=True,capture_output=True,check=True,timeout=30)
plan=json.loads(result.stdout)
assert "tracks_embedding_hnsw" in json.dumps(plan)
output={"status":"passed","plan":plan,"note":"Sequential scans were disabled only inside this transaction to verify index availability. With twelve records the normal optimizer may choose a cheaper sequential scan."}
Path("docs/artifacts/phase-3-ann-plan.json").write_text(json.dumps(output,indent=2)+"\n",encoding="utf-8")
print("PASS filtered cosine query can use tracks_embedding_hnsw")
