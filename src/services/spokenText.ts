import type { Patient } from "../types";

/**
 * Text that may leave this device to be turned into speech: the names of the mother
 * and her children are replaced, so a result is never sent with the person it is about.
 */
export function withoutNames(
  text: string,
  patient?: Partial<Pick<Patient, "mother" | "baby" | "children">> | null,
): string {
  const names: [string | undefined, string][] = [
    [patient?.mother, "মা"],
    [patient?.baby, "শিশু"],
    ...(patient?.children ?? []).map((c): [string, string] => [c.name, "শিশু"]),
  ];
  return names
    .map(([name, word]): [string, string] => [name?.trim() ?? "", word])
    .filter(([name]) => name)
    .sort((a, b) => b[0].length - a[0].length) // a short name may be part of a longer one
    .reduce((out, [name, word]) => out.split(name).join(word), text);
}
