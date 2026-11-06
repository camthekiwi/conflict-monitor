// Small DOM + formatting helpers shared by the components.

import type { RiskBand } from './types';

export function h<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  attrs: Record<string, string> = {},
  ...children: (Node | string)[]
): HTMLElementTagNameMap[K] {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') el.className = v;
    else if (k === 'style') el.setAttribute('style', v);
    else el.setAttribute(k, v);
  }
  for (const c of children) {
    el.append(typeof c === 'string' ? document.createTextNode(c) : c);
  }
  return el;
}

/** Escape untrusted text before it goes anywhere near innerHTML. */
export function esc(value: unknown): string {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export const fmt1 = (v: number | null | undefined): string =>
  v == null || Number.isNaN(v) ? '—' : (Math.round(v * 10) / 10).toFixed(1);

export const round0 = (v: number | null | undefined): string =>
  v == null || Number.isNaN(v) ? '—' : String(Math.round(v));

export function bandOf(score: number): RiskBand {
  if (score < 25) return 'NOMINAL';
  if (score < 50) return 'GUARDED';
  if (score < 70) return 'ELEVATED';
  if (score < 85) return 'HIGH';
  return 'SEVERE';
}

export function bandColor(b: RiskBand): string {
  switch (b) {
    case 'NOMINAL': return '#6FCF97';
    case 'GUARDED': return '#5EC8C0';
    case 'ELEVATED': return '#E8A33D';
    case 'HIGH': return '#DD8A4A';
    case 'SEVERE': return '#E84D4D';
    default: return 'var(--text-muted)';
  }
}

export function hhmmss(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? '--:--:--'
    : d.toISOString().substring(11, 19);
}

export function flash(el: HTMLElement): void {
  el.classList.add('flash');
  setTimeout(() => el.classList.remove('flash'), 500);
}
