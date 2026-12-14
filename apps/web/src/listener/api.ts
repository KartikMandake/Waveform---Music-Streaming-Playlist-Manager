import { QueryClient } from '@tanstack/react-query';
import { create } from 'zustand';
import type { Session } from './types';

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');

export const queryClient = new QueryClient({ defaultOptions: { queries: { staleTime: 20000, retry: 1, refetchOnWindowFocus: true } } });
function storedSession(): Session | null {
  try { return JSON.parse(sessionStorage.getItem('waveform-session') || 'null'); } catch { return null; }
}
export const useSession = create<{ session: Session | null; set: (value: Session | null) => void }>(set => ({
  session: storedSession(), set: session => {
    if (session) sessionStorage.setItem('waveform-session', JSON.stringify(session));
    else sessionStorage.removeItem('waveform-session');
    queryClient.clear(); set({ session });
  },
}));

export async function api<T>(path: string, options: RequestInit = {}, token = useSession.getState().session?.access_token): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers } });
  if (!response.ok) {
    let message = 'Music is unavailable right now. Please try again.';
    try { const body = await response.json(); if (typeof body.detail === 'string') message = body.detail; } catch { /* proxy may return HTML */ }
    if (response.status === 401 && token === useSession.getState().session?.access_token) useSession.getState().set(null);
    throw new Error(response.status === 429 ? 'A few too many requests. Please wait a minute and try again.' : message);
  }
  return response.status === 204 ? undefined as T : response.json();
}
export const json = (method: string, body?: unknown): RequestInit => ({ method, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
export const refreshUserData = () => queryClient.invalidateQueries({ predicate: query => query.queryKey[0] !== 'catalog' });
