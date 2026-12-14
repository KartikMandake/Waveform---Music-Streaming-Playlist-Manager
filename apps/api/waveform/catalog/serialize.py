from waveform.catalog.media import issue_token, media_url, track_prefix
from waveform.core.storage import presigned_object


def track_response(track, settings, **extra):
    token, expires = issue_token(track.id, track_prefix(track, settings), settings)
    artwork = presigned_object(settings, track_prefix(track, settings)+'artwork.svg', settings.media_token_seconds) if settings.media_delivery == 'presigned' else media_url(track.id, 'artwork.svg', token, settings)
    return {"id": str(track.id), "title": track.title, "artist": track.artist, "duration_ms": track.duration_ms,
        "bpm": track.bpm, "valence": track.valence, "energy": track.energy, "tags": track.tags,
        "artwork_url": artwork, "expires_at": expires, **extra}
