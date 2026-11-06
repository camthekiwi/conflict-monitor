import { bandColor, bandOf, esc, flash, fmt1, h, round0 } from '../dom';
import type { DashboardState, Sector, View } from '../types';

const RADAR_SVG = `
  <div class="radar-wrap" id="radarWrap">
    <svg viewBox="0 0 200 200" width="100%" height="100%">
      <circle cx="100" cy="100" r="40" fill="none" stroke="#1D2531" stroke-width="1"/>
      <circle cx="100" cy="100" r="70" fill="none" stroke="#1D2531" stroke-width="1"/>
      <circle cx="100" cy="100" r="98" fill="none" stroke="#232B38" stroke-width="1"/>
      <line x1="100" y1="2" x2="100" y2="198" stroke="#1D2531" stroke-width="1"/>
      <line x1="2" y1="100" x2="198" y2="100" stroke="#1D2531" stroke-width="1"/>
      <line x1="29" y1="29" x2="171" y2="171" stroke="#171D27" stroke-width="1"/>
      <line x1="171" y1="29" x2="29" y2="171" stroke="#171D27" stroke-width="1"/>
      <g class="sweep-group">
        <defs>
          <radialGradient id="sweepGrad" cx="0" cy="0" r="1">
            <stop offset="0%" stop-color="#5EC8C0" stop-opacity="0.32"/>
            <stop offset="100%" stop-color="#5EC8C0" stop-opacity="0"/>
          </radialGradient>
        </defs>
        <path d="M100,100 L100,2 A98,98 0 0,1 158.8,25.3 Z" fill="url(#sweepGrad)"/>
        <line x1="100" y1="100" x2="100" y2="2" stroke="#8FE0D8" stroke-width="1.3" opacity="0.85"/>
      </g>
      <g id="blipLayer"></g>
    </svg>
    <div class="radar-corners"><span></span><span></span><span></span><span></span></div>
  </div>
  <div class="globe-wrap hidden-view" id="globeWrap">
    <svg viewBox="0 0 200 200" width="100%" height="100%" style="perspective:600px;">
      <circle cx="100" cy="100" r="90" fill="#0D1D1C" stroke="#2E5C58" stroke-width="1"/>
      <g class="globe-rotator" style="transform-style:preserve-3d;">
        <ellipse cx="100" cy="100" rx="90" ry="90" fill="none" stroke="#1D3B39" stroke-width="1"/>
        <ellipse cx="100" cy="100" rx="60" ry="90" fill="none" stroke="#1D3B39" stroke-width="1"/>
        <ellipse cx="100" cy="100" rx="26" ry="90" fill="none" stroke="#1D3B39" stroke-width="1"/>
        <ellipse cx="100" cy="100" rx="90" ry="26" fill="none" stroke="#1D3B39" stroke-width="1"/>
        <ellipse cx="100" cy="100" rx="90" ry="58" fill="none" stroke="#1D3B39" stroke-width="1"/>
        <g id="globeMarkers"></g>
      </g>
    </svg>
  </div>
`;

const DOMAIN_LABELS: Record<string, string> = {
  mil: 'MILITARY / OSINT',
  mar: 'MARITIME',
  mkt: 'MARKETS',
  osi: 'OSINT / MEDIA',
  avi: 'AVIATION',
  dip: 'DIPLOMATIC',
  cyb: 'CYBER',
};

function projectGlobe(lat: number, lon: number) {
  return {
    x: 100 + 90 * Math.sin((lon * Math.PI) / 180) * 0.9,
    y: 100 - 90 * Math.sin((lat * Math.PI) / 180) * 0.65,
  };
}

function svg(tag: string, attrs: Record<string, string>): SVGElement {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag) as SVGElement;
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  return el;
}

export function SituationGauge(
  onSelect: (code: string) => void,
  onViewChange: (v: View) => void,
) {
  const btnRadar = h('button', { id: 'btnRadar', class: 'active' }, 'RADAR');
  const btnGlobe = h('button', { id: 'btnGlobe' }, 'GLOBE');
  btnRadar.addEventListener('click', () => onViewChange('RADAR'));
  btnGlobe.addEventListener('click', () => onViewChange('GLOBE'));

  const viewToggle = h('div', { class: 'view-toggle' }, btnRadar, btnGlobe);
  const header = h('div', { class: 'panel-header' });
  header.append(h('span', {}, 'SITUATION DISPLAY & COMPOSITE SCORING'), viewToggle);

  const viewfinder = h('div', { class: 'viewfinder-card', id: 'viewfinder-display' });
  viewfinder.innerHTML =
    '<div style="text-align: center; color: var(--text-muted); padding: 20px 0;">AWAITING PIPELINE DATA SYNC...</div>';

  const displayStack = h('div', {
    class: 'display-stack',
    style: 'margin: 16px auto; width: 100%; max-width: 300px; aspect-ratio: 1 / 1; flex: 0 0 auto;',
  });
  displayStack.innerHTML = RADAR_SVG;

  const grid = h('div', {
    id: 'domain-breakdown-grid',
    style: 'display:grid; grid-template-columns: 1fr 1fr; gap: 8px;',
  });
  const gridWrap = h('div', { style: 'padding: 16px; border-top: 1px solid var(--border-color);' });
  gridWrap.append(
    h('div', {
      style: 'font-size: 11px; color: var(--cyan-accent); margin-bottom: 12px; font-weight:600; letter-spacing: 0.5px;',
    }, 'THEATER DOMAIN BREAKDOWN'),
    grid,
  );

  const el = h('section', {
    class: 'col col-scroll',
    style: 'flex: 1; border-left: 1px solid var(--border-color); border-right: 1px solid var(--border-color);',
  }, header, viewfinder, displayStack, gridWrap);

  function renderViewfinder(s: Sector, global: DashboardState): void {
    const band = bandOf(s.risk);
    const color = bandColor(band);
    const gBand = global.bandName;
    const completeness = Math.round(s.dataCompleteness * 100);

    viewfinder.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <span style="letter-spacing: 1px; color: var(--text-muted); font-size: 10px;">MONITORED THEATER</span>
        <span class="status-active-badge" style="border-color:${color}; color:${color}; background:transparent;">${esc(band)}</span>
      </div>
      <h2 style="margin: 8px 0 12px 0; font-size: 18px; color: var(--text-main); font-weight: bold;">${esc(s.name)}</h2>
      <div style="display:flex; align-items:center; gap: 24px;">
        <div class="gauge-num tabular-nums" id="gaugeNumVal" style="color: ${color};">${round0(s.risk)}</div>
        <div style="color: var(--text-muted); font-size: 10.5px; line-height: 1.6;">
          <div>STRUCTURAL PRIOR (0.35): <span class="tabular-nums" style="color:var(--text-main); font-weight:bold;">${fmt1(s.structuralPrior)}</span></div>
          <div>FAST BEHAVIORAL (0.65): <span class="tabular-nums" style="color:var(--text-main); font-weight:bold;">${s.fastLayerScore == null ? 'NO LIVE FEED' : fmt1(s.fastLayerScore)}</span></div>
          <div>CLUSTER MULTIPLIER: <span class="tabular-nums" style="color:var(--text-main); font-weight:bold;">${fmt1(s.clusterMultiplier)}x</span></div>
          <div>DATA COMPLETENESS: <span class="tabular-nums" style="color:${completeness < 60 ? 'var(--danger-red)' : 'var(--text-main)'}; font-weight:bold;">${completeness}%</span></div>
        </div>
      </div>
      <div style="display:flex; justify-content:space-between; align-items:baseline; font-size: 10px; color: var(--text-muted); margin-top: 12px; border-top: 1px solid var(--border-color); padding-top: 8px;">
        <span>GLOBAL COMPOSITE</span>
        <span class="tabular-nums" style="color:${bandColor(gBand)}; font-weight:bold; font-size: 13px;">${round0(global.compositeRisk)} · ${esc(gBand)}</span>
      </div>
      <div style="font-size: 10px; line-height: 1.5; color: var(--text-dim); margin-top: 8px;">
        ${esc(global.assessmentText)}
      </div>
    `;
    const numVal = document.getElementById('gaugeNumVal');
    if (numVal) flash(numVal);
  }

  function renderGrid(s: Sector): void {
    grid.replaceChildren();
    const entries = Object.entries(s.domainBreakdown).sort(
      (a, b) => (b[1].score ?? -1) - (a[1].score ?? -1),
    );
    for (const [domId, data] of entries) {
      const label = DOMAIN_LABELS[domId] ?? domId.toUpperCase();
      const isActive = data.status === 'ACTIVE' && data.score != null;
      const color = isActive ? bandColor(bandOf(data.score as number)) : 'var(--text-muted)';
      const detail = isActive
        ? esc(data.indicators.map((i) => i.source).join(', ') || 'live')
        : esc(data.note ?? 'Feed unconfigured');

      const card = h('div', {
        style: 'background: var(--bg-primary); border: 1px solid var(--border-color); padding: 8px 10px;',
      });
      card.innerHTML = `
        <div style="display:flex; justify-content:space-between; margin-bottom: 4px; align-items: center;">
          <span style="color: var(--text-dim); font-weight:600; font-size: 9.5px; letter-spacing: 0.5px;">${esc(label)}</span>
          ${isActive
            ? `<span class="tabular-nums" style="color:${color}; font-weight:bold; font-size: 11px;">${fmt1(data.score)}</span>`
            : '<span class="no-feed-badge" style="font-size: 8px; padding: 1px 4px;">NO LIVE FEED</span>'}
        </div>
        <div style="font-size: 9px; color: var(--text-muted); text-overflow: ellipsis; white-space: nowrap; overflow: hidden;">
          ${detail}
        </div>
      `;
      grid.append(card);
    }
  }

  function renderDisplay(sectors: Sector[], selectedCode: string | null, view: View): void {
    const radarWrap = el.querySelector('#radarWrap');
    const globeWrap = el.querySelector('#globeWrap');
    radarWrap?.classList.toggle('hidden-view', view !== 'RADAR');
    globeWrap?.classList.toggle('hidden-view', view !== 'GLOBE');
    btnRadar.classList.toggle('active', view === 'RADAR');
    btnGlobe.classList.toggle('active', view === 'GLOBE');

    const blipLayer = el.querySelector('#blipLayer');
    if (blipLayer) {
      blipLayer.replaceChildren();
      sectors.forEach((s, idx) => {
        const angle = (idx * 360) / sectors.length;
        const radius = 55 + (s.risk / 100) * 35;
        const rad = ((angle - 90) * Math.PI) / 180;
        const x = 100 + radius * Math.cos(rad);
        const y = 100 + radius * Math.sin(rad);
        const color = bandColor(bandOf(s.risk));
        const sel = s.code === selectedCode;

        const g = svg('g', { class: 'blip', style: 'cursor:pointer;' });
        g.append(svg('circle', {
          cx: String(x), cy: String(y), r: sel ? '20' : '14',
          fill: color, opacity: sel ? '0.15' : '0.08',
        }));
        if (sel) {
          g.append(svg('circle', {
            cx: String(x), cy: String(y), r: '8', fill: 'none',
            stroke: color, 'stroke-width': '1', 'stroke-dasharray': '2,2',
          }));
        }
        g.append(svg('circle', {
          class: 'core', cx: String(x), cy: String(y),
          r: String((sel ? 5.5 : 3.5) + (s.risk / 100) * 4.5), fill: color,
          style: `animation-delay:${(angle / 360) * 8}s`,
        }));
        g.addEventListener('click', () => onSelect(s.code));
        blipLayer.append(g);
      });
    }

    const markers = el.querySelector('#globeMarkers');
    if (markers) {
      markers.replaceChildren();
      for (const s of sectors) {
        const p = projectGlobe(s.latitude, s.longitude);
        const color = bandColor(bandOf(s.risk));
        const sel = s.code === selectedCode;
        const g = svg('g', { class: 'globe-marker', style: 'cursor:pointer;' });
        g.append(svg('circle', {
          cx: String(p.x), cy: String(p.y), r: sel ? '14' : '10',
          fill: color, opacity: sel ? '0.20' : '0.10',
        }));
        g.append(svg('circle', {
          class: 'core', cx: String(p.x), cy: String(p.y),
          r: String((sel ? 4.5 : 3) + (s.risk / 100) * 3.5), fill: color,
        }));
        g.addEventListener('click', () => onSelect(s.code));
        markers.append(g);
      }
    }
  }

  function update(
    data: DashboardState,
    selected: Sector | null,
    view: View,
  ): void {
    if (selected) {
      renderViewfinder(selected, data);
      renderGrid(selected);
    }
    renderDisplay(data.sectors, selected?.code ?? null, view);
  }

  return { el, update };
}
