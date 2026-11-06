"""Runtime configuration, loaded from environment / .env."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Server ---
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # --- Database ---
    # Standard libpq URL. docker-compose provides this; local dev falls back to localhost.
    database_url: str = "postgresql://argus:argus@localhost:5432/argus9"
    db_pool_min: int = 2
    db_pool_max: int = 10

    # --- Scoring model ---
    structural_weight: float = 0.35
    behavioral_weight: float = 0.65
    # A domain needs at least this many historical samples before its z-score is
    # trusted. Until then the domain reports NO LIVE FEED rather than a padded number.
    min_baseline_samples: int = 8
    # Rolling window (days) used to build each indicator's z-score baseline.
    baseline_window_days: int = 30
    # >= this many spiked domains triggers the clustering synergy multiplier.
    cluster_spike_threshold: int = 3
    cluster_spike_step: float = 0.10
    # A live domain risk above this counts as "spiked" for clustering.
    spike_risk_level: float = 65.0
    # De-escalation lag: how much of the previous fast layer is retained when the
    # new reading is lower (escalation is applied immediately).
    deescalation_retain: float = 0.70

    # --- Ingestion cadence (seconds) ---
    fast_tier_interval: int = 900      # GDELT, FRED
    slow_tier_interval: int = 21600    # IMF PortWatch (publishes daily)
    sync_interval: int = 30           # composite recompute + what the UI polls

    # --- External feeds ---
    fred_api_key: str = ""
    gdelt_lastupdate_url: str = "http://data.gdeltproject.org/gdeltv2/lastupdate.txt"
    fred_series_url: str = "https://api.stlouisfed.org/fred/series/observations"
    portwatch_chokepoints_url: str = (
        "https://services9.arcgis.com/weJ1QsnbMRnG6iGv/arcgis/rest/services/"
        "Daily_Chokepoints_Vessel_Transit_Calls_and_Trade_Volume_Estimates/"
        "FeatureServer/0/query"
    )

    # Sector match radius for geo-coded events (km).
    event_match_radius_km: float = 250.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
