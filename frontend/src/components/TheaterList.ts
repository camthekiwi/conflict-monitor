import { bandColor, bandOf, esc, h, hhmmss, round0 } from '../dom';
import type { Sector } from '../types';

export function TheaterList(onSelect: (code: string) => void) {
  const listEl = h('div', { id: 'entity-list', style: 'overflow-y: auto;' });
  const updated = h('span', { id: 'idxUpdated', style: 'font-size:8px;color:var(--text-muted);' });

  const header = h('div', { class: 'panel-header' });
  header.append(h('span', {}, 'MONITORED THEATERS'), updated);

  const el = h('aside', { class: 'col col-scroll', style: 'width: 320px;' }, header, listEl);

  function update(sectors: Sector[], selectedCode: string | null): void {
    const sorted = [...sectors].sort((a, b) => b.risk - a.risk);
    listEl.replaceChildren();

    for (const s of sorted) {
      const color = bandColor(bandOf(s.risk));
      const isActive = s.code === selectedCode;

      const row = h('div', { class: `entity-row${isActive ? ' active' : ''}` });
      row.innerHTML = `
        <div>
          <div style="font-weight: 600; color: ${isActive ? 'var(--cyan-accent)' : 'var(--text-main)'}">${esc(s.name)}</div>
          <div style="color: var(--text-muted); font-size: 10px; margin-top: 2px;">SECTOR ${esc(s.code)} · PRIOR ${round0(s.structuralPrior)}</div>
        </div>
        <div class="tabular-nums" style="font-weight: bold; font-size: 15px; color: ${color};">${round0(s.risk)}</div>
      `;
      row.addEventListener('click', () => onSelect(s.code));
      listEl.append(row);
    }

    if (sectors.length) {
      updated.textContent = `UPD ${hhmmss(sectors[0].lastUpdated)} UTC`;
    }
  }

  return { el, update };
}
