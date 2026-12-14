# ADR 0006: Independent generated media instead of Spotify playback

Status: accepted for the local demo. Policy references checked 2026-12-14.

The app needs private HLS encoding, offline ingestion, extracted embeddings and access to decoded audio for its analyser. Use original procedural compositions and generated artwork, keeping unverified bundled recordings outside the served app.

Spotify's [Developer Policy](https://developer.spotify.com/policy) limits platform streaming to eligible Premium users and includes restrictions on content analysis and commercial streaming applications. Its [playback reference](https://developer.spotify.com/business/documentation/web-api/reference/get-information-about-the-users-current-playback) describes playback controls rather than an export source for this HLS pipeline. A Spotify integration would need a separate scope and current policy review; do not assume API access authorizes downloading, re-encoding or embedding recordings. This decision makes no blanket claim about all possible Spotify integrations.

The generated catalog permits the local pipeline to be exercised without a Spotify account. Historical clone attribution stays in documentation; product branding remains Waveform.
