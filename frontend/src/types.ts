// Mirrors backend/app/schemas.py

export type RiskBand = 'NOMINAL' | 'GUARDED' | 'ELEVATED' | 'HIGH' | 'SEVERE';
export type DomainStatus = 'ACTIVE' | 'NO_LIVE_FEED';
export type View = 'RADAR' | 'GLOBE';
export type Tab = 'SIGNALS' | 'BRIEF' | 'AUDIT';

export interface DomainIndicatorRef {
  source: string;
}

export interface SectorDomainDetail {
  status: DomainStatus;
  score: number | null;
  band: RiskBand | null;
  weight: number;
  indicators: DomainIndicatorRef[];
  note: string | null;
}

export interface Sector {
  code: string;
  name: string;
  latitude: number;
  longitude: number;
  risk: number;
  prevRisk: number;
  delta: number;
  band: RiskBand;
  lastUpdated: string;

  structuralPrior: number;
  fastLayerScore: number | null;
  clusterMultiplier: number;
  dataCompleteness: number;
  domainBreakdown: Record<string, SectorDomainDetail>;
  integratedSources: string[];
  unintegratedSources: string[];
  scoringVersion: string;
  provenanceNotice: string;
}

export interface DomainTelemetry {
  id: string;
  label: string;
  unit: string;
  value: number;
  prevValue: number;
  delta: number;
  status: RiskBand;
  history: number[];
  lastUpdated: string;
  isLive: boolean;
}

export interface LogLine {
  timestamp: string;
  domainId: string;
  message: string;
}

export interface BriefCard {
  id: string;
  tag: string;
  timestamp: string;
  headline: string;
  body: string;
  refSectorCode: string;
  compositeScore: number;
}

export interface DashboardState {
  generatedAt: string;
  compositeRisk: number;
  prevComposite: number;
  bandName: RiskBand;
  assessmentText: string;
  dataCompleteness: number;
  sectors: Sector[];
  domains: DomainTelemetry[];
  logs: LogLine[];
  briefs: BriefCard[];
}

export interface MethodologyResponse {
  version: string;
  title: string;
  structuralPriorWeight: number;
  behavioralWeight: number;
  normalization: string;
  domainWeights: Record<string, number>;
  clusteringSynergyPenalty: string;
  deEscalationLag: string;
  missingDataPolicy: string;
}
