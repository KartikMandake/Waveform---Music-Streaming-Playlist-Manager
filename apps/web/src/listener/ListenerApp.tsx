import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { BrowserRouter, NavLink, useNavigate, useLocation } from 'react-router-dom';
import { ArrowDown, ArrowUp, ArrowUpRight, AudioLines, Check, ChevronRight, Heart, Home as HomeIcon, Library, ListMusic, Loader2, Plus, Search, Settings, Shuffle, Sparkles, Trash2, UserRound, X, Play } from 'lucide-react';
import { api, json, refreshUserData, useSession } from './api';
import { primeAudio, usePlayer } from './player';
import { flushEvents, playbackEvent } from './events';
import type { Home, Playlist, Preferences, Session, Track } from './types';
import { time } from './types';
import PlayerBar from './PlayerBar';
import Visualizer from './Visualizer';
import VoiceInput from './VoiceInput';
import { beginSignIn, completeSignIn } from './identity';
import './listener.css';

function Modal({ title, close, children }: { title: string; close: () => void; children: ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { const element = dialog.current; element?.showModal(); return () => element?.close(); }, []);
  return <dialog ref={dialog} className='wave-dialog' aria-label={title} onCancel={event => { event.preventDefault(); close(); }} onClick={event => { if (event.target === dialog.current) close(); }}><div className='section-heading'><h2>{title}</h2><button aria-label={`Close ${title}`} onClick={close}><X size={21} /></button></div>{children}</dialog>;
}

function Profiles({ close }: { close?: () => void }) {
  const config = useQuery({ queryKey: ['config'], queryFn: () => api<{ auth_mode: string }>('/app/config') });
  const identity = useMutation({ mutationFn: beginSignIn });
  const [email, setEmail] = useState('');
  const setSession = useSession(s => s.set);
  const login = useMutation({ mutationFn: (value: string) => api<Session>('/auth/login', json('POST', { email: value })), onSuccess: async data => {
    await flushEvents(); usePlayer.getState().reset(); setSession(data); close?.();
  } });
  const submit = (event: FormEvent) => { event.preventDefault(); login.mutate(email); };
  if (config.isPending) return <p role='status'>Loading sign-in…</p>;
  if (config.error) return <p role='alert'>Sign-in is unavailable. Please try again shortly.</p>;
  if (config.data?.auth_mode !== 'local_demo') return <div className='profiles'><p className='muted'>Sign in to keep your playlists, saved tracks and listening preferences together.</p><button className='primary' disabled={identity.isPending} onClick={() => identity.mutate()}>Continue with secure sign-in</button>{identity.error && <p role='alert' className='error'>{identity.error.message}</p>}</div>;
  return <div className='profiles'><p className='muted'>Pick a local demo profile, or start a fresh listening space.</p><button className='profile-option' disabled={login.isPending} onClick={() => login.mutate('calm@waveform.local')}><span className='profile-avatar calm'><AudioLines /></span><span><strong>Take it slow</strong><small>Ambient sounds · calm listener</small></span><ChevronRight size={18} /></button><button className='profile-option' disabled={login.isPending} onClick={() => login.mutate('energy@waveform.local')}><span className='profile-avatar energy'><Sparkles /></span><span><strong>Find your energy</strong><small>Electronic sounds · upbeat listener</small></span><ChevronRight size={18} /></button><form onSubmit={submit}><label htmlFor='profile-email'>Or use your own demo email</label><div className='input-action'><input id='profile-email' type='email' required maxLength={254} placeholder='you@example.com' value={email} onChange={event => setEmail(event.target.value)} /><button className='primary' disabled={login.isPending}>Continue</button></div></form><small className='muted'>Local demo only. No password or verification email.</small>{login.isPending && <p role='status'>Opening your listening space…</p>}{login.error && <p role='alert' className='error'>{login.error.message}</p>}</div>;
}

function Welcome() {
  return <div className='welcome'><a className='brand' href='/'><img src='/waveform.svg' alt='' />Waveform</a><div className='welcome-layout'><section><p className='eyebrow'>Music for the moment</p><h1>Tune into<br />your waveform.</h1><p className='welcome-copy'>A quieter corner of your day.<br />Original sounds that move with you.</p><div className='welcome-orbit' aria-hidden='true'><AudioLines size={96} strokeWidth={1} /></div></section><section className='panel welcome-profiles'><h2>Make yourself at home.</h2><Profiles /></section></div><p className='welcome-foot'>Twelve original sessions. Endless ways to feel.</p></div>;
}

function Listener() {
  const session = useSession(s => s.session)!;
  const setSession = useSession(s => s.set);
  const userId = session.user.id;
  const navigate = useNavigate();
  const location = useLocation();
  const playlistId = location.pathname.startsWith('/playlist/') ? location.pathname.split('/')[2] : undefined;
  const route = location.pathname.startsWith('/playlist/') ? 'playlist' : location.pathname === '/search' ? 'search' : location.pathname === '/library' ? 'library' : 'home';
  const [profileOpen, setProfileOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [addTrack, setAddTrack] = useState<Track | null>(null);
  const [addToPlaylist, setAddToPlaylist] = useState(false);
  const [renameOpen, setRenameOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [mood, setMood] = useState('');
  const [voiceDuration, setVoiceDuration] = useState<number | null>(null);
  const [moodPoint, setMoodPoint] = useState({ valence: .65, energy: .2 });
  const [consent, setConsent] = useState(false);
  const [notice, setNotice] = useState('');
  const [playlistName, setPlaylistName] = useState('');
  const [prefs, setPrefs] = useState<Preferences>(session.user.preferences);
  const player = usePlayer();
  const home = useQuery({ queryKey: ['home', userId], queryFn: ({ signal }) => api<Home>('/home', { signal }) });
  const catalog = useQuery({ queryKey: ['catalog'], queryFn: ({ signal }) => api<{ tracks: Track[] }>('/catalog/tracks', { signal }), refetchInterval: 60000 });
  const readiness = useQuery({ queryKey: ['catalog-status'], queryFn: ({ signal }) => api<{ status: string; ready_count: number; total: number }>('/catalog/status', { signal }), refetchInterval: query => query.state.data?.status === 'ready' ? false : 10000 });
  const library = useQuery({ queryKey: ['library', userId], queryFn: ({ signal }) => api<{ tracks: Track[] }>('/library', { signal }) });
  const playlists = useQuery({ queryKey: ['playlists', userId], queryFn: ({ signal }) => api<{ playlists: Playlist[] }>('/playlists', { signal }) });
  const details = useQuery({ queryKey: ['playlist', userId, playlistId], queryFn: ({ signal }) => api<Playlist>(`/playlists/${playlistId}`, { signal }), enabled: !!playlistId });
  const search = useQuery({ queryKey: ['search', userId, searchTerm], queryFn: ({ signal }) => api<{ tracks: Track[] }>(`/tracks/search?q=${encodeURIComponent(searchTerm)}`, { signal }), enabled: route === 'search' });
  const config = useQuery({ queryKey: ['config'], queryFn: () => api<{ mood_processing: string }>('/app/config') });
  const saved = new Set(library.data?.tracks.map(track => track.id));
  const action = useMutation({ mutationFn: (work: () => Promise<unknown>) => work(), onSuccess: () => { void refreshUserData(); }, onError: reason => setNotice(reason.message) });
  const aura = useMutation({ mutationFn: () => api<{ queue: Track[]; empty_reason: string | null; mood: { valence: number; energy: number } }>('/aura/play', json('POST', { text: mood, consent, input_source: voiceDuration === null ? 'typed' : 'voice', stt_duration_ms: voiceDuration })), onSuccess: data => {
    setMoodPoint(data.mood);
    if (data.queue.length) start(data.queue); else setNotice(data.empty_reason || 'Try another mood to find more music.');
    void refreshUserData();
  } });

  useEffect(() => { const timer = setTimeout(() => setSearchTerm(query.trim()), 300); return () => clearTimeout(timer); }, [query]);
  useEffect(() => { document.title = `${route === 'playlist' ? details.data?.name || 'Playlist' : route[0].toUpperCase() + route.slice(1)} · Waveform`; }, [route, details.data?.name]);
  useEffect(() => { if (settingsOpen) setPrefs(session.user.preferences); }, [settingsOpen, session.user.preferences]);
  useEffect(() => { setNotice(''); }, [location.pathname]);
  useEffect(() => {
    if (home.data?.current_mood) setMoodPoint(home.data.current_mood);
    if (home.data?.current_queue.length && !usePlayer.getState().queue.length) usePlayer.setState({ queue: home.data.current_queue, index: 0, autoplay: false });
  }, [home.data]);

  function start(tracks: Track[], index = 0, resume = 0) {
    if (!tracks.length) return;
    const old = usePlayer.getState(); const current = old.queue[old.index];
    if (current && old.playing) playbackEvent(current.id, 'skip', old.position);
    player.start(tracks, index, resume);
  }
  function save(track: Track) { action.mutate(async () => { await api(`/library/${track.id}`, json('PUT', { saved: !saved.has(track.id) })); }); }
  function grid(tracks: Track[], resume = false) {
    return <div className='track-grid'>{tracks.map((track, index) => <article className='track-card' key={track.id}><button className='art-button' aria-label={`${resume ? 'Resume' : 'Play'} ${track.title}`} onClick={() => start(tracks, index, resume ? track.resume_position_ms || 0 : 0)}><img src={track.artwork_url} alt='' loading='lazy' /><span className='art-play'><Play size={19} fill='currentColor' /></span></button><div className='track-meta'><div><h3>{track.title}</h3><p>{resume && track.resume_position_ms ? `Resume at ${time(track.resume_position_ms)}` : `${track.tags[0]} · ${time(track.duration_ms)}`}</p></div><button aria-label={`${saved.has(track.id) ? 'Unsave' : 'Save'} ${track.title}`} aria-pressed={saved.has(track.id)} disabled={action.isPending} onClick={() => save(track)} className={saved.has(track.id) ? 'saved' : ''}><Heart size={17} fill={saved.has(track.id) ? 'currentColor' : 'none'} /></button></div><div className='track-bottom'>{track.why && <span title={track.why}>{track.why}</span>}<button aria-label={`Add ${track.title} to playlist`} onClick={() => setAddTrack(track)}><Plus size={15} />Playlist</button></div></article>)}</div>;
  }
  function playPlaylist(shuffle: boolean) { primeAudio(); action.mutate(async () => { const data = await api<{ tracks?: Track[]; queue?: Track[] }>(`/playlists/${playlistId}/queue?shuffle=${shuffle}`); start(data.queue || data.tracks || []); }); }
  function reorder(index: number, offset: number) {
    const tracks = [...(details.data?.tracks || [])];
    [tracks[index], tracks[index + offset]] = [tracks[index + offset], tracks[index]];
    action.mutate(() => api(`/playlists/${playlistId}/tracks`, json('PUT', { track_ids: tracks.map(track => track.id) })));
  }
  const failure = home.error || catalog.error || library.error || playlists.error || (route === 'playlist' ? details.error : null) || (route === 'search' ? search.error : null);
  const list = details.data?.tracks || [];
  const personalPlaylists = (playlists.data?.playlists || []).filter(item => !item.is_curated);
  const curatedPlaylists = (playlists.data?.playlists || []).filter(item => item.is_curated);
  return <div className='listener'>
    <aside className='sidebar'><NavLink to='/' className='brand'><img src='/waveform.svg' alt='' />Waveform</NavLink><p className='sidebar-caption'>YOUR DAILY FREQUENCY</p><nav aria-label='Main navigation'>{[['/', HomeIcon, 'Home'], ['/search', Search, 'Search'], ['/library', Library, 'Your library']].map(([to, Icon, label]) => { const NavIcon = Icon as typeof HomeIcon; return <NavLink key={String(to)} end to={String(to)}><NavIcon size={20} /><span>{String(label)}</span></NavLink>; })}</nav><div className='sidebar-divider' /><div className='section-heading'><span className='sidebar-caption'>YOUR PLAYLISTS</span><button aria-label='Create playlist' onClick={() => { setPlaylistName(''); setCreateOpen(true); }}><Plus size={18} /></button></div><div className='sidebar-playlists'>{playlists.data?.playlists.map(item => <NavLink to={`/playlist/${item.id}`} key={item.id}><ListMusic size={17} /><span>{item.name}</span></NavLink>)}</div><div className='sidebar-note'><AudioLines size={22} /><p>A little space<br />to listen.</p><span>Original sounds, just for you.</span></div></aside>
    <div className='content-shell'><header className='topbar'><NavLink to='/' className='brand mobile-brand'><img src='/waveform.svg' alt='' />Waveform</NavLink><span className='topbar-note'>Find a sound that feels like you.</span><div className='topbar-actions'><button aria-label='Settings' onClick={() => setSettingsOpen(true)}><Settings size={20} /></button><button className='profile-chip' aria-label='Switch profile' onClick={() => setProfileOpen(true)}><span><UserRound size={17} /></span><span>{session.user.email.split('@')[0]}</span></button></div></header>
      <main id='main-content' className='main-content'>
        {readiness.data && readiness.data.status !== 'ready' && <p className='loading' role='status'><Loader2 className='spin' size={18} />{readiness.data.status === 'failed' ? 'Some originals are unavailable. Please try again shortly.' : `Getting your originals ready · ${readiness.data.ready_count} of ${readiness.data.total}`}</p>}
        {(notice || failure) && <div className='alert' role='alert'><span>{notice || failure?.message}</span><button aria-label='Retry loading' onClick={() => { setNotice(''); void refreshUserData(); void catalog.refetch(); }}>Retry</button>{notice && <button aria-label='Dismiss message' onClick={() => setNotice('')}><X size={17} /></button>}</div>}
        {route === 'home' && <>
          <section className='mood-hero'><Visualizer mood={{ valence: (moodPoint.valence + (player.queue[player.index]?.valence ?? moodPoint.valence)) / 2, energy: (moodPoint.energy + (player.queue[player.index]?.energy ?? moodPoint.energy)) / 2 }} /><div className='hero-content'><p className='eyebrow'><AudioLines size={14} /> IN YOUR OWN RHYTHM</p><h1>How are you<br />feeling today?</h1><p>Let the moment choose the music.</p><form onSubmit={event => { event.preventDefault(); primeAudio(); aura.mutate(); }}><label className='sr-only' htmlFor='mood'>Describe your mood</label><VoiceInput onTranscript={(text, duration) => { setMood(text); setVoiceDuration(duration); setConsent(false); }} /><div className='mood-input'><Sparkles size={19} /><input id='mood' maxLength={500} placeholder='A slow morning, a clear mind…' value={mood} onChange={event => { setMood(event.target.value); setVoiceDuration(null); }} /><button className='primary' disabled={aura.isPending || (!!mood.trim() && !consent)}>{aura.isPending ? <Loader2 className='spin' size={17} /> : <Play size={15} fill='currentColor' />}<span>Play Waveform</span></button></div>{mood.trim() && <label className='consent'><input type='checkbox' checked={consent} onChange={event => setConsent(event.target.checked)} />Use and save this text to shape my music. {config.data?.mood_processing === 'local' ? 'Processed locally.' : 'An optional AI provider may process it.'}</label>}</form><div className='mood-chips'>{['Find my focus', 'Help me unwind', 'Bring the energy'].map(value => <button key={value} onClick={() => { setMood(value); setVoiceDuration(null); }}>{value}<ArrowUpRight size={13} /></button>)}</div>{aura.error && <p role='alert' className='error'>{aura.error.message}</p>}</div><div className='hero-badge'><span className='status-dot' /> YOUR MOMENT, YOUR MUSIC</div></section>
          <NavLink to='/library' className='saved-count'><Heart size={19} /><span>Your tracks</span><strong>{home.data?.your_tracks_count || 0} saved</strong><ChevronRight size={17} /></NavLink><Section title='Made for your wavelength' eyebrow='A LITTLE MORE YOU' extra={<span className='subtle'>Picked for this profile</span>} />{home.isPending ? <Loading /> : home.data?.recommendations.length ? grid(home.data.recommendations.slice(0, 4)) : <Empty text='Your next recommendations will appear here. Explore the sessions below.' />}
          {!!home.data?.recently_played.length && <><Section title='Pick up where you left off' eyebrow='BACK TO A GOOD PLACE' />{grid(home.data.recently_played.slice(0, 4), true)}</>}
          {!!home.data?.playlists.length && <><Section title='Playlists to explore' eyebrow='CURATED & YOURS' extra={<NavLink className='text-button' to='/library'>Open library</NavLink>} /><div className='playlist-grid'>{home.data.playlists.slice(0, 6).map(item => <NavLink to={`/playlist/${item.id}`} className='playlist-card' key={item.id}><div className='playlist-art'><ListMusic size={38} /><span>{item.track_count}</span></div><h3>{item.name}</h3><p>{item.track_count} tracks<ChevronRight size={15} /></p></NavLink>)}</div></>}
          <Section title='The original sessions' eyebrow='MADE TO EXPLORE' extra={<span className='subtle'>{catalog.data?.tracks.length || 0} tracks</span>} />{catalog.isPending ? <Loading /> : grid(catalog.data?.tracks || [])}
        </>}
        {route === 'search' && <><p className='eyebrow'>FOLLOW YOUR CURIOSITY</p><h1>Find your next sound.</h1><form className='search-box' onSubmit={event => { event.preventDefault(); setSearchTerm(query.trim()); }}><Search size={22} /><input aria-label='Search music' maxLength={500} placeholder='Tracks, moods, or a feeling…' value={query} onChange={event => setQuery(event.target.value)} />{query && <button type='button' aria-label='Clear search' onClick={() => setQuery('')}><X size={18} /></button>}</form><div className='search-suggestions'>{['ambient', 'focus', 'upbeat', 'rainy evening'].map(value => <button key={value} onClick={() => setQuery(value)}>{value}</button>)}</div><Section title={searchTerm ? `Sounds for “${searchTerm}”` : 'Explore all sessions'} />{search.isFetching && <Loading />}{search.data?.tracks.length ? grid(search.data.tracks) : !search.isPending && <Empty text='No sounds found. Try another word or feeling.' />}</>}
        {route === 'library' && <><div className='page-heading'><div><p className='eyebrow'>KEEP THE GOOD ONES CLOSE</p><h1>Your library.</h1></div><button className='primary' onClick={() => { setPlaylistName(''); setCreateOpen(true); }}><Plus size={17} />New playlist</button></div><Section title='Your playlists' extra={<span className='subtle'>{personalPlaylists.length} collections</span>} /><div className='playlist-grid'>{personalPlaylists.map(item => <NavLink to={`/playlist/${item.id}`} className='playlist-card' key={item.id}><div className='playlist-art'><ListMusic size={38} /><span>{item.track_count}</span></div><h3>{item.name}</h3><p>{item.track_count} tracks<ChevronRight size={15} /></p></NavLink>)}<button className='playlist-create' onClick={() => { setPlaylistName(''); setCreateOpen(true); }}><Plus size={30} /><span>Create a playlist</span></button></div>{!!curatedPlaylists.length && <><Section title='Curated playlists' extra={<span className='subtle'>{curatedPlaylists.length} collections</span>} /><div className='playlist-grid'>{curatedPlaylists.map(item => <NavLink to={`/playlist/${item.id}`} className='playlist-card' key={item.id}><div className='playlist-art'><ListMusic size={38} /><span>{item.track_count}</span></div><h3>{item.name}</h3><p>{item.track_count} tracks<ChevronRight size={15} /></p></NavLink>)}</div></>}<Section title='Saved for another moment' extra={<span className='subtle'>{library.data?.tracks.length || 0} tracks</span>} />{library.isPending ? <Loading /> : library.data?.tracks.length ? grid(library.data.tracks) : <Empty text='Tap a heart on any track to keep it here.' />}</>}
        {route === 'playlist' && <>{details.isPending ? <Loading /> : details.data && <><section className='playlist-hero'><div className='playlist-art'><ListMusic size={58} /></div><div><p className='eyebrow'>{details.data.is_curated ? 'CURATED PLAYLIST' : 'YOUR PLAYLIST'}</p><h1>{details.data.name}</h1><p className='muted'>{details.data.description || 'A collection of moments, chosen by you.'}</p><span className='subtle'>{list.length} tracks · {time(list.reduce((sum, track) => sum + track.duration_ms, 0))}</span></div></section><div className='playlist-toolbar'><button className='primary' disabled={!list.length || action.isPending} onClick={() => playPlaylist(false)}><Play size={16} fill='currentColor' />Play playlist</button><button className='secondary' disabled={!list.length || action.isPending} onClick={() => playPlaylist(true)}><Shuffle size={17} />Shuffle</button>{!details.data.is_curated && <><button className='secondary' onClick={() => setAddToPlaylist(true)}><Plus size={17} />Add tracks</button><button className='text-button' onClick={() => { setPlaylistName(details.data!.name); setRenameOpen(true); }}>Rename</button><button aria-label='Delete playlist' className='delete-button' onClick={() => setDeleteOpen(true)}><Trash2 size={18} /></button></>}</div>{!list.length ? <Empty text='Start with a sound you love. Add tracks to build your playlist.' /> : <ol className='playlist-tracks'>{list.map((track, index) => <li key={track.id}><span className='row-number'>{index + 1}</span><button className='row-play' aria-label={`Play ${track.title}`} onClick={() => start(list, index)}><img src={track.artwork_url} alt='' /><Play size={15} /></button><div className='row-title'><strong>{track.title}</strong><span>{track.artist}</span></div><span className='row-duration'>{time(track.duration_ms)}</span>{!details.data?.is_curated && <div className='row-actions'><button aria-label={`Move ${track.title} up`} disabled={index === 0 || action.isPending} onClick={() => reorder(index, -1)}><ArrowUp size={17} /></button><button aria-label={`Move ${track.title} down`} disabled={index === list.length - 1 || action.isPending} onClick={() => reorder(index, 1)}><ArrowDown size={17} /></button><button aria-label={`Remove ${track.title}`} disabled={action.isPending} onClick={() => action.mutate(() => api(`/playlists/${playlistId}/tracks/${track.id}`, json('DELETE')))}><X size={17} /></button></div>}</li>)}</ol>}</> }</>}
        <p className='page-foot'><AudioLines size={15} />A little space to listen.<span>Waveform originals</span></p>
      </main>
    </div>
    <nav className='bottom-nav' aria-label='Mobile navigation'><NavLink to='/' end><HomeIcon size={21} />Home</NavLink><NavLink to='/search'><Search size={21} />Search</NavLink><NavLink to='/library'><Library size={21} />Library</NavLink></nav>
    {profileOpen && <Modal title='Your listening space' close={() => setProfileOpen(false)}><Profiles close={() => { setProfileOpen(false); navigate('/'); }} /><button className='text-button signout' onClick={async () => { await flushEvents(); player.reset(); setSession(null); }}>Sign out</button></Modal>}
    {settingsOpen && <Modal title='Make it feel like you' close={() => setSettingsOpen(false)}><form className='settings-form' onSubmit={event => { event.preventDefault(); action.mutate(async () => { const preferences = await api<Preferences>('/me/preferences', json('PUT', prefs)); setSession({ ...session, user: { ...session.user, preferences } }); setSettingsOpen(false); }); }}><label>Audio quality<select aria-label='Audio quality' value={prefs.audio_quality} onChange={event => setPrefs({ ...prefs, audio_quality: event.target.value as Preferences['audio_quality'] })}><option value='auto'>Automatic</option><option value='96'>96 kbps · lighter streaming</option><option value='192'>192 kbps · higher quality</option></select></label><label>How closely should music follow your mood?<input aria-label='Mood sensitivity' type='range' min='0' max='1' step='.05' value={prefs.ai_sensitivity} onChange={event => setPrefs({ ...prefs, ai_sensitivity: Number(event.target.value) })} /></label><label>Your usual energy<input aria-label='Usual energy' type='range' min='0' max='1' step='.05' value={prefs.mood_calibration.energy} onChange={event => setPrefs({ ...prefs, mood_calibration: { ...prefs.mood_calibration, energy: Number(event.target.value) } })} /><span className='range-labels'><small>Calm</small><small>Energetic</small></span></label><label>Your usual tone<input aria-label='Usual tone' type='range' min='0' max='1' step='.05' value={prefs.mood_calibration.valence} onChange={event => setPrefs({ ...prefs, mood_calibration: { ...prefs.mood_calibration, valence: Number(event.target.value) } })} /><span className='range-labels'><small>Reflective</small><small>Bright</small></span></label><button className='primary' disabled={action.isPending}>Save preferences</button><div><h3>Your mood data</h3><p className='muted'>Mood text and results are kept for up to 30 days. Clear them and your saved mood queue now. Your library and listening history stay available.</p><button type='button' className='secondary' disabled={action.isPending} onClick={() => action.mutate(async () => { await api('/me/mood-data', json('DELETE')); setMood(''); setVoiceDuration(null); setConsent(false); setMoodPoint({ valence: .65, energy: .2 }); setSettingsOpen(false); setNotice('Your mood data has been cleared.'); })}>Clear my mood data</button></div>{action.error && <p role='alert' className='error'>{action.error.message}</p>}</form></Modal>}
    {(createOpen || renameOpen) && <Modal title={createOpen ? 'Create a playlist' : 'Rename playlist'} close={() => { setCreateOpen(false); setRenameOpen(false); }}><form className='settings-form' onSubmit={event => { event.preventDefault(); action.mutate(async () => { const item = await api<Playlist>(createOpen ? '/playlists' : `/playlists/${playlistId}`, json(createOpen ? 'POST' : 'PATCH', { name: playlistName.trim() })); setCreateOpen(false); setRenameOpen(false); navigate(`/playlist/${item.id}`); }); }}><label htmlFor='playlist-name'>Playlist name</label><input id='playlist-name' required maxLength={100} value={playlistName} onChange={event => setPlaylistName(event.target.value)} autoFocus /><button className='primary' disabled={!playlistName.trim() || action.isPending}>{createOpen ? 'Create playlist' : 'Save name'}</button>{action.error && <p className='error' role='alert'>{action.error.message}</p>}</form></Modal>}
    {deleteOpen && <Modal title='Delete this playlist?' close={() => setDeleteOpen(false)}><p className='muted'>“{details.data?.name}” will be removed from your library. You can still find its tracks in the original sessions.</p><div className='dialog-actions'><button className='secondary' onClick={() => setDeleteOpen(false)}>Keep playlist</button><button className='danger' disabled={action.isPending} onClick={() => action.mutate(async () => { await api(`/playlists/${playlistId}`, json('DELETE')); setDeleteOpen(false); navigate('/library'); })}>Delete playlist</button></div></Modal>}
    {addTrack && <Modal title={`Add ${addTrack.title}`} close={() => setAddTrack(null)}><p className='muted'>Choose a playlist for this sound.</p><div className='add-options'>{personalPlaylists.map(item => <button disabled={action.isPending} key={item.id} onClick={() => action.mutate(async () => { await api(`/playlists/${item.id}/tracks`, json('POST', { track_ids: [addTrack.id] })); setAddTrack(null); })}><ListMusic size={20} /><span>{item.name}</span><Plus size={17} /></button>)}</div>{!personalPlaylists.length && <p>Create your first playlist in Your library.</p>}{action.error && <p className='error' role='alert'>{action.error.message}</p>}</Modal>}
    {addToPlaylist && <Modal title='Add tracks' close={() => setAddToPlaylist(false)}><p className='muted'>Build your collection from the original sessions.</p><div className='add-options'>{catalog.data?.tracks.map(track => { const included = list.some(item => item.id === track.id); return <button disabled={included || action.isPending} key={track.id} onClick={() => action.mutate(() => api(`/playlists/${playlistId}/tracks`, json('POST', { track_ids: [track.id] })))}><img src={track.artwork_url} alt='' /><span>{track.title}</span>{included ? <Check size={18} /> : <Plus size={18} />}</button>; })}</div>{action.error && <p className='error' role='alert'>{action.error.message}</p>}</Modal>}
  </div>;
}

function Section({ title, eyebrow, extra }: { title: string; eyebrow?: string; extra?: ReactNode }) { return <div className='section-heading collection-heading'><div>{eyebrow && <p className='eyebrow'>{eyebrow}</p>}<h2>{title}</h2></div>{extra}</div>; }
function Loading() { return <p role='status' className='loading'><Loader2 className='spin' size={19} />Finding your frequency…</p>; }
function Empty({ text }: { text: string }) { return <div className='empty-state'><AudioLines size={30} /><p>{text}</p></div>; }

function IdentityCallback() {
  const navigate = useNavigate();
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    void completeSignIn().then(session => {
      if (active) { usePlayer.getState().reset(); useSession.getState().set(session); navigate('/', { replace: true }); }
    }).catch(reason => { if (active) setError(reason instanceof Error ? reason.message : 'Sign-in failed.'); });
    return () => { active = false; };
  }, [navigate]);
  return <main id='main-content' className='welcome'><h1>Welcome to Waveform.</h1>{error ? <><p role='alert'>{error}</p><a href='/'>Return to sign-in</a></> : <p role='status'>Verifying your sign-in…</p>}</main>;
}

function ListenerRoot() {
  const session = useSession(s => s.session);
  const location = useLocation();
  return <><a className='skip-link' href='#main-content'>Skip to music</a>{location.pathname === '/auth/callback' ? <IdentityCallback /> : session ? <Listener key={session.user.id} /> : <Welcome />}<PlayerBar /></>;
}

export default function ListenerApp() { return <BrowserRouter><ListenerRoot /></BrowserRouter>; }
