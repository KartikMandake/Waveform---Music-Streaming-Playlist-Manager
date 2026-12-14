import time
from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException

from waveform.catalog.media import issue_token, rewrite_playlist, verify_token
from waveform.catalog.recipes import RECIPES
from waveform.core.config import Settings


def test_catalog_recipes_are_original_stable_and_cover_moods_and_tempos():
    assert len(RECIPES) == len({recipe.id for recipe in RECIPES}) == 12
    assert len({recipe.job_id for recipe in RECIPES}) == 12
    assert min(recipe.bpm for recipe in RECIPES) == 60
    assert max(recipe.bpm for recipe in RECIPES) == 144
    assert all(0 <= recipe.energy <= 1 and 0 <= recipe.valence <= 1 for recipe in RECIPES)
    assert all(len(recipe.version) == 20 and recipe.prefix.startswith(f"catalog/{recipe.id}/") for recipe in RECIPES)


def test_media_token_is_expiring_and_bound_to_one_track():
    settings = Settings()
    recipe = RECIPES[0]
    token, expires = issue_token(recipe.id, recipe.prefix, settings)
    claims = verify_token(token, recipe.id, settings)
    assert claims["prefix"] == recipe.prefix
    assert 895 <= expires - time.time() <= 900
    with pytest.raises(HTTPException) as error:
        verify_token(token, uuid4(), settings)
    assert error.value.status_code == 403
    with pytest.raises(HTTPException):
        verify_token("tampered", recipe.id, settings)


def test_expired_or_foreign_prefix_token_is_rejected():
    settings = Settings()
    recipe = RECIPES[0]
    for claims in ({"sub": str(recipe.id), "prefix": recipe.prefix, "exp": int(time.time()) - 1}, {"sub": str(recipe.id), "prefix": "other-bucket/", "exp": int(time.time()) + 60}):
        token = jwt.encode(claims, settings.media_signing_key.get_secret_value(), algorithm="HS256")
        with pytest.raises(HTTPException) as error:
            verify_token(token, recipe.id, settings)
        assert error.value.status_code == 403


def test_hls_children_all_carry_scope_in_master_and_variants():
    recipe = RECIPES[0]
    master = rewrite_playlist("#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=96000\nv96/index.m3u8\n", "master.m3u8", recipe.id, "example-token")
    assert f"/api/media/{recipe.id}/v96/index.m3u8?token=example-token" in master
    variant = rewrite_playlist("#EXTM3U\n#EXTINF:4,\nsegment_000.ts\n", "v96/index.m3u8", recipe.id, "example-token")
    assert f"/api/media/{recipe.id}/v96/segment_000.ts?token=example-token" in variant


@pytest.mark.parametrize("child", ["../secret", "https://example.com/file.ts", "/outside.ts", "v96\\index.m3u8", "unknown.mp3"])
def test_hls_rewriter_rejects_paths_outside_generated_assets(child):
    with pytest.raises(ValueError):
        rewrite_playlist(f"#EXTM3U\n{child}\n", "master.m3u8", RECIPES[0].id, "token")
