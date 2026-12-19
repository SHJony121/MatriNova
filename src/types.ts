export type Module = "anemia" | "diabetes" | "breathing";
export type Severity = "green" | "yellow" | "red";
export type MaternalStatus = "pregnant" | "postpartum" | "non_pregnant";
export type FollowUpStatus =
  | "upcoming"
  | "completed"
  | "missed"
  | "rescheduled";
export type FollowUpKind =
  | "doctor"
  | "lab"
  | "anc"
  | "postpartum"
  | "child";

export interface ChildProfile {
  id: string;
  name: string;
  dob?: string;
  months: number;
  createdAt: string;
}

export interface DeliveryRecord {
  id: string;
  deliveredAt: string;
  previousLmp?: string;
  previousEdd?: string;
  babyName?: string;
}

export interface Patient {
  id: string;
  mother: string;
  age: number;
  weeks: number;
  baby: string;
  babyMonths: number;
  createdAt: string;
  maternalStatus?: MaternalStatus;
  lmp?: string;
  edd?: string;
  medicalHistory?: string;
  children?: ChildProfile[];
  activeChildId?: string;
  deliveryHistory?: DeliveryRecord[];
}

export interface Screening {
  id: string;
  patientId: string;
  childId?: string;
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

export interface LabReport {
  id: string;
  patientId: string;
  childId?: string;
  category: Module | "general";
  testName: string;
  testedAt: string;
  hb?: number;
  hba1c?: number;
  fastingGlucose?: number;
  ogtt2h?: number;
  respiratoryRate?: number;
  notes?: string;
  source: "ocr" | "manual";
  verified: boolean;
  linkedScreeningId?: string;
  researchConsent: boolean;
  createdAt: string;
}

export interface FollowUp {
  id: string;
  patientId: string;
  childId?: string;
  title: string;
  kind: FollowUpKind;
  scheduledAt: string;
  status: FollowUpStatus;
  linkedScreeningId?: string;
  linkedLabId?: string;
  notes?: string;
  createdAt: string;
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

export interface OcrLabExtraction {
  extracted: {
    testName?: string;
    testedAt?: string;
    hb?: number;
    hba1c?: number;
    fastingGlucose?: number;
    ogtt2h?: number;
    respiratoryRate?: number;
  };
  raw_text_preview: string;
  engine: string;
  needs_verification: boolean;
}
