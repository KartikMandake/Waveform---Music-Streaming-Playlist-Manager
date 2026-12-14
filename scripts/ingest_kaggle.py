"""Ingest real songs and curated playlists from the Kaggle MSD-Spotify dataset into Postgres + S3.

Never imports or touches user tables or User Listening History.csv.
"""
import argparse
import asyncio
import csv
import hashlib
import io
import json
import math
import zipfile
from collections import defaultdict
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.auth import models as auth_models  # noqa: F401
from waveform.catalog.models import Track
from waveform.core.config import get_settings
from waveform.core.engine import database_engine
from waveform.core.storage import create_storage_client
from waveform.library.models import Playlist, PlaylistTrack
from waveform.recommend.embedding import MODEL, VERSION, get_embedding_provider
from waveform_worker.audio import command, encode_hls
from waveform_worker.ingestion import objects_present, upload

PIPELINE_VERSION = "waveform-kaggle-msd-hls-v1"
KEY_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
GENRE_COLORS = {
    "Blues": ("#1b3358", "#4d85c3"),
    "Country": ("#5c3d2e", "#e09f5a"),
    "Electronic": ("#1e2952", "#3bcbba"),
    "Folk": ("#2f4a3b", "#a7c957"),
    "Jazz": ("#3a2342", "#d48c46"),
    "Latin": ("#6b2737", "#f29e4c"),
    "Metal": ("#1f2029", "#b5446e"),
    "New Age": ("#163b5c", "#74c69d"),
    "Pop": ("#4c2a69", "#ed6ab5"),
    "Punk": ("#541b2e", "#e75f77"),
    "Rap": ("#24243e", "#8f6ed5"),
    "Reggae": ("#1d4d3e", "#e9c46a"),
    "RnB": ("#3c2147", "#d9849b"),
    "Rock": ("#3b2838", "#e07a5f"),
    "World": ("#1d4e5f", "#64dfdf"),
}


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def musical_key(key_raw: str, mode_raw: str) -> str:
    try:
        idx = int(float(key_raw)) % 12
        mode = "major" if int(float(mode_raw or 1)) == 1 else "minor"
        return f"{KEY_NAMES[idx]} {mode}"
    except (TypeError, ValueError):
        return "C major"


def render_artwork(title: str, artist: str, genre: str, colors: tuple[str, str], output: Path) -> None:
    first, second = colors
    circles = "".join(
        f'<circle cx="{160 + i * 32}" cy="{240 + math.sin(i * 0.8) * 65:.1f}" r="{70 + i * 10}" '
        f'fill="none" stroke="white" stroke-opacity="{0.06 + i * 0.012:.3f}" stroke-width="2"/>'
        for i in range(7)
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600">'
        f'<defs><linearGradient id="g" x2="1" y2="1"><stop stop-color="{first}"/><stop offset="1" stop-color="{second}"/></linearGradient></defs>'
        f'<rect width="600" height="600" fill="url(#g)"/>{circles}'
        f'<path d="M0 380 Q150 180 300 360 T650 280 V600 H0Z" fill="white" opacity=".08"/>'
        f'<text x="40" y="68" fill="white" opacity=".7" font-family="sans-serif" font-size="14" letter-spacing="4">{escape(genre.upper())}</text>'
        f'<text x="40" y="505" fill="white" font-family="sans-serif" font-size="30">{escape(title[:30])}</text>'
        f'<text x="40" y="545" fill="white" opacity=".78" font-family="sans-serif" font-size="18">{escape(artist[:38])}</text>'
        f"</svg>"
    )
    (output / "artwork.svg").write_text(svg, encoding="utf-8")


def probe_duration_ms(path: Path) -> int:
    probe = json.loads(command(["ffprobe", "-v", "error", "-show_format", "-of", "json", str(path)]))
    return max(1000, round(float(probe["format"]["duration"]) * 1000))


def load_candidates(zip_path: Path, per_genre: int):
    by_genre = defaultdict(list)
    with zipfile.ZipFile(zip_path) as zf:
        mp3_map = {}
        for name in zf.namelist():
            if name.lower().endswith(".mp3"):
                msd_id = Path(name).stem.split("-")[-1]
                mp3_map[msd_id] = name
        with zf.open("Music Info.csv") as f:
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", errors="replace"))
            for row in reader:
                msd_id = (row.get("track_id") or "").strip()
                if msd_id not in mp3_map:
                    continue
                zip_member = mp3_map[msd_id]
                genre = (row.get("genre") or Path(zip_member).parent.name or "Music").strip()
                title = (row.get("name") or "").strip()[:160]
                artist = (row.get("artist") or "").strip()[:160]
                if not title or not artist:
                    continue
                by_genre[genre].append((zip_member, row))

    selected = []
    for genre in sorted(by_genre):
        items = sorted(by_genre[genre], key=lambda item: (item[1].get("name", ""), item[1].get("track_id", "")))
        selected.extend((genre, zip_member, row) for zip_member, row in items[:per_genre])
    return selected


async def run(zip_path: Path, per_genre: int, fast_reuse: bool = False) -> None:
    settings = get_settings()
    storage = create_storage_client(settings)
    database = database_engine(settings.database_url.get_secret_value(), pool_size=3, max_overflow=2, connect_args={"timeout": 15})
    embedder = get_embedding_provider(settings.model_directory)
    candidates = load_candidates(zip_path, per_genre)
    print(f"Selected {len(candidates)} candidate tracks across genres.", flush=True)

    ingested = []
    try:
        with zipfile.ZipFile(zip_path) as zf:
            for idx, (folder_genre, zip_member, row) in enumerate(candidates, 1):
                msd_id = row["track_id"].strip()
                track_uuid = uuid5(NAMESPACE_URL, f"waveform/kaggle-msd/{msd_id}")
                title = row["name"].strip()[:160]
                artist = row["artist"].strip()[:160]
                genre = (row.get("genre") or folder_genre or "Music").strip()
                raw_tags = [t.strip().lower().replace("_", " ") for t in (row.get("tags") or "").split(",") if t.strip()]
                tags = list(dict.fromkeys([genre.lower(), *raw_tags]))[:10] or [genre.lower()]
                try:
                    bpm = float(row.get("tempo") or 110.0)
                except ValueError:
                    bpm = 110.0
                if bpm <= 0:
                    bpm = 110.0
                valence = clamp(float(row.get("valence") or 0.5))
                energy = clamp(float(row.get("energy") or 0.5))
                acousticness = clamp(float(row.get("acousticness") or 0.2))
                key = musical_key(row.get("key", "0"), row.get("mode", "1"))
                version_payload = json.dumps({"msd_id": msd_id, "pipeline": PIPELINE_VERSION, "embedding": VERSION}, sort_keys=True)
                version = hashlib.sha256(version_payload.encode()).hexdigest()[:20]
                prefix = f"catalog/{track_uuid}/{version}/"

                async with AsyncSession(database) as session:
                    existing = await session.get(Track, track_uuid)
                if existing and existing.generation_version == version:
                    if fast_reuse or await asyncio.to_thread(objects_present, storage, settings.s3_bucket, existing.ingestion_metadata.get("objects", [])):
                        ingested.append((track_uuid, genre, valence, energy, title))
                        if idx % 15 == 0 or idx == len(candidates):
                            print(f"[{idx}/{len(candidates)}] Reused {title} - {artist}", flush=True)
                        continue

                try:
                    with TemporaryDirectory(prefix="waveform-kaggle-") as tmp:
                        tmp_dir = Path(tmp)
                        src = tmp_dir / "source.mp3"
                        src.write_bytes(zf.read(zip_member))
                        duration_ms = await asyncio.to_thread(probe_duration_ms, src)
                        hls_dir = await asyncio.to_thread(encode_hls, src, tmp_dir)
                        render_artwork(title, artist, genre, GENRE_COLORS.get(genre, ("#163b5c", "#3bcbba")), hls_dir)
                        description = f"{title} by {artist}. {genre} music. {', '.join(tags)}. {round(bpm)} BPM. Energy {energy:.2f}, positivity {valence:.2f}."
                        vector = await asyncio.to_thread(lambda d=description: embedder.encode([d])[0].tolist())
                        objects = await asyncio.to_thread(upload, storage, settings.s3_bucket, prefix, hls_dir)
                        if not await asyncio.to_thread(objects_present, storage, settings.s3_bucket, objects):
                            raise RuntimeError("S3 verification failed")
                except Exception as exc:
                    print(f"[{idx}/{len(candidates)}] Skipped {title} ({exc})", flush=True)
                    continue

                ref = f"s3://{settings.s3_bucket}/{prefix}"
                values = {
                    "id": track_uuid,
                    "title": title,
                    "artist": artist,
                    "album_art_url": ref + "artwork.svg",
                    "hls_master_url": ref + "master.m3u8",
                    "duration_ms": duration_ms,
                    "bpm": round(bpm, 2),
                    "key": key[:24],
                    "valence": round(valence, 4),
                    "energy": round(energy, 4),
                    "acousticness": round(acousticness, 4),
                    "tags": tags,
                    "embedding": vector,
                    "embedding_model": MODEL,
                    "embedding_version": VERSION,
                    "generation_version": version,
                    "ingestion_metadata": {
                        "source": "kaggle:undefinenull/million-song-dataset-spotify-lastfm",
                        "msd_track_id": msd_id,
                        "genre": genre,
                        "objects": objects,
                        "renditions_kbps": [96, 192],
                    },
                }
                async with AsyncSession(database) as session, session.begin():
                    stmt = insert(Track).values(**values)
                    await session.execute(
                        stmt.on_conflict_do_update(
                            index_elements=[Track.id],
                            set_={**{k: v for k, v in values.items() if k != "id"}, "updated_at": func.now()},
                        )
                    )
                ingested.append((track_uuid, genre, valence, energy, title))
                if idx % 10 == 0 or idx == len(candidates):
                    print(f"[{idx}/{len(candidates)}] Ingested {title} - {artist} ({genre})", flush=True)

        # Build curated genre & mood playlists (user_id=None, is_curated=True) without touching users.
        by_genre = defaultdict(list)
        for tid, genre, valence, energy, title in ingested:
            by_genre[genre].append(tid)
        curated_specs = [
            ("electronic-pulse", "Electronic & Synth", "Curated electronic tracks from the catalog.", by_genre["Electronic"] + by_genre["Pop"][:4]),
            ("rock-essentials", "Rock & Punk", "Guitar-driven rock, punk, and metal cuts.", by_genre["Rock"] + by_genre["Punk"][:4] + by_genre["Metal"][:4]),
            ("jazz-blues-lounge", "Jazz & Blues Lounge", "Warm blues and jazz sessions.", by_genre["Jazz"] + by_genre["Blues"]),
            ("acoustic-folk-world", "Folk, Country & World", "Acoustic storytelling and world rhythms.", by_genre["Folk"] + by_genre["Country"][:4] + by_genre["World"][:4]),
            ("rnb-rap-grooves", "R&B, Rap & Reggae", "Groove-forward R&B, hip-hop, and reggae.", by_genre["RnB"] + by_genre["Rap"] + by_genre["Reggae"][:4]),
            ("latin-new-age", "Latin & New Age", "Rhythmic Latin cuts and expansive New Age.", by_genre["Latin"] + by_genre["New Age"]),
            ("late-night-unwind", "Late Night Unwind", "Low-energy tracks for calm listening and focus.", [tid for tid, _, _, e, _ in ingested if e <= 0.45][:16]),
            ("high-energy-motion", "High Energy Motion", "Upbeat high-energy tracks for movement.", [tid for tid, _, _, e, _ in ingested if e >= 0.72][:16]),
        ]
        async with AsyncSession(database) as session, session.begin():
            for slug, name, desc, track_ids in curated_specs:
                unique_ids = list(dict.fromkeys(track_ids))
                if not unique_ids:
                    continue
                pid = uuid5(NAMESPACE_URL, f"waveform/curated/{slug}")
                existing_pl = await session.get(Playlist, pid)
                if existing_pl is None:
                    session.add(Playlist(id=pid, user_id=None, is_curated=True, name=name, description=desc))
                    await session.flush()
                else:
                    existing_pl.name = name
                    existing_pl.description = desc
                    existing_pl.is_curated = True
                    existing_pl.user_id = None
                await session.execute(delete(PlaylistTrack).where(PlaylistTrack.playlist_id == pid))
                session.add_all([PlaylistTrack(playlist_id=pid, track_id=tid, position=pos) for pos, tid in enumerate(unique_ids)])
        print(f"Finished: {len(ingested)} Kaggle tracks ready and {len(curated_specs)} curated playlists synced.", flush=True)
    finally:
        await database.dispose()
        storage.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--per-genre", type=int, default=8)
    parser.add_argument("--fast-reuse", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args.zip, args.per_genre, args.fast_reuse))
