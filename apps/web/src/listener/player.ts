import { create } from 'zustand';
import type { Track } from './types';
export const usePlayer = create<{
  queue: Track[]; index: number; revision: number; playing: boolean; autoplay: boolean; position: number; duration: number; volume: number;
  start: (queue: Track[], index?: number, resume?: number) => void; reset: () => void;
}>(set => ({
  queue: [], index: 0, revision: 0, playing: false, autoplay: false, position: 0, duration: 0, volume: .7,
  start: (queue, index = 0, resume = 0) => {
    primeAudio();
    set(state => ({ queue, index, position: resume, autoplay: true, revision: state.revision + 1 }));
  },
  reset: () => set(state => ({ queue: [], index: 0, playing: false, autoplay: false, position: 0, revision: state.revision + 1 })),
}));

let context: AudioContext | undefined;
let analyser: AnalyserNode | undefined;
let source: MediaElementAudioSourceNode | undefined;
let frequencies: Uint8Array | undefined;
let attachedElement: HTMLAudioElement | null = null;
export function bindAudio(element: HTMLAudioElement | null) { attachedElement = element; }
export function primeAudio() { if (attachedElement) activateAudio(attachedElement); }
export function activateAudio(element: HTMLAudioElement) {
  if (!context) {
    context = new AudioContext();
    source = context.createMediaElementSource(element);
    analyser = context.createAnalyser(); analyser.fftSize = 2048; analyser.smoothingTimeConstant = .8;
    source.connect(analyser); analyser.connect(context.destination);
    frequencies = new Uint8Array(analyser.frequencyBinCount);
  }
  void context.resume().catch(() => undefined);
}
export function bandEnergy() {
  if (!analyser || !context || !frequencies) return { bass: 0, mid: 0, high: 0 };
  analyser.getByteFrequencyData(frequencies);
  const band = (low: number, high: number) => {
    const start = Math.max(0, Math.floor(low * analyser!.fftSize / context!.sampleRate));
    const end = Math.min(frequencies!.length, Math.ceil(high * analyser!.fftSize / context!.sampleRate));
    let total = 0; for (let i = start; i < end; i++) total += frequencies![i];
    return total / (Math.max(1, end - start) * 255);
  };
  return { bass: band(20, 250), mid: band(250, 4000), high: band(4000, 16000) };
}
export function releaseAudio() {
  source?.disconnect(); analyser?.disconnect(); void context?.close();
  source = undefined; analyser = undefined; context = undefined; frequencies = undefined;
  attachedElement = null;
}
