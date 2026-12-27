# Conflict Monitor (ARGUS-9)

A multi-domain, composite risk-scoring dashboard for tracking conflict-escalation
signals across eight strategic theaters. Open-source indicators are ingested,
z-score normalized against their own trailing baselines, and combined with a
slow structural prior into a single **Two-Speed** composite risk score per
theater.

> Open-source aggregated indicator composite. **Not** a proprietary war forecast.
> Domains without a live feed are shown as `NO LIVE FEED` and excluded from the
> score — missing data is never padded with synthetic numbers.

---

## 1. Architecture

```
┌──────────────────────────────────────────────────────────────┐
│  Vite + TypeScript SPA (frontend/)                             │
│  Header · TheaterList · SituationGauge · ProvenancePanel       │
│  Polls GET /api/state every 30s                                │
└───────────────▲──────────────────────────────────────────────┘
                │ HTTP (JSON)
┌───────────────┴──────────────────────────────────────────────┐
│  FastAPI backend (backend/)                                    │
│  ├─ workers/  async ingestion (GDELT 2.0, IMF PortWatch, FRED) │
│  │            fast tier 15 min · slow tier 6 h                 │
│  ├─ scoring   z-score normalization + two-speed composite      │
│  └─ api       /api/state · /api/methodology · /api/health      │
└───────────────▲──────────────────────────────────────────────┘
                │ asyncpg
┌───────────────┴──────────────────────────────────────────────┐
│  TimescaleDB (Postgres 16 + timescaledb) — docker-compose      │
│  hypertables: telemetry, composite_scores                      │
└──────────────────────────────────────────────────────────────┘
```

| Layer     | Stack |
|-----------|-------|
| Frontend  | Vite, TypeScript, vanilla DOM components, the original CRT / dark-navy-amber-cyan HUD CSS (unchanged) |
| Backend   | Python 3.12, FastAPI, `httpx`, `asyncpg` |
| Database  | Postgres 16 + TimescaleDB (hypertables + retention policies) |
| Scoring   | `v2.0.0-two-speed-zscore` — structural prior **0.35** + fast behavioral layer **0.65** |

---

## 2. Monitored theaters

| Code | Theater | Structural prior |
|------|---------|-----------------:|
| HZ | Strait of Hormuz | 45 |
| BM | Bab el-Mandeb | 50 |
| TS | Taiwan Strait | 40 |
| SC | South China Sea | 35 |
| UK | Ukraine Frontier | 65 |
| KP | Korean Peninsula | 30 |
| KB | Kashmir Border | 48 |
| IG | Israel-Gaza Border | 70 |

---

## 3. Phase-1 ingestion

| Domain | Source | Indicator(s) | Direction |
|--------|--------|--------------|-----------|
| MILITARY / OSINT | GDELT 2.0 Events export | conflict-event tempo, mean Goldstein | tempo ↑ = risk, Goldstein ↓ = risk |
| OSINT / MEDIA | GDELT 2.0 `AvgTone` | mean article tone | ↓ = risk |
| MARKETS | FRED `VIXCLS` | CBOE volatility index | ↑ = risk |
| MARITIME | IMF PortWatch chokepoint FeatureServer | daily vessel transit calls | ↓ = risk |
| AVIATION / DIPLOMATIC / CYBER | — | Phase 2 (OpenSky / UCDP / CISA) | reported `NO LIVE FEED` |

GDELT and PortWatch need no API key. FRED needs a free key; without it the
MARKETS domain stays `NO LIVE FEED`.

The GDELT worker unpacks the export ZIP with Python's stdlib `zipfile` — fully
cross-platform, no shelling out.

---

## 4. Scoring — Two-Speed model

```
composite = 0.35 * structural_prior
          + 0.65 * fast_layer
```

**Fast layer**

1. For each live indicator: `z = (latest - mean_30d) / stdev_30d`, requiring
   ≥ 8 baseline samples. Fewer samples ⇒ the domain reports `NO LIVE FEED`
   (`note: "Baselining…"`) rather than a padded value.
2. `z` → 0-100 risk via a logistic squash centered on the baseline mean
   (`z = 0` ⇒ risk 50).
3. Domain risk = mean of its indicator risks; domain band from the 25/50/70/85
   thresholds.
4. Fast layer = weight-normalized mean over **live domains only**. The behavioral
   weight is renormalized so a theater with partial coverage still scores on a
   0-100 scale; `dataCompleteness` reports the live fraction of domain weight.
5. **Clustering synergy:** ≥ 3 live domains above risk 65 apply a
   `1.0 + 0.10·(n−2)` multiplier.
6. **De-escalation lag:** when the fast layer falls, 70 % of the previous value
   is retained; escalation is applied immediately.

If a theater has *no* live domains, its composite is the structural prior alone
and `fastLayerScore` is `null`.

Briefs are emitted **only** when a theater crosses into a higher risk band — no
random or templated generation.

---

## 5. Running it

### Backend + database (Docker)

```bash
cp .env.template .env          # set POSTGRES_PASSWORD; add FRED_API_KEY if you have one
docker compose up --build      # starts TimescaleDB + FastAPI on :8000
```

`GET http://localhost:8000/api/health` shows DB status and which indicators are
live. Interactive docs at `/docs`.

### Backend without Docker

```bash
cd backend
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# point DATABASE_URL at a Postgres/TimescaleDB instance, then:
uvicorn app.main:app --reload --port 8000
```

TimescaleDB is preferred; against a plain Postgres the hypertable / retention
statements are skipped with a warning and the app still runs.

### Frontend

```bash
cd frontend
npm install
npm run dev            # http://localhost:5173, proxies /api -> :8000
```

Build: `npm run build` (runs `tsc` then `vite build` into `frontend/dist`).

---

## 6. API

| Endpoint | Description |
|----------|-------------|
| `GET /api/state` | Full dashboard state: per-theater composite + domain breakdown, aggregate signal feed, logs, briefs. Polled by the UI every 30 s. |
| `GET /api/methodology` | Scoring weights, normalization, missing-data policy. |
| `GET /api/health` | DB reachability, live indicators, last-ingest timestamps. |

---

## 7. Tests

```bash
cd backend && pip install pytest && pytest      # pure scoring-helper unit tests
```
