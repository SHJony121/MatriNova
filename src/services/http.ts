/** Every request to our own server goes through here. The browser attaches the login cookie itself. */

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public code?: string,
  ) {
    super(message);
  }
  /** No usable answer: offline, or a gateway replied because the server is down. */
  get unreachable() {
    return this.status === 0 || (this.status >= 500 && !this.code);
  }
}

const SIGNED_OUT = "matrinova-signed-out";

/** The server no longer accepts this session (expired, ended by an admin, or signed out elsewhere). */
export const announceSignedOut = () => globalThis.window?.dispatchEvent(new Event(SIGNED_OUT));

export function onSignedOut(handler: () => void) {
  window.addEventListener(SIGNED_OUT, handler);
  return () => window.removeEventListener(SIGNED_OUT, handler);
}

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");

export async function request(
  path: string,
  init: RequestInit = {},
  { fetchImpl = fetch, baseUrl = API_BASE, timeoutMs = 30000 } = {},
): Promise<Response> {
  let res: Response;
  try {
    res = await fetchImpl(`${baseUrl}${path}`, { signal: AbortSignal.timeout(timeoutMs), ...init });
  } catch {
    throw new ApiError(0, "সার্ভারে সংযোগ হয়নি। ইন্টারনেট দেখুন। Server unreachable.");
  }
  if (res.ok) return res;
  let message = "সার্ভারে সংযোগ হয়নি। Server unreachable.";
  let code: string | undefined;
  try {
    const body = await res.json();
    code = body?.detail?.code;
    message = body?.detail?.message ?? `HTTP ${res.status}`;
  } catch {
    if (res.status < 500) message = `HTTP ${res.status}`;
  }
  if (res.status === 401 && code === "login") announceSignedOut();
  throw new ApiError(res.status, message, code);
}

export const call = async <T>(path: string, init?: RequestInit): Promise<T> =>
  (await request(path, init)).json() as Promise<T>;

export const json = (method: string, body: unknown = {}): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});
