import { esc, h, hhmmss } from '../dom';
import type { LogLine } from '../types';

export function Ticker() {
  const track = h('div', { class: 'ticker-track anim', id: 'tickerTrack' });
  const tag = h('div', {
    class: 'ticker-tag',
    style: 'background: var(--danger-red); color: white; padding: 0 8px; font-weight: bold; margin-right: 12px; font-size: 9.5px; height: 100%; display: flex; align-items: center;',
  }, 'STATUS');
  const el = h('footer', { class: 'ticker' }, tag, track);

  function update(logs: LogLine[], completeness: number): void {
    const status =
      `<span class="ticker-seg" style="color:var(--cyan-accent);"><b>//</b>DATA COMPLETENESS ${Math.round(completeness * 100)}% · MISSING FEEDS SHOWN AS NO LIVE FEED — NOT PADDED</span>`;
    const body = logs.length
      ? logs
          .slice(0, 10)
          .map((l) => `<span class="ticker-seg"><b>//</b>[${hhmmss(l.timestamp)}] ${esc(l.message)}</span>`)
          .join('')
      : '<span class="ticker-seg"><b>//</b>AWAITING SIGNALS...</span>';
    track.innerHTML = status + body + status + body;
  }

  return { el, update };
}
