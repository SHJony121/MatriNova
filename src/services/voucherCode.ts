const VOUCHER_CODE_RE = /^MN-[A-Z]{2,6}-\d{4,6}$/;
const VOUCHER_PATH_RE = /\/voucher\/(MN-[A-Z]{2,6}-\d{4,6})(?:[/?#]|$)/i;

/**
 * Extract an opaque MatriNova voucher code (e.g. `MN-OGTT-4821`) from either
 * a scanned QR URL (`https://.../voucher/MN-OGTT-4821`) or a bare voucher code.
 * Returns null for unrelated QR payloads so the lab screen never navigates to junk.
 */
export function extractVoucherCode(raw: string): string | null {
  const text = raw.trim();
  if (!text) return null;

  const upper = text.toUpperCase();
  if (VOUCHER_CODE_RE.test(upper)) return upper;

  const pathMatch = text.match(VOUCHER_PATH_RE);
  if (pathMatch) return pathMatch[1].toUpperCase();

  try {
    const parsed = new URL(text);
    const urlMatch = parsed.pathname.match(VOUCHER_PATH_RE);
    if (urlMatch) return urlMatch[1].toUpperCase();
  } catch {
    // Not a URL — already rejected above.
  }

  return null;
}
