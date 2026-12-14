# ADR 0005: Visualizer, speech, privacy and operations

Status: accepted for the local demo.

Use one audio graph with FFT size 2048 and a WebGL2 aurora shader. Map mood valence/energy to categorical palettes and interpolate in OKLab over 1.5 seconds. Respect reduced motion and visibility; CSS provides a no-WebGL fallback. These paths must work without exposing diagnostics in the listener.

Use STTProvider as the speech seam, with browser recognition as the first adapter. Require explicit microphone-provider disclosure and preserve typed input. [MDN documents limited availability and possible server processing](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition). Do not retain raw audio or claim browser speech is offline. Report client recognition time as client-reported, not server measurement.

Use internal OpenTelemetry spans and structured logs with operation names and timings. Never export SQL parameters, Redis values, auth headers or transcripts. Store consented mood sessions for 30 days with an independent sweep and a user deletion endpoint/control. Cache failures must not prevent deletion of authoritative data.

Retain configurable ranking weights, a versioned 384-dimensional MiniLM embedding, strict tempo/recent filters and explicit cold start. Redis outage uses database state; local limits are bounded but per process. Gemini has one total request deadline including retries, then circuit fallback. Synthetic evaluation and browser regressions provide reproducible evidence with their limitations recorded.
