"""Pydantic response models. These mirror frontend/src/types.ts exactly."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

RiskBand = Literal["NOMINAL", "GUARDED", "ELEVATED", "HIGH", "SEVERE"]
DomainStatus = Literal["ACTIVE", "NO_LIVE_FEED"]


class DomainIndicatorRef(BaseModel):
    source: str


class SectorDomainDetail(BaseModel):
    status: DomainStatus
    score: float | None
    band: RiskBand | None
    weight: float
    indicators: list[DomainIndicatorRef]
    note: str | None = None


class Sector(BaseModel):
    code: str
    name: str
    latitude: float
    longitude: float
    risk: float
    prevRisk: float
    delta: float
    band: RiskBand
    lastUpdated: str

    structuralPrior: float
    fastLayerScore: float | None
    clusterMultiplier: float
    dataCompleteness: float           # 0-1 fraction of domain weight with a live feed
    domainBreakdown: dict[str, SectorDomainDetail]
    integratedSources: list[str]
    unintegratedSources: list[str]
    scoringVersion: str
    provenanceNotice: str


class DomainTelemetry(BaseModel):
    id: str
    label: str
    unit: str
    value: float
    prevValue: float
    delta: float
    status: RiskBand
    history: list[float]
    lastUpdated: str
    isLive: bool


class LogLine(BaseModel):
    timestamp: str
    domainId: str
    message: str


class BriefCard(BaseModel):
    id: str
    tag: str
    timestamp: str
    headline: str
    body: str
    refSectorCode: str
    compositeScore: float


class DashboardState(BaseModel):
    generatedAt: str
    compositeRisk: float
    prevComposite: float
    bandName: RiskBand
    assessmentText: str
    dataCompleteness: float
    sectors: list[Sector]
    domains: list[DomainTelemetry]
    logs: list[LogLine]
    briefs: list[BriefCard]


class MethodologyResponse(BaseModel):
    version: str
    title: str
    structuralPriorWeight: float
    behavioralWeight: float
    normalization: str
    domainWeights: dict[str, float]
    clusteringSynergyPenalty: str
    deEscalationLag: str
    missingDataPolicy: str


class HealthResponse(BaseModel):
    status: str
    db: bool
    liveIndicators: list[str]
    lastIngest: dict[str, str | None]
