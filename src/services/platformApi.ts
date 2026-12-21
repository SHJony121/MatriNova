import type { FollowUpStatus, ProgramType } from "../types";
import { call, json, request } from "./http";

export { ApiError } from "./http";

/* ------------------------------------------------------------------ session */

export type Role = "mother" | "health_worker" | "lab" | "admin";

export interface User {
  id: string;
  username: string;
  name: string;
  role: Role;
  phone?: string | null;
  patientId: string | null;
  program: ProgramType | null;
  facility: string | null;
  mustChangePassword: boolean;
}

export interface RegisterInput {
  name: string;
  username: string;
  phone: string;
  password: string;
  role: "mother" | "health_worker";
  age?: number;
  weeks?: number;
  baby?: string;
  babyMonths?: number;
  program?: ProgramType;
  facility?: string;
}

export const login = (username: string, password: string) =>
  call<User>("/api/auth/login", json("POST", { username, password }));
export const register = (input: RegisterInput) =>
  call<User>("/api/auth/register", json("POST", input));
export const fetchMe = () => call<User>("/api/auth/me");
export const logout = (everywhere = false) =>
  call(`/api/auth/${everywhere ? "logout-all" : "logout"}`, json("POST"));
export const changePassword = (current: string, next: string) =>
  call<User>("/api/auth/password", json("POST", { current, new: next }));

/* ----------------------------------------------------------------- vouchers */

export interface PublicVoucher {
  code: string;
  test: string;
  discountPct: number;
  status: FollowUpStatus;
  issuedAt: string;
  expiresAt: string;
  redeemedAt?: string | null;
  expired: boolean;
  history: { status: FollowUpStatus; at: string; note?: string | null }[];
}

const voucherPath = (code: string) => `/api/vouchers/${encodeURIComponent(code.trim().toUpperCase())}`;
export const fetchVoucher = (code: string) => call<PublicVoucher>(voucherPath(code));
export const redeemVoucher = (code: string) =>
  call<PublicVoucher>(`${voucherPath(code)}/redeem`, json("POST"));
export const fetchRedemptions = () =>
  call<{ total: number; vouchers: PublicVoucher[] }>("/api/lab/redemptions");

/* ------------------------------------------------------------ mothers' logins */

export interface TemporaryLogin {
  username: string;
  temporaryPassword: string;
  phoneMasked?: string | null;
}

export interface ResetOtpSent {
  sent: boolean;
  phoneMasked: string;
  expiresInSeconds: number;
  delivery: "sms" | "in_app";
}

export interface MotherResetOtp {
  pending: boolean;
  otp?: string;
  requestedBy?: string;
  phoneMasked?: string;
  expiresAt?: string;
}

export const requestMotherResetOtp = (patientId: string) =>
  call<ResetOtpSent>(`/api/patients/${encodeURIComponent(patientId)}/account/otp`, json("POST"));

export const openMotherAccount = (patientId: string, body?: { otp?: string; phone?: string }) =>
  call<TemporaryLogin>(`/api/patients/${encodeURIComponent(patientId)}/account`, json("POST", body ?? {}));

export const fetchMotherResetOtp = () => call<MotherResetOtp>("/api/mother/reset-otp");

export const denyMotherResetOtp = () => call<{ cancelled: boolean }>("/api/mother/reset-otp/deny", json("POST"));

export const recordMotherDelivery = (input: {
  babyName: string;
  dob: string;
  sex?: "male" | "female";
  birthWeightKg?: number;
}) => call<{ ok: boolean }>("/api/mother/delivery", json("POST", input));

/* -------------------------------------------------------------------- admin */

export interface Analytics {
  generatedAt: string;
  program: ProgramType | null;
  mothersRegistered: number;
  mothersScreened: number;
  childrenScreened: number;
  screeningsTotal: number;
  alerts: { red: number; yellow: number; green: number };
  referrals: { issued: number; completed: number; pending: number; missed: number; completionRate: number };
  screeningsOverTime: { date: string; green: number; yellow: number; red: number; total: number }[];
  programs: { program: ProgramType; mothers: number; screenings: number; alerts: number; facilities: string[] }[];
  demoRecords: number;
  calibration: Record<"hb" | "rr", CalibrationSummary>;
  research: { consentedLabRecords: number; pairedWithAi: number };
  labLedger: { feeBdt: number; redeemed: number; dueBdt: number; byMonth: { month: string; redeemed: number; dueBdt: number }[] };
  supply: { windowDays: number; sampleRecords: number; items: { id: "cbc" | "hplc" | "ogtt" | "ifa" | "child_review"; need: number; plan: number }[] };
}

export interface CalibrationSummary {
  n: number;
  mae: number | null;
  bias: number | null;
  withinTolerancePct: number | null;
  tolerance: number;
  recentN: number;
  recentMae: number | null;
  samplePairs: number;
}

export type SignInState = "online" | "signed_in" | "signed_out";

export interface AdminUser {
  id: string;
  username: string;
  name: string;
  role: Role;
  program: ProgramType | null;
  facility: string | null;
  active: boolean;
  mustChangePassword: boolean;
  createdAt: string;
  lastLoginAt: string | null;
  lastSeenAt: string | null;
  state: SignInState;
  openSessions: number;
  families: number;
  lockedSeconds: number;
}

export interface AdminSession {
  id: string;
  userId: string;
  username: string;
  name: string;
  role: Role;
  state: SignInState;
  device: string;
  signedInAt: string;
  lastSeenAt: string;
  signedOutAt: string | null;
  reason: string | null;
}

export interface AdminFamily {
  id: string;
  mother: string;
  program: ProgramType | null;
  facility: string | null;
  workerId: string | null;
  workerName: string | null;
  account: string | null;
  screenings: number;
  lastActivityAt: string | null;
}

export interface ActivityEntry {
  id: string;
  at: string;
  username: string | null;
  role: Role | null;
  action: string;
  outcome: "ok" | "failed" | "denied";
  target: string | null;
  detail: string | null;
}

export interface SystemStatus {
  checkedAt: string;
  uptimeSeconds: number;
  version: string;
  database: { ok: boolean; kind: "sqlite" | "postgresql"; ms: number };
  anemia: { ok: boolean; ms: number };
  engines: { ok: boolean; running: number; waiting: number; limit: number; rejected: number };
  traffic: { minutes: number; requests: number; serverErrors: number; busyReplies: number; medianMs: number; p95Ms: number };
  memoryMb: number | null;
  diskFreeGb: number;
  people: { online: number; signedIn: number; workersOnline: number };
  security: { failedLogins24h: number; denied24h: number };
  lastSyncAt: string | null;
  rows: Record<string, number>;
  maintenance: { on: boolean; message: string };
}

export interface NewUser {
  username: string;
  name: string;
  role: Role;
  program?: ProgramType;
  facility?: string;
  patientId?: string;
}

const id = encodeURIComponent;
export const admin = {
  analytics: (program?: ProgramType) =>
    call<Analytics>(`/api/supervisor/analytics${program ? `?program=${program}` : ""}`),
  users: () => call<AdminUser[]>("/api/admin/users"),
  addUser: (body: NewUser) => call<TemporaryLogin>("/api/admin/users", json("POST", body)),
  setActive: (userId: string, active: boolean) => call(`/api/admin/users/${id(userId)}`, json("PATCH", { active })),
  resetPassword: (userId: string) =>
    call<TemporaryLogin>(`/api/admin/users/${id(userId)}/reset-password`, json("POST")),
  signOut: (userId: string) => call<{ ended: number }>(`/api/admin/users/${id(userId)}/sign-out`, json("POST")),
  sessions: () => call<AdminSession[]>("/api/admin/sessions"),
  families: () => call<AdminFamily[]>("/api/admin/families"),
  assign: (patientId: string, workerId: string | null) =>
    call(`/api/admin/families/${id(patientId)}/worker`, json("PUT", { workerId })),
  erase: (patientId: string) => call(`/api/admin/families/${id(patientId)}`, { method: "DELETE" }),
  activity: (only?: "signin" | "problems", before?: string) => {
    const query = new URLSearchParams({ limit: "100" });
    if (only) query.set("only", only);
    if (before) query.set("before", before);
    return call<ActivityEntry[]>(`/api/admin/activity?${query}`);
  },
  status: () => call<SystemStatus>("/api/admin/status"),
  maintenance: (on: boolean, message: string) =>
    call<{ on: boolean; message: string }>("/api/admin/maintenance", json("PUT", { on, message })),
};

export async function downloadExport(format: "csv" | "dhis2") {
  const res = await request(`/api/supervisor/export?format=${format}`);
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = format === "csv" ? "matrinova-screenings.csv" : "matrinova-dhis2-datavalues.csv";
  a.click();
  URL.revokeObjectURL(url);
}
