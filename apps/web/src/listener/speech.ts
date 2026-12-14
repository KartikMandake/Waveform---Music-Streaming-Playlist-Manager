export interface STTProvider {
  available(): boolean;
  start(onText: (text: string, elapsedMs: number) => void, onError: (message: string) => void, onEnd: () => void): void;
  stop(): void;
}
type Recognition = {
  lang: string; interimResults: boolean; continuous: boolean;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((event: { error: string }) => void) | null; onend: (() => void) | null;
  start(): void; abort(): void;
};
type SpeechWindow = Window & { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition };
export class BrowserSTTProvider implements STTProvider {
  private recognition?: Recognition;
  available() { const scope = window as SpeechWindow; return !!(scope.SpeechRecognition || scope.webkitSpeechRecognition); }
  start(onText: (text: string, elapsedMs: number) => void, onError: (message: string) => void, onEnd: () => void) {
    this.stop();
    const scope = window as SpeechWindow; const Constructor = scope.SpeechRecognition || scope.webkitSpeechRecognition;
    if (!Constructor) { onError('Voice is unavailable in this browser. You can type your mood instead.'); onEnd(); return; }
    const recognition = new Constructor(); this.recognition = recognition;
    recognition.lang = navigator.language || 'en-US'; recognition.continuous = false; recognition.interimResults = false;
    const started = performance.now();
    recognition.onresult = event => { const text = event.results[0]?.[0]?.transcript?.trim(); if (text) onText(text.slice(0,500), Math.min(60000, performance.now() - started)); };
    recognition.onerror = event => onError(event.error === 'not-allowed' ? 'Microphone access was denied. You can type your mood instead.' : event.error === 'no-speech' ? 'No speech was heard. Try again or type your mood.' : 'Voice recognition is unavailable right now. You can type your mood instead.');
    recognition.onend = () => { this.recognition = undefined; onEnd(); };
    try { recognition.start(); } catch { onError('Voice could not start. You can type your mood instead.'); onEnd(); }
  }
  stop() { const recognition = this.recognition; this.recognition = undefined; if (recognition) { recognition.onresult = null; recognition.onerror = null; recognition.onend = null; recognition.abort(); } }
}
