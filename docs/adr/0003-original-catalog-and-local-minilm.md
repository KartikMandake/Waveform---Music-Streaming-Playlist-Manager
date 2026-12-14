# 0003: Generated catalog and a pinned local MiniLM adapter

Status: accepted for Phase 2.

## Context

The application needs reproducible music without paid keys or unverified recording licenses. It also needs actual semantic vectors without downloading a GPU framework or calling a hosted inference API. The user permits internet datasets where useful but does not require one.

## Decision

Generate twelve original 24-second ambient/electronic compositions from FFmpeg sine/chord/pink-noise sources. Generate original SVG artwork. Use known synthesis BPM/key and explicitly curated valence/energy labels; separately measure duration, sample rate, channels, RMS, peak and spectral centroid from the audio. Do not call curated mood labels measured emotion inference.

Use the specified `sentence-transformers/all-MiniLM-L6-v2` model, pinned to revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. Execute its published quantized ONNX export on CPU, with its original WordPiece tokenizer, attention-mask mean pooling and L2 normalization. Output remains 384-dimensional. This is an implementation adapter, not a replacement model or fabricated fallback vector. Record the ONNX/quantization revision in `embedding_version`.

Model artifacts are fetched once during image build and checked against their pinned SHA-256/Git blob hashes. Inference loads local files only. Missing/mismatched weights fail clearly. Public model weights are Apache-2.0; attribution and source revision are retained in the image. No external music dataset is needed for the demo.

## Alternatives

- Third-party recordings introduce license/provenance and download availability requirements without improving pipeline validation.
- Full PyTorch/sentence-transformers execution is a valid alternative but adds substantially larger dependencies for this small CPU-only demo.
- Random/hash vectors would make the semantic-search claim false and are rejected.

## Consequences

Generated tracks demonstrate software behavior, not production recommendation quality or a learned music-emotion model. Quantization can alter similarity scores slightly; record the version and re-embed when changing it. A production CLAP adapter needs an explicit dimension/schema/index migration. The catalog/jobs migration is brought forward from Phase 3 because ingestion must publish durable records atomically. Remaining user/history/library/playlist schemas stay in Phase 3.

## Sources

- [Pinned MiniLM model repository](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41)
- [FFmpeg HLS muxer](https://ffmpeg.org/ffmpeg-formats.html#hls-2)
- [Static FFmpeg build and source](https://github.com/wader/static-ffmpeg)
