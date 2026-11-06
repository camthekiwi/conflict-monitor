import { bandColor, esc, fmt1, h, hhmmss, round0 } from '../dom';
import type {
  BriefCard,
  DashboardState,
  DomainTelemetry,
  MethodologyResponse,
  Sector,
  Tab,
} from '../types';

function sparklinePoints(history: number[]): string {
  if (history.length < 2) return '';
  const min = Math.min(...history);
  const max = Math.max(...history);
  const span = max - min || 1;
  return history
    .map((v, i) => {
      const x = (i / (history.length - 1)) * 100;
      const y = 20 - ((v - min) / span) * 17 - 1.5;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
}

export function ProvenancePanel(onTabChange: (t: Tab) => void) {
  const tabSignals = h('button', { id: 'tabSignals', class: 'active' }, 'SIGNAL FEED');
  const tabBrief = h('button', { id: 'tabBrief' }, 'BRIEF');
  const tabAudit = h('button', { id: 'tabAudit' }, 'AUDIT & PROVENANCE');
  tabSignals.addEventListener('click', () => onTabChange('SIGNALS'));
  tabBrief.addEventListener('click', () => onTabChange('BRIEF'));
  tabAudit.addEventListener('click', () => onTabChange('AUDIT'));

  const tabs = h('div', { class: 'right-tabs' }, tabSignals, tabBrief, tabAudit);

  const paneSignals = h('div', { class: 'pane col-scroll', id: 'paneSignals' });
  const paneBrief = h('div', { class: 'pane col-scroll hidden-view', id: 'paneBrief' });
  const auditContent = h('div', { id: 'audit-panel-content' });
  const paneAudit = h('div', {
    class: 'pane col-scroll hidden-view', id: 'paneAudit', style: 'padding: 16px;',
  }, auditContent);

  const panes = h('div', { class: 'right-panes' }, paneSignals, paneBrief, paneAudit);
  const el = h('aside', { class: 'col', style: 'width: 380px;' }, tabs, panes);

  function renderSignals(domains: DomainTelemetry[]): void {
    paneSignals.replaceChildren();
    for (const d of domains) {
      const color = d.isLive ? bandColor(d.status) : 'var(--text-muted)';
      const statusText = d.isLive ? d.status : 'NO LIVE FEED';
      const card = h('div', { class: `signal-panel ${d.isLive ? '' : 'not-live'}` });
      card.innerHTML = `
        <div class="signal-head">
          <span class="signal-title">${esc(d.label)}${d.isLive ? '' : ' <span style="color:var(--text-faint);font-size:8px;">[OFFLINE]</span>'}</span>
          <span class="signal-status">
            <span class="dot" style="background:${color};box-shadow: 0 0 5px ${color}"></span>
            <span style="color:${color}">${esc(statusText)}</span>
          </span>
        </div>
        <div class="signal-metric-row">
          <div class="signal-metric">
            <span class="val">${d.isLive ? fmt1(d.value) : '--'}</span>
            <span class="unit">${esc(d.unit)}</span>
          </div>
        </div>
        <svg class="spark" viewBox="0 0 100 22" preserveAspectRatio="none">
          <polyline fill="none" stroke-width="1.4" stroke="${color}" points="${d.isLive ? sparklinePoints(d.history) : ''}"/>
        </svg>
      `;
      paneSignals.append(card);
    }
  }

  function renderBriefs(briefs: BriefCard[]): void {
    paneBrief.replaceChildren();
    if (!briefs.length) {
      paneBrief.innerHTML =
        '<div style="padding:16px; color:var(--text-muted); font-size:10.5px;">No band-change events recorded. Briefs are emitted only when a theater crosses into a higher risk band — never generated synthetically.</div>';
      return;
    }
    for (const b of briefs) {
      const card = h('div', { class: 'brief-card' });
      card.innerHTML = `
        <div class="brief-top">
          <span class="brief-tag" style="color:var(--amber);border-color:var(--amber-dim)">${esc(b.tag)}</span>
          <span class="brief-ts">${hhmmss(b.timestamp)} UTC</span>
        </div>
        <div class="brief-headline">${esc(b.headline)}</div>
        <div class="brief-body">${esc(b.body)}</div>
        <div class="brief-refs">REF: SECTOR ${esc(b.refSectorCode)} · COMPOSITE ${round0(b.compositeScore)}</div>
      `;
      paneBrief.append(card);
    }
  }

  function renderAudit(
    s: Sector | null,
    data: DashboardState,
    method: MethodologyResponse | null,
  ): void {
    if (!s) {
      auditContent.innerHTML = '<div style="color:var(--text-muted);">No theater selected.</div>';
      return;
    }
    const chips = (items: string[], cls: string) =>
      items.length
        ? items.map((x) => `<span class="${cls}" style="font-size: 8.5px; padding: 2px 6px;">${esc(x)}</span>`).join('')
        : '<span style="color:var(--text-muted); font-size:9.5px;">None</span>';

    const methodBlock = method
      ? `
        <div style="margin-top:14px; font-size:10px; line-height:1.6; color:var(--text-muted);">
          <div><b style="color:var(--text-dim);">NORMALIZATION</b><br>${esc(method.normalization)}</div>
          <div style="margin-top:8px;"><b style="color:var(--text-dim);">MISSING DATA</b><br>${esc(method.missingDataPolicy)}</div>
          <div style="margin-top:8px;"><b style="color:var(--text-dim);">DE-ESCALATION LAG</b><br>${esc(method.deEscalationLag)}</div>
          <div style="margin-top:8px;"><b style="color:var(--text-dim);">CLUSTERING</b><br>${esc(method.clusteringSynergyPenalty)}</div>
        </div>`
      : '';

    auditContent.innerHTML = `
      <div style="font-size: 11px; color: var(--cyan-accent); margin-bottom: 10px; font-weight:600; letter-spacing: 0.5px;">DATA PROVENANCE & INTEGRITY — ${esc(s.name)}</div>
      <p style="color: var(--text-muted); font-size: 10.5px; line-height: 1.5; margin-bottom: 14px;">${esc(s.provenanceNotice)}</p>
      <div style="display:flex; justify-content:space-between; font-size:10px; color:var(--text-muted); margin-bottom:12px;">
        <span>DATA COMPLETENESS (this theater)</span>
        <span class="tabular-nums" style="font-weight:bold; color:${s.dataCompleteness < 0.6 ? 'var(--danger-red)' : 'var(--cyan-accent)'};">${Math.round(s.dataCompleteness * 100)}%</span>
      </div>
      <div style="margin-bottom: 14px; border-bottom: 1px solid var(--border-color); padding-bottom: 10px;">
        <div style="color: var(--cyan-accent); font-size: 9.5px; margin-bottom: 6px; font-weight: bold; letter-spacing: 0.5px;">ACTIVE INGESTED SOURCES</div>
        <div style="display:flex; flex-wrap: wrap; gap: 6px;">${chips(s.integratedSources, 'status-active-badge')}</div>
      </div>
      <div style="margin-bottom: 14px; border-bottom: 1px solid var(--border-color); padding-bottom: 10px;">
        <div style="color: var(--danger-red); font-size: 9.5px; margin-bottom: 6px; font-weight: bold; letter-spacing: 0.5px;">UNINTEGRATED / GATED FEEDS</div>
        <div style="display:flex; flex-wrap: wrap; gap: 6px;">${chips(s.unintegratedSources, 'no-feed-badge')}</div>
      </div>
      <div style="background: var(--bg-primary); border: 1px solid var(--border-color); padding: 8px 10px;">
        <div style="color: var(--text-muted); font-size: 9px; letter-spacing: 0.5px;">SCORING MODEL ENGINE</div>
        <div style="color: var(--text-main); font-size: 10.5px; font-weight: bold; margin-top: 2px;">${esc(s.scoringVersion)}</div>
        <div style="color: var(--text-muted); font-size: 9px; margin-top: 4px;">structural ${data.sectors.length ? fmt1(method?.structuralPriorWeight ?? 0.35) : '0.35'} · behavioral ${fmt1(method?.behavioralWeight ?? 0.65)}</div>
      </div>
      ${methodBlock}
    `;
  }

  function setActiveTab(tab: Tab): void {
    tabSignals.classList.toggle('active', tab === 'SIGNALS');
    tabBrief.classList.toggle('active', tab === 'BRIEF');
    tabAudit.classList.toggle('active', tab === 'AUDIT');
    paneSignals.classList.toggle('hidden-view', tab !== 'SIGNALS');
    paneBrief.classList.toggle('hidden-view', tab !== 'BRIEF');
    paneAudit.classList.toggle('hidden-view', tab !== 'AUDIT');
  }

  function update(
    data: DashboardState,
    selected: Sector | null,
    tab: Tab,
    method: MethodologyResponse | null,
  ): void {
    renderSignals(data.domains);
    renderBriefs(data.briefs);
    renderAudit(selected, data, method);
    setActiveTab(tab);
  }

  return { el, update };
}
