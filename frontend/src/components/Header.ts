import { h, hhmmss } from '../dom';

const SYNC_CIRC = 87.9;

export interface HeaderVM {
  connected: boolean;
  secondsToSync: number;
  syncInterval: number;
  generatedAt: string | null;
}

export function Header() {
  const badge = h('div', { class: 'sim-badge', id: 'hudStatusBadge' });
  badge.innerHTML = '<span class="dot"></span>LIVE PIPELINE';

  const clockTime = h('div', { class: 'time', id: 'clockTime' }, '--:--:--');

  const syncFill = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
  syncFill.setAttribute('class', 'fill');
  syncFill.setAttribute('cx', '17');
  syncFill.setAttribute('cy', '17');
  syncFill.setAttribute('r', '14');
  syncFill.setAttribute('stroke-dasharray', String(SYNC_CIRC));
  syncFill.setAttribute('stroke-dashoffset', '0');

  const syncNum = h('div', { class: 'num', id: 'syncNum' }, '30');

  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('width', '28');
  svg.setAttribute('height', '28');
  svg.setAttribute('viewBox', '0 0 34 34');
  const track = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
  track.setAttribute('class', 'track');
  track.setAttribute('cx', '17');
  track.setAttribute('cy', '17');
  track.setAttribute('r', '14');
  svg.append(track, syncFill);

  const ring = h('div', { class: 'sync-ring', style: 'width:28px; height:28px;' });
  ring.append(svg, syncNum);

  const connPulse = h('span', { class: 'pulse', id: 'connectionPulse' });
  const connText = h('span', { id: 'connectionText' }, 'OFFLINE');

  const el = h('header', { class: 'hud-header' },
    (() => {
      const brand = h('div', { class: 'brand' });
      brand.innerHTML =
        '<svg width="22" height="22" viewBox="0 0 30 30" style="vertical-align: middle; margin-right: 6px;">' +
        '<circle cx="15" cy="15" r="13" fill="none" stroke="#3A4657" stroke-width="1.5"/>' +
        '<circle cx="15" cy="15" r="8.5" fill="none" stroke="#5EC8C0" stroke-width="1.5"/>' +
        '<circle cx="15" cy="15" r="2.4" fill="#E8A33D"/>' +
        '<line x1="15" y1="1" x2="15" y2="6" stroke="#5EC8C0" stroke-width="1.5"/></svg>' +
        '<span style="letter-spacing: 1.5px;">ARGUS-9 // CONFLICT ESCALATION MONITOR</span>';
      return brand;
    })(),
    h('div', { class: 'header-right' },
      badge,
      (() => {
        const cb = h('div', { class: 'clock-block' });
        cb.append(clockTime, h('div', { class: 'zone' }, 'UTC'));
        return cb;
      })(),
      (() => {
        const wrap = h('div', {
          style: 'display:flex; gap: 12px; align-items:center; border-left: 1px solid var(--border-color); padding-left: 16px;',
        });
        wrap.append(
          h('span', { style: 'color: var(--text-muted); font-size: 10px; letter-spacing: 1px;' }, 'NEXT RECOMPUTE:'),
          ring,
        );
        return wrap;
      })(),
      (() => {
        const chip = h('div', { class: 'live-chip', style: 'margin-left: 8px;' });
        chip.append(connPulse, connText);
        return chip;
      })(),
    ),
  );

  function tickClock(): void {
    clockTime.textContent = hhmmss(new Date().toISOString());
  }

  function update(vm: HeaderVM): void {
    const frac = Math.max(0, Math.min(1, vm.secondsToSync / vm.syncInterval));
    syncNum.textContent = String(Math.max(0, vm.secondsToSync));
    syncFill.setAttribute('stroke-dashoffset', String(SYNC_CIRC * frac));

    if (vm.connected) {
      connPulse.classList.add('connected');
      connText.textContent = 'ONLINE';
      badge.classList.remove('offline');
    } else {
      connPulse.classList.remove('connected');
      connText.textContent = 'OFFLINE';
      badge.classList.add('offline');
    }
  }

  return { el, update, tickClock };
}
