import type { FollowUpStatus, ProgramType } from "../types";
import { apiBase } from "./syncService";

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

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public code?: string,
  ) {
    super(message);
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${apiBase()}${path}`, init);
  } catch {
    throw new ApiError(0, "সার্ভারে সংযোগ হয়নি (অফলাইন?) · Server unreachable");
  }
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    let code: string | undefined;
    try {
      const body = await res.json();
      msg = body?.detail?.message ?? msg;
      code = body?.detail?.code;
    } catch {
      // Non-JSON 5xx: the dev proxy or a gateway answered because the server is down.
      if (res.status >= 500)
        msg = "সার্ভারে সংযোগ হয়নি · Server unreachable";
    }
    throw new ApiError(res.status, msg, code);
  }
  return res.json() as Promise<T>;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const fetchVoucher = (code: string) =>
  call<PublicVoucher>(`/api/vouchers/${encodeURIComponent(code)}`);

export const redeemVoucher = (code: string, labName?: string) =>
  call<PublicVoucher>(`/api/vouchers/${encodeURIComponent(code)}/redeem`, json("POST", { labName }));

export const patchVoucherStatus = (code: string, status: FollowUpStatus, note?: string) =>
  call<PublicVoucher>(`/api/vouchers/${encodeURIComponent(code)}/status`, json("PATCH", { status, note }));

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
}

export const fetchAnalytics = (pin: string, program?: ProgramType) =>
  call<Analytics>(`/api/supervisor/analytics${program ? `?program=${program}` : ""}`, {
    headers: { "X-Supervisor-Pin": pin },
  });

export async function downloadExport(pin: string, format: "csv" | "dhis2") {
  let res: Response;
  try {
    res = await fetch(`${apiBase()}/api/supervisor/export?format=${format}`, {
      headers: { "X-Supervisor-Pin": pin },
    });
  } catch {
    throw new ApiError(0, "সার্ভারে সংযোগ হয়নি · Server unreachable");
  }
  if (!res.ok) throw new ApiError(res.status, `HTTP ${res.status}`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = format === "csv" ? "matrinova-screenings.csv" : "matrinova-dhis2-datavalues.csv";
  a.click();
  URL.revokeObjectURL(url);
}
