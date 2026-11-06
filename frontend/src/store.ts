import type { DashboardState, Sector, Tab, View } from './types';

export type { Tab, View };

export interface AppState {
  data: DashboardState | null;
  connected: boolean;
  selectedSectorCode: string | null;
  view: View;
  tab: Tab;
}

type Listener = (s: AppState) => void;

const state: AppState = {
  data: null,
  connected: false,
  selectedSectorCode: null,
  view: 'RADAR',
  tab: 'SIGNALS',
};

const listeners = new Set<Listener>();

export function getState(): AppState {
  return state;
}

export function subscribe(fn: Listener): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function emit(): void {
  for (const fn of listeners) fn(state);
}

export function selectedSector(): Sector | null {
  if (!state.data) return null;
  return (
    state.data.sectors.find((s) => s.code === state.selectedSectorCode) ??
    [...state.data.sectors].sort((a, b) => b.risk - a.risk)[0] ??
    null
  );
}

export function setData(data: DashboardState): void {
  state.data = data;
  state.connected = true;
  if (!state.selectedSectorCode && data.sectors.length) {
    state.selectedSectorCode = [...data.sectors].sort((a, b) => b.risk - a.risk)[0].code;
  }
  emit();
}

export function setDisconnected(): void {
  state.connected = false;
  emit();
}

export function selectSector(code: string): void {
  state.selectedSectorCode = code;
  emit();
}

export function setView(view: View): void {
  state.view = view;
  emit();
}

export function setTab(tab: Tab): void {
  state.tab = tab;
  emit();
}
