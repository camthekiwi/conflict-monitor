import type { DashboardState, MethodologyResponse } from './types';

// Vite proxies /api -> backend (see vite.config.ts). Override with VITE_API_BASE.
const API_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '');

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, { headers: { Accept: 'application/json' } });
  if (!res.ok) throw new Error(`${path} -> ${res.status} ${res.statusText}`);
  return res.json() as Promise<T>;
}

export const fetchState = () => getJson<DashboardState>('/api/state');
export const fetchMethodology = () => getJson<MethodologyResponse>('/api/methodology');
