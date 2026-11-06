import { fetchMethodology, fetchState } from './api';
import { h } from './dom';
import {
  getState,
  selectSector,
  selectedSector,
  setData,
  setDisconnected,
  setTab,
  setView,
  subscribe,
} from './store';
import type { MethodologyResponse } from './types';
import { Header } from './components/Header';
import { ProvenancePanel } from './components/ProvenancePanel';
import { SituationGauge } from './components/SituationGauge';
import { TheaterList } from './components/TheaterList';
import { Ticker } from './components/Ticker';

const SYNC_INTERVAL = 30;

export function mountApp(root: HTMLElement): void {
  const header = Header();
  const theaters = TheaterList(selectSector);
  const gauge = SituationGauge(selectSector, setView);
  const provenance = ProvenancePanel(setTab);
  const ticker = Ticker();

  const grid = h('main', { class: 'hud-grid main-grid' }, theaters.el, gauge.el, provenance.el);
  const container = h('div', { id: 'app-container', class: 'app' }, header.el, grid, ticker.el);
  root.replaceChildren(container);

  let methodology: MethodologyResponse | null = null;
  let secondsToSync = SYNC_INTERVAL;

  function render(): void {
    const st = getState();
    header.update({
      connected: st.connected,
      secondsToSync,
      syncInterval: SYNC_INTERVAL,
      generatedAt: st.data?.generatedAt ?? null,
    });
    if (!st.data) return;
    const sel = selectedSector();
    theaters.update(st.data.sectors, sel?.code ?? null);
    gauge.update(st.data, sel, st.view);
    provenance.update(st.data, sel, st.tab, methodology);
    ticker.update(st.data.logs, st.data.dataCompleteness);
  }

  subscribe(render);

  async function poll(): Promise<void> {
    try {
      const data = await fetchState();
      setData(data);
      secondsToSync = SYNC_INTERVAL;
    } catch (err) {
      console.error('[poll] /api/state failed', err);
      setDisconnected();
    }
  }

  // 1 Hz clock + countdown; poll when the countdown elapses.
  setInterval(() => {
    header.tickClock();
    secondsToSync -= 1;
    if (secondsToSync < 0) {
      secondsToSync = SYNC_INTERVAL;
      void poll();
    }
    render();
  }, 1000);

  fetchMethodology()
    .then((m) => {
      methodology = m;
      render();
    })
    .catch((err) => console.warn('[methodology] fetch failed', err));

  void poll();
}
