export type Track = { id: string; title: string; artist: string; artwork_url: string; duration_ms: number; bpm: number; valence?: number; energy: number; tags: string[]; resume_position_ms?: number; why?: string };
export type Playlist = { id: string; name: string; description: string; is_curated?: boolean; track_count: number; tracks?: Track[] };
export type Preferences = { audio_quality: 'auto' | '96' | '192'; ai_sensitivity: number; mood_calibration: { valence: number; energy: number } };
export type User = { id: string; email: string; preferences: Preferences };
export type Session = { access_token: string; user: User };
export type Home = { user: User; recently_played: Track[]; recommendations: Track[]; playlists: Playlist[]; current_queue: Track[]; current_mood?: { valence: number; energy: number }; your_tracks_count: number };
export const time = (ms: number) => `${Math.floor(ms / 60000)}:${String(Math.floor(ms / 1000) % 60).padStart(2, '0')}`;
