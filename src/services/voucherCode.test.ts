import { describe, expect, it } from "vitest";
import { extractVoucherCode } from "./voucherCode";

describe("extractVoucherCode", () => {
  it("accepts bare MatriNova voucher codes case-insensitively", () => {
    expect(extractVoucherCode("MN-OGTT-4821")).toBe("MN-OGTT-4821");
    expect(extractVoucherCode("  mn-cbc-123456  ")).toBe("MN-CBC-123456");
  });

  it("extracts voucher codes from full QR URLs and relative paths", () => {
    expect(extractVoucherCode("https://matri-nova-iota.vercel.app/voucher/MN-OGTT-4821")).toBe(
      "MN-OGTT-4821",
    );
    expect(extractVoucherCode("http://127.0.0.1:5173/voucher/mn-hbe-9988?src=qr")).toBe(
      "MN-HBE-9988",
    );
    expect(extractVoucherCode("/voucher/MN-LAB-4321")).toBe("MN-LAB-4321");
  });

  it("rejects unrelated URLs, empty text, or malformed codes", () => {
    expect(extractVoucherCode("")).toBeNull();
    expect(extractVoucherCode("https://example.com/hello")).toBeNull();
    expect(extractVoucherCode("MN-OGTT-12")).toBeNull();
    expect(extractVoucherCode("not a voucher")).toBeNull();
  });
});
