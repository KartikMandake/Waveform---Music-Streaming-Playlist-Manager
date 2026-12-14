"""Deterministic FFmpeg synthesis, HLS encoding, and measured audio features."""
import json
import math
import subprocess
import wave
from html import escape
from pathlib import Path

import numpy as np


def command(arguments):
    result = subprocess.run(arguments, capture_output=True, text=True, timeout=120)
    if result.returncode:
        # Only generated inputs are accepted; never run a shell with user text.
        raise RuntimeError(f"{Path(arguments[0]).name} failed: {result.stderr[-1500:]}")
    return result.stdout


def synthesize(recipe, directory: Path):
    source = directory / "source.wav"
    beat = 60 / recipe.bpm
    third = recipe.root_hz * (2 ** (3 / 12) if recipe.minor else 2 ** (4 / 12))
    fifth = recipe.root_hz * 2 ** (7 / 12)
    pulse = .015 + recipe.energy * .16
    expression = f"0.055*sin(2*PI*{third}*t)+0.045*sin(2*PI*{fifth}*t)+{pulse}*sin(2*PI*{recipe.root_hz/2}*t)*exp(-mod(t,{beat})*22)"
    seed = int(recipe.id.int % 2147483647)
    command(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"sine=frequency={recipe.root_hz}:sample_rate=48000:duration={recipe.duration}",
        "-f", "lavfi", "-i", f"aevalsrc='{expression}':s=48000:d={recipe.duration}",
        "-f", "lavfi", "-i", f"anoisesrc=color=pink:amplitude=0.012:sample_rate=48000:duration={recipe.duration}:seed={seed}",
        "-filter_complex", f"[0:a]volume=0.8[tone];[tone][1:a][2:a]amix=inputs=3:normalize=0,afade=t=in:d=1.5,afade=t=out:st={recipe.duration-2}:d=2,alimiter=limit=0.9,pan=stereo|c0=c0|c1=c0[out]",
        "-map", "[out]", "-threads", "1", "-c:a", "pcm_s16le", str(source)])
    return source


def extract_features(source: Path):
    probe = json.loads(command(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(source)]))
    with wave.open(str(source)) as recording:
        rate = recording.getframerate()
        channels = recording.getnchannels()
        samples = np.frombuffer(recording.readframes(recording.getnframes()), dtype="<i2").astype(np.float64) / 32768
    mono = samples.reshape(-1, channels).mean(axis=1)
    frames = mono[:len(mono) // 2048 * 2048].reshape(-1, 2048)
    magnitudes = np.abs(np.fft.rfft(frames * np.hanning(2048), axis=1))
    frequencies = np.fft.rfftfreq(2048, 1 / rate)
    centroids = (magnitudes * frequencies).sum(axis=1) / magnitudes.sum(axis=1).clip(min=1e-9)
    return {
        "duration_ms": round(float(probe["format"]["duration"]) * 1000),
        "sample_rate": rate, "channels": channels,
        "rms": float(np.sqrt(np.mean(mono ** 2))), "peak": float(np.abs(mono).max()),
        "spectral_centroid_hz": float(centroids.mean()),
        "bpm_source": "synthesis recipe", "mood_source": "curated synthetic labels",
    }


def encode_hls(source: Path, directory: Path):
    output = directory / "hls"
    for variant in ("v96", "v192"):
        (output / variant).mkdir(parents=True, exist_ok=True)
    command(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source),
        "-map", "0:a:0", "-map", "0:a:0", "-c:a", "aac", "-threads", "1",
        "-b:a:0", "96k", "-b:a:1", "192k", "-ar", "48000", "-ac", "2",
        "-f", "hls", "-hls_time", "4", "-hls_playlist_type", "vod",
        "-hls_segment_type", "mpegts", "-hls_segment_filename", str(output / "v%v/segment_%03d.ts"),
        "-master_pl_name", "master.m3u8", "-var_stream_map", "a:0,name:96 a:1,name:192", str(output / "v%v/index.m3u8")])
    for playlist in output.rglob("*.m3u8"):
        playlist.write_text(playlist.read_text().replace("\\", "/"), encoding="utf-8")
    return output


def artwork(recipe, output: Path):
    first, second = recipe.colors
    circles = "".join(f'<circle cx="{160+i*32}" cy="{240+math.sin(i*.8)*65:.1f}" r="{70+i*10}" fill="none" stroke="white" stroke-opacity="{.06+i*.012:.3f}" stroke-width="2"/>' for i in range(7))
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><defs><linearGradient id="g" x2="1" y2="1"><stop stop-color="{first}"/><stop offset="1" stop-color="{second}"/></linearGradient></defs><rect width="600" height="600" fill="url(#g)"/>{circles}<path d="M0 380 Q150 180 300 360 T650 280 V600 H0Z" fill="white" opacity=".08"/><text x="40" y="68" fill="white" opacity=".65" font-family="sans-serif" font-size="14" letter-spacing="4">WAVEFORM ORIGINALS</text><text x="40" y="520" fill="white" font-family="sans-serif" font-size="34">{escape(recipe.title)}</text><text x="42" y="553" fill="white" opacity=".65" font-family="sans-serif" font-size="16">{escape(recipe.genre)}</text></svg>'
    (output / "artwork.svg").write_text(svg, encoding="utf-8")
