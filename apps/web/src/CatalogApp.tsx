import { useEffect, useRef, useState } from "react";
import { AudioLines, ChevronRight, Headphones, Loader2, Pause, Play } from "lucide-react";
import type Hls from "hls.js";
import { Button } from "./components/ui/button";

type Track = { id: string; title: string; artist: string; artwork_url: string; duration_ms: number; bpm: number; energy: number; tags: string[] };
type CatalogStatus = { status: string; ready_count: number; total: number };
const formatTime = (milliseconds: number) => `${Math.floor(milliseconds / 60000)}:${String(Math.floor(milliseconds / 1000) % 60).padStart(2, "0")}`;

export default function CatalogApp() {
	const [tracks, setTracks] = useState<Track[]>([]);
	const [status, setStatus] = useState<CatalogStatus | null>(null);
	const [error, setError] = useState("");
	const [playerError, setPlayerError] = useState("");
	const [currentId, setCurrentId] = useState<string | null>(null);
	const [playing, setPlaying] = useState(false);
	const [streamRevision, setStreamRevision] = useState(0);
	const audio = useRef<HTMLAudioElement>(null);
	const trackList = useRef(tracks);
	trackList.current = tracks;
	const current = tracks.find(track => track.id === currentId);

	useEffect(() => {
		const controller = new AbortController();
		const refresh = async () => {
			try {
				const [catalogResponse, statusResponse] = await Promise.all([
					fetch("/api/catalog/tracks", { signal: controller.signal }),
					fetch("/api/catalog/status", { signal: controller.signal }),
				]);
				if (!catalogResponse.ok || !statusResponse.ok) throw new Error("Unavailable");
				const catalog: { tracks: Track[] } = await catalogResponse.json();
				setTracks(catalog.tracks);
				setStatus(await statusResponse.json());
				setError("");
			} catch {
				if (!controller.signal.aborted) setError("We couldn’t load your music. Please try again shortly.");
			}
		};
		void refresh();
		const interval = window.setInterval(() => void refresh(), 10000);
		return () => { controller.abort(); window.clearInterval(interval); };
	}, []);

	useEffect(() => {
		const element = audio.current;
		if (!element || !currentId) return;
		const controller = new AbortController();
		let engine: Hls | undefined;
		setPlayerError("");
		const start = async () => {
			try {
				const response = await fetch(`/api/tracks/${currentId}/stream`, { signal: controller.signal });
				if (!response.ok) throw new Error("Stream unavailable");
				const { url } = await response.json() as { url: string };
				const play = () => { if (!controller.signal.aborted) void element.play().catch(() => setPlayerError("Press play below to start listening.")); };
				if (element.canPlayType("application/vnd.apple.mpegurl")) {
					element.src = url;
					play();
				} else {
					const { default: HlsPlayer } = await import("hls.js");
					if (controller.signal.aborted) return;
					if (!HlsPlayer.isSupported()) throw new Error("HLS is unsupported");
					engine = new HlsPlayer({ maxBufferLength: 30 });
					engine.loadSource(url);
					engine.attachMedia(element);
					engine.on(HlsPlayer.Events.MANIFEST_PARSED, play);
					engine.on(HlsPlayer.Events.ERROR, (_event, data) => { if (data.fatal) setPlayerError("This track couldn’t be played. Select it again to retry."); });
				}
			} catch {
				if (!controller.signal.aborted) setPlayerError("This track is unavailable. Please try again.");
			}
		};
		void start();
		return () => { controller.abort(); engine?.destroy(); element.pause(); element.removeAttribute("src"); element.load(); };
	}, [currentId, streamRevision]);

	const choose = (track: Track) => {
		if (currentId === track.id && audio.current) {
			if (playerError) { setPlayerError(""); setStreamRevision(revision => revision + 1); return; }
			if (audio.current.paused) void audio.current.play().catch(() => setPlayerError("Press play below to start listening."));
			else audio.current.pause();
		} else setCurrentId(track.id);
	};

	return <div className='min-h-screen bg-[#090c10] text-zinc-100 pb-44 sm:pb-32'>
		<header className='mx-auto flex max-w-6xl items-center justify-between px-5 py-5 sm:px-8 sm:py-6'>
			<a href='/' className='flex items-center gap-2.5 text-xl font-semibold tracking-tight'><img src='/waveform.svg' alt='' className='size-9' />Waveform</a>
			<span className='flex items-center gap-2 text-xs text-zinc-500'><Headphones size={15} /><span className='hidden sm:inline'>Music for the moment</span></span>
		</header>
		<main className='mx-auto max-w-6xl px-5 sm:px-8'>
			<section className='relative mb-8 overflow-hidden rounded-3xl border border-white/5 bg-gradient-to-br from-[#163334] via-[#182c32] to-[#172235] px-6 py-8 sm:mb-12 sm:px-10 sm:py-16'>
				<svg aria-hidden='true' className='pointer-events-none absolute -right-24 top-6 h-full w-[700px] opacity-20' viewBox='0 0 700 400'><defs><linearGradient id='wave'><stop stopColor='#66deb4' /><stop offset='1' stopColor='#7189e6' /></linearGradient></defs>{Array.from({ length: 9 }, (_, index) => <path key={index} d={`M0 ${180+index*13} Q175 ${20+index*17} 350 ${180+index*9} T750 ${160+index*11}`} fill='none' stroke='url(#wave)' strokeWidth='2' />)}</svg>
				<div className='relative max-w-lg'><p className='mb-5 flex items-center gap-2 text-xs uppercase tracking-[.22em] text-emerald-300'><AudioLines size={15} />Waveform originals</p>
					<h1 className='text-3xl font-semibold leading-tight tracking-tight sm:text-5xl'>Find your next<br />frequency.</h1>
					<p className='mt-5 max-w-sm text-sm leading-relaxed text-zinc-300'>Quiet mornings, late-night drives, and everything in between. A collection of original sounds for your day.</p>
					<Button disabled={!tracks.length} onClick={() => tracks[0] && choose(tracks[0])} className='mt-7 rounded-full bg-emerald-300 px-6 text-zinc-950 hover:bg-emerald-200'>{playing && currentId === tracks[0]?.id ? <Pause className='mr-2 size-4 fill-current' /> : <Play className='mr-2 size-4 fill-current' />}{playing && currentId === tracks[0]?.id ? "Pause collection" : "Play collection"}</Button>
				</div>
			</section>
			<section aria-labelledby='collection-heading'>
				<div className='mb-6 flex items-end justify-between gap-3'><div><p className='mb-2 text-xs uppercase tracking-[.2em] text-zinc-500'>Made to explore</p><h2 id='collection-heading' className='text-2xl font-semibold tracking-tight'>The original sessions</h2></div><span className='shrink-0 text-xs text-zinc-500'>{tracks.length} tracks</span></div>
				{error && <p role='alert' className='mb-5 rounded-xl bg-amber-400/10 p-4 text-sm text-amber-100'>{error}</p>}
				{status?.status !== "ready" && !error && <p role='status' className='mb-6 flex items-center gap-3 rounded-xl border border-white/5 p-4 text-sm text-zinc-400'><Loader2 className='size-4 animate-spin' />{status?.status === "failed" ? "Some music is still unavailable. Please check back shortly." : `Getting your music ready${status ? ` · ${status.ready_count} of ${status.total} tracks` : "…"}`}</p>}
				<div className='grid grid-cols-2 gap-x-4 gap-y-7 sm:grid-cols-3 lg:grid-cols-4 lg:gap-6'>
					{tracks.map(track => <button key={track.id} onClick={() => choose(track)} aria-label={`${currentId === track.id && playing ? "Pause" : "Play"} ${track.title}`} className='group min-w-0 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300 rounded-xl'>
						<div className='relative mb-3 aspect-square overflow-hidden rounded-xl bg-zinc-900'><img src={track.artwork_url} alt={`${track.title} cover`} loading='lazy' className='h-full w-full object-cover transition-transform duration-500 group-hover:scale-105' /><span className={`absolute bottom-3 right-3 grid size-9 place-items-center rounded-full bg-emerald-300 text-zinc-950 shadow-lg transition-opacity ${currentId === track.id ? "opacity-100" : "sm:opacity-0 sm:group-hover:opacity-100 sm:group-focus-visible:opacity-100"}`}>{currentId === track.id && playing ? <Pause size={16} fill='currentColor' /> : <Play size={16} fill='currentColor' />}</span></div>
						<h3 className={`truncate text-sm font-medium ${currentId === track.id ? "text-emerald-300" : "text-zinc-100"}`}>{track.title}</h3><p className='mt-1 truncate text-xs text-zinc-500'>{track.tags[0]}<span className='mx-1.5'>·</span>{formatTime(track.duration_ms)}</p>
					</button>)}
				</div>
			</section>
			<p className='mt-12 flex items-center gap-2 text-xs text-zinc-600'>A little space to listen.<ChevronRight size={12} />Waveform</p>
		</main>
		<footer className='fixed inset-x-0 bottom-0 z-30 border-t border-white/10 bg-[#10151b]/95 px-5 py-3 backdrop-blur-xl'>
			<div className='mx-auto flex max-w-6xl flex-col gap-3 sm:flex-row sm:items-center sm:justify-between'>
				<div className='flex min-w-0 items-center gap-3'>{current ? <img src={current.artwork_url} alt='' className='size-11 rounded-md' /> : <div className='grid size-11 place-items-center rounded-md bg-white/5'><AudioLines className='size-5 text-zinc-500' /></div>}<div className='min-w-0'><p className='truncate text-sm font-medium'>{current?.title || "Your next sound is waiting"}</p><p className='mt-1 truncate text-xs text-zinc-500'>{current?.artist || "Choose a track to start listening"}</p></div></div>
				<div className='sm:w-[46%]'><audio ref={audio} controls preload='none' className='h-9 w-full [color-scheme:dark]' aria-label='Music player' onPlay={() => { setPlaying(true); setPlayerError(""); }} onPause={() => setPlaying(false)} onEnded={() => { const list = trackList.current; const index = list.findIndex(track => track.id === currentId); setCurrentId(list[index + 1]?.id || null); }} />{playerError && <p role='alert' className='mt-1 text-xs text-amber-200'>{playerError}</p>}</div>
			</div>
		</footer>
	</div>;
}
