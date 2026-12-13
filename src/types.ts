export type Module = "anemia" | "diabetes" | "breathing";
export type Severity = "green" | "yellow" | "red";
export interface Patient {
  id: string;
  mother: string;
  age: number;
  weeks: number;
  baby: string;
  babyMonths: number;
  createdAt: string;
}
export interface Screening {
  id: string;
  patientId: string;
  module: Module;
  severity: Severity;
  value: string;
  summary: string;
  action: string;
  labs: string[];
  createdAt: string;
  demo: boolean;
  metrics: Record<string, string | number | boolean>;
  /** In memory only. Never include in the passport or sync queue. */
  debug_overlay?: string;
  waveform?: string;
}
export interface QueueItem {
  id: string;
  screeningId: string;
  createdAt: string;
  status: "pending";
}
export interface AnalysisInput {
  patient: Patient;
  answers?: Record<string, string | number | boolean>;
  media?: Blob;
  debugOverlay?: boolean;
  waveform?: string;
}
export interface EndpointConfig {
  baseUrl: string;
  anemia: string;
  diabetes: string;
  breathing: string;
}
export interface ScreeningService {
  analyze: (
    module: Module,
    input: AnalysisInput,
    demo: boolean,
  ) => Promise<Screening>;
  getEndpoints: () => EndpointConfig;
  setEndpoints: (next: Partial<EndpointConfig>) => EndpointConfig;
  resetEndpoints: () => EndpointConfig;
}
