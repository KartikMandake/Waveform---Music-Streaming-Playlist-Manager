import { api, json, refreshUserData, useSession } from './api';
type Event = { id: string; track_id: string; event_type: 'play' | 'skip' | 'complete'; position_ms: number; occurred_at: string };
type Batch = { key: string; events: Event[]; sealed?: boolean };
const storageKey = (id: string) => `waveform-events:${id}`;
const read = (id: string): Batch[] => { try { return JSON.parse(localStorage.getItem(storageKey(id)) || '[]'); } catch { return []; } };
const write = (id: string, data: Batch[]) => localStorage.setItem(storageKey(id), JSON.stringify(data));
const inFlight = new Set<string>();
export function playbackEvent(track: string, type: Event['event_type'], position: number) {
  const session = useSession.getState().session;
  if (!session) return;
  const batches = read(session.user.id);
  const event = { id: crypto.randomUUID(), track_id: track, event_type: type, position_ms: Math.max(0, Math.round(position)), occurred_at: new Date().toISOString() };
  const pending = batches[batches.length - 1];
  if (pending && !pending.sealed && pending.events.length < 100) pending.events.push(event);
  else batches.push({ key: crypto.randomUUID(), events: [event], sealed: false });
  write(session.user.id, batches.slice(-500));
}
export async function flushEvents() {
  const session = useSession.getState().session;
  if (!session || inFlight.has(session.user.id)) return;
  const id = session.user.id;
  inFlight.add(id);
  try {
    // Seal before sending; concurrent playback appends to a separate batch.
    const batches = read(id).map(batch => ({ ...batch, sealed: true }));
    if (!batches.length) return;
    write(id, batches);
    for (const batch of batches) {
      await api('/events', { ...json('POST', { events: batch.events }), headers: { 'Idempotency-Key': batch.key }, keepalive: true }, session.access_token);
      write(id, read(id).filter(item => item.key !== batch.key));
    }
    if (useSession.getState().session?.user.id === id) void refreshUserData();
  } catch { /* preserve acknowledged-key retries for reconnect; never switch their owner */ }
  finally { inFlight.delete(id); }
}
