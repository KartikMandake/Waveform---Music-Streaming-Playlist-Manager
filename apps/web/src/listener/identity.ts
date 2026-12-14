import { api, json } from './api';
import type { Session } from './types';

const key = 'waveform-oidc-pending';
const random = () => btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(32)))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=/g, '');

export async function beginSignIn() {
  const pending = { state: random(), nonce: random(), verifier: random(), created: Date.now() };
  const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(pending.verifier));
  const challenge = btoa(String.fromCharCode(...new Uint8Array(hash))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=/g, '');
  sessionStorage.setItem(key, JSON.stringify(pending));
  const data = await api<{ authorization_url: string }>('/auth/oidc/start', json('POST', { challenge, state: pending.state, nonce: pending.nonce }));
  window.location.assign(data.authorization_url);
}

// StrictMode mounts effects twice. Exchange a one-use code only once per page load.
let completion: Promise<Session> | undefined;
export function completeSignIn() {
  if (completion) return completion;
  completion = (async () => {
    const params = new URLSearchParams(window.location.search);
    const pending = JSON.parse(sessionStorage.getItem(key) || 'null');
    sessionStorage.removeItem(key);
    // Remove authorization responses from browser history before any API request.
    window.history.replaceState(null, '', '/auth/callback');
    if (params.has('error') || !pending || !params.get('code') || pending.state !== params.get('state') || Date.now()-pending.created > 600000 || Date.now()<pending.created) {
      throw new Error('Sign-in expired or was cancelled. Please start again.');
    }
    return api<Session>('/auth/oidc/exchange', json('POST', { code: params.get('code'), verifier: pending.verifier, nonce: pending.nonce }));
  })();
  return completion;
}
