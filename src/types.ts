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

export type ProgramType = "brac_chw" | "rmg_factory" | "dghs_clinic";
export type ChildSex = "male" | "female";
export type SyncEntity =
  | "patient"
  | "screening"
  | "labReport"
  | "voucher"
  | "pregnancy";
export type SyncStatus = "pending" | "synced" | "failed";
export type HplcResult =
  | "normal"
  | "hbe_trait"
  | "hbe_disease"
  | "beta_thal_trait"
  | "other";

export interface ChildProfile {
  id: string;
  name: string;
  dob?: string;
  months: number;
  createdAt: string;
  motherId?: string;
  sex?: ChildSex;
  birthWeightKg?: number;
  linkedPregnancyId?: string;
  /** EPI vaccine-dose id → ISO date given (YYYY-MM-DD). */
  vaccinations?: Record<string, string>;
}

export interface BloodDonor {
  name: string;
  phone: string;
  bloodGroup?: string;
}

export interface EmergencyContacts {
  donors: BloodDonor[];
  hospitalName?: string;
  hospitalPhone?: string;
}

/** One pregnancy episode, kept after delivery so history is never lost. */
export interface PregnancyRecord {
  id: string;
  motherId: string;
  status: "active" | "delivered" | "ended";
  lmp?: string;
  edd?: string;
  deliveredAt?: string;
  childIds: string[];
  notes?: string;
  createdAt: string;
  updatedAt: string;
}

export interface Voucher {
  /** Opaque public code, e.g. MN-OGTT-4821. Never contains PII. */
  code: string;
  id: string;
  patientId: string;
  screeningId?: string;
  test: string;
  discountPct: number;
  status: FollowUpStatus;
  issuedAt: string;
  expiresAt: string;
  redeemedAt?: string;
  history: { status: FollowUpStatus; at: string; note?: string }[];
  updatedAt: string;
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
  bloodGroup?: string;
  contact?: string;
  emergencyContacts?: EmergencyContacts;
  programType?: ProgramType;
  facilityName?: string;
  updatedAt?: string;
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
  labName?: string;
  hplcResult?: HplcResult;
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
  /** `${entity}:${recordId}` */
  id: string;
  entity: SyncEntity;
  recordId: string;
  /** Legacy field, kept for screening entries. */
  screeningId?: string;
  createdAt: string;
  queuedAt: string;
  status: SyncStatus;
  attempts: number;
  nextAttemptAt?: string;
  lastError?: string;
  syncedAt?: string;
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
