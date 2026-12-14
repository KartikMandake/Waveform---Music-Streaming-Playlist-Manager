import { useEffect, useRef, useState } from 'react';
import { ListMusic, Pause, Play, SkipBack, SkipForward, Volume2, X } from 'lucide-react';
import type Hls from 'hls.js';
import { api, useSession } from './api';
import { activateAudio, bindAudio, releaseAudio, usePlayer } from './player';
import { flushEvents, playbackEvent } from './events';
import { time } from './types';

function qualityLevel(hls: Hls, quality: string) {
  if (quality === 'auto' || !hls.levels.length) return -1;
  const levels = hls.levels.map((level, index) => ({ bitrate: level.bitrate, index })).sort((a, b) => a.bitrate - b.bitrate);
  return (quality === '96' ? levels[0] : levels[levels.length - 1]).index;
}

export default function PlayerBar() {
  const state = usePlayer();
  const session = useSession(s => s.session);
  const audio = useRef<HTMLAudioElement>(null);
  const engine = useRef<Hls>();
  const [error, setError] = useState('');
  const [showQueue, setShowQueue] = useState(false);
  const quality = session?.user.preferences.audio_quality || 'auto';
  const qualityRef = useRef(quality); qualityRef.current = quality;
  const current = state.queue[state.index];
  const currentId = current?.id;
  const started = useRef(false);
  const ended = useRef(false);
  const lastCheckpoint = useRef(0);
  useEffect(() => { bindAudio(audio.current); return () => releaseAudio(); }, []);
  useEffect(() => { if (!session) usePlayer.getState().reset(); }, [session]);

  useEffect(() => {
    const flush = () => void flushEvents();
    const checkpoint = () => {
      const player = usePlayer.getState(); const track = player.queue[player.index];
      if (track && audio.current && !audio.current.ended && started.current) playbackEvent(track.id, 'play', audio.current.currentTime * 1000);
      flush();
    };
    const timer = window.setInterval(flush, 5000);
    const hidden = () => { if (document.visibilityState === 'hidden') checkpoint(); };
    window.addEventListener('online', flush); window.addEventListener('pagehide', checkpoint); document.addEventListener('visibilitychange', hidden);
    flush();
    return () => { clearInterval(timer); window.removeEventListener('online', flush); window.removeEventListener('pagehide', checkpoint); document.removeEventListener('visibilitychange', hidden); };
  }, [session?.user.id]);

  useEffect(() => {
    const element = audio.current;
    if (!element || !currentId) return;
    const controller = new AbortController();
    let retries = 0;
    let loading = false;
    let seek = usePlayer.getState().position / 1000;
    let wantPlay = usePlayer.getState().autoplay;
    started.current = false; ended.current = false; lastCheckpoint.current = 0;
    const setQuality = () => {
      const hls = engine.current;
      if (hls) hls.currentLevel = qualityLevel(hls, qualityRef.current);
    };
    const load = async () => {
      if (loading || controller.signal.aborted) return;
      loading = true;
      engine.current?.destroy(); engine.current = undefined;
      setError('');
      const play = () => {
        if (controller.signal.aborted) return;
        if (wantPlay) void element.play().catch(() => setError('Press play to start listening.'));
        loading = false;
      };
      const recover = () => {
        if (controller.signal.aborted) return;
        if (retries++ < 2) {
          seek = element.currentTime || seek; wantPlay = started.current ? !element.paused : usePlayer.getState().autoplay;
          loading = false; void load();
        } else { loading = false; setError('This track could not load. Retry playback.'); }
      };
      try {
        const { url } = await api<{ url: string }>(`/tracks/${currentId}/stream`, { signal: controller.signal });
        if (controller.signal.aborted) return;
        if (element.canPlayType('application/vnd.apple.mpegurl')) {
          element.src = qualityRef.current === 'auto' ? url : url.replace('master.m3u8', `v${qualityRef.current}/index.m3u8`);
          element.onloadedmetadata = () => { if (seek) element.currentTime = Math.min(seek, Math.max(0, element.duration - .1)); play(); };
          element.onerror = recover; element.load();
        } else {
          const { default: HlsPlayer } = await import('hls.js');
          if (controller.signal.aborted) return;
          if (!HlsPlayer.isSupported()) throw new Error('This browser cannot play HLS audio. Try a current browser.');
          const hls = new HlsPlayer({ maxBufferLength: 30, startPosition: seek || -1 }); engine.current = hls;
          hls.on(HlsPlayer.Events.MANIFEST_PARSED, () => { setQuality(); play(); });
          hls.on(HlsPlayer.Events.ERROR, (_event, data) => { if (data.fatal) recover(); });
          hls.loadSource(url); hls.attachMedia(element);
        }
      } catch (reason) { if (!controller.signal.aborted) { loading = false; setError(reason instanceof Error ? reason.message : 'Playback is unavailable.'); } }
    };
    void load();
    return () => {
      controller.abort(); engine.current?.destroy(); engine.current = undefined;
      element.onerror = null; element.onloadedmetadata = null; element.pause(); element.removeAttribute('src'); element.load();
    };
  }, [currentId, state.revision]);

  useEffect(() => {
    const hls = engine.current;
    if (hls) hls.currentLevel = qualityLevel(hls, quality);
    else if (audio.current?.src && usePlayer.getState().queue.length) {
      // Native HLS needs a fresh rendition URL, retaining playback position.
      usePlayer.setState(s => ({ position: (audio.current?.currentTime || 0) * 1000, autoplay: !audio.current?.paused, revision: s.revision + 1 }));
    }
  }, [quality]); // source loading uses the current quality on track selection

  useEffect(() => { if (audio.current) audio.current.volume = state.volume; }, [state.volume]);
  useEffect(() => { if (!current) { audio.current?.pause(); if (audio.current) { audio.current.removeAttribute('src'); audio.current.load(); } } }, [current]);

  function choose(index: number, completed = false) {
    if (!current || !state.queue[index]) return;
    if (!completed && started.current) playbackEvent(current.id, 'skip', (audio.current?.currentTime || 0) * 1000);
    if (audio.current) activateAudio(audio.current);
    state.start(state.queue, index);
  }
  function toggle() {
    const element = audio.current;
    if (!element || !current) return;
    activateAudio(element);
    if (ended.current) { usePlayer.setState(s => ({ autoplay: true, position: 0, revision: s.revision + 1 })); return; }
    if (error) { usePlayer.setState(s => ({ autoplay: true, revision: s.revision + 1 })); return; }
    if (element.paused) void element.play().catch(() => setError('Unable to play. Retry playback.'));
    else { element.pause(); playbackEvent(current.id, 'play', element.currentTime * 1000); }
  }
  function finish() {
    if (!current || ended.current) return;
    ended.current = true; playbackEvent(current.id, 'complete', current.duration_ms); void flushEvents();
    if (state.queue[state.index + 1]) choose(state.index + 1, true);
    else { audio.current?.pause(); usePlayer.setState({ position: current.duration_ms }); }
  }
  return <>
    <audio ref={audio} crossOrigin='anonymous' preload='none' aria-label='Music audio' onPlay={() => {
      if (audio.current) activateAudio(audio.current);
      usePlayer.setState({ playing: true }); setError('');
      if (current && !started.current) { playbackEvent(current.id, 'play', (audio.current?.currentTime || 0) * 1000); started.current = true; }
    }} onPause={() => usePlayer.setState({ playing: false })} onDurationChange={() => usePlayer.setState({ duration: Number.isFinite(audio.current?.duration) ? audio.current!.duration * 1000 : 0 })}
      onTimeUpdate={() => {
        const pos = (audio.current?.currentTime || 0) * 1000; usePlayer.setState({ position: pos });
        if (current && started.current && pos - lastCheckpoint.current > 10000) { playbackEvent(current.id, 'play', pos); lastCheckpoint.current = pos; }
        // MSE can stall just short of ended at the final AAC padding boundary.
        if (engine.current && audio.current && !audio.current.paused && Number.isFinite(audio.current.duration) && audio.current.duration > 0 && audio.current.duration * 1000 - pos <= 50) finish();
      }} onEnded={finish} />
    {showQueue && <section className='queue-sheet panel' aria-label='Playback queue'><div className='section-heading'><h2>Up next</h2><button aria-label='Close queue' onClick={() => setShowQueue(false)}><X size={20} /></button></div>{!state.queue.length && <p>Choose some music to begin.</p>}{state.queue.map((track, index) => <button className={`queue-item ${index === state.index ? 'active' : ''}`} key={`${track.id}-${index}`} onClick={() => choose(index)}><span>{index + 1}</span><span>{track.title}</span>{index === state.index && <span>Now playing</span>}</button>)}</section>}
    <footer className='player-bar' style={!session ? { display: 'none' } : undefined}>
      <div className='player-track'>{current ? <img src={current.artwork_url} alt='' /> : <div className='empty-art'>W</div>}<div><strong>{current?.title || 'A little space to listen'}</strong><span>{current?.artist || 'Choose your next sound'}</span></div></div>
      <div className='player-middle'><div className='transport'><button aria-label='Previous track' disabled={!current || state.index === 0} onClick={() => choose(state.index - 1)}><SkipBack size={19} /></button><button className='play-button' aria-label={state.playing ? 'Pause' : error ? 'Retry playback' : 'Play'} disabled={!current} onClick={toggle}>{state.playing ? <Pause size={19} fill='currentColor' /> : <Play size={19} fill='currentColor' />}</button><button aria-label='Next track' disabled={!current || state.index + 1 >= state.queue.length} onClick={() => choose(state.index + 1)}><SkipForward size={19} /></button></div><div className='progress'><span>{time(state.position)}</span><input aria-label='Seek' type='range' min='0' max={state.duration || current?.duration_ms || 1} value={Math.min(state.position, state.duration || current?.duration_ms || 1)} onChange={event => { if (audio.current) audio.current.currentTime = Number(event.target.value) / 1000; usePlayer.setState({ position: Number(event.target.value) }); }} /><span>{time(state.duration || current?.duration_ms || 0)}</span></div></div>
      <div className='player-extras'><Volume2 size={17} /><input aria-label='Volume' type='range' min='0' max='1' step='.01' value={state.volume} onChange={event => usePlayer.setState({ volume: Number(event.target.value) })} /><button aria-label='Open queue' aria-expanded={showQueue} onClick={() => setShowQueue(!showQueue)}><ListMusic size={21} /></button></div>
      <button className='mobile-queue' aria-label='Open queue' aria-expanded={showQueue} onClick={() => setShowQueue(!showQueue)}><ListMusic size={20} /></button>
      {error && <p role='alert' className='player-error'>{error}</p>}
    </footer>
  </>;
}
