import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))
from waveform.catalog.recipes import RECIPES
from waveform_worker.audio import artwork, encode_hls, extract_features, synthesize
from waveform_worker.ingestion import objects_present, upload


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg binaries required for the real synthesis check")
def test_real_generated_audio_has_features_and_two_complete_hls_variants(tmp_path):
    recipe = RECIPES[0]
    source = synthesize(recipe, tmp_path)
    features = extract_features(source)
    assert features["duration_ms"] == recipe.duration * 1000
    assert features["channels"] == 2
    assert .01 < features["rms"] < .5
    assert 0 < features["peak"] < 1
    assert 100 < features["spectral_centroid_hz"] < 24000
    output = encode_hls(source, tmp_path)
    artwork(recipe, output)
    master = (output / "master.m3u8").read_text()
    assert "v96/index.m3u8" in master and "v192/index.m3u8" in master
    for name in ("v96", "v192"):
        playlist = (output / name / "index.m3u8").read_text()
        assert "#EXT-X-ENDLIST" in playlist
        segments = [line for line in playlist.splitlines() if line and not line.startswith("#")]
        assert len(segments) >= 6
        assert all((output / name / segment).read_bytes()[0] == 0x47 for segment in segments)
    assert "Still Water" in (output / "artwork.svg").read_text()


def test_uploaded_objects_are_checksummed_and_missing_objects_are_detected(tmp_path):
    from unittest.mock import Mock
    storage = Mock()
    (tmp_path / "master.m3u8").write_text("#EXTM3U\n")
    objects = upload(storage, "bucket", "catalog/example/", tmp_path)
    sent = storage.put_object.call_args.kwargs
    assert sent["ContentType"] == "application/vnd.apple.mpegurl"
    assert sent["Metadata"]["sha256"] == objects[0]["sha256"]
    assert "ACL" not in sent
    storage.head_object.return_value = {"ContentLength": objects[0]["size"], "Metadata": {"sha256": objects[0]["sha256"]}}
    assert objects_present(storage, "bucket", objects)
    storage.head_object.return_value["ContentLength"] = 0
    assert not objects_present(storage, "bucket", objects)


@pytest.mark.asyncio
async def test_connection_failures_before_lock_acquisition_are_retried(monkeypatch):
    from unittest.mock import AsyncMock
    from arq import Retry
    import waveform_worker.ingestion as ingestion
    monkeypatch.setattr(ingestion, "_ingest_track", AsyncMock(side_effect=ConnectionError("database temporarily down")))
    with pytest.raises(Retry):
        await ingestion.ingest_track({"job_try": 1}, "still-water")
    with pytest.raises(ConnectionError):
        await ingestion.ingest_track({"job_try": 3}, "still-water")
