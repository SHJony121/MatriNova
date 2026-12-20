import { createContext, useContext, useState, type ReactNode } from "react";

const Context = createContext({ bangla: true, setBangla: (_bangla: boolean) => {} });

/** Bangla only, or Bangla with English. Shared by every screen, including sign-in. */
export function LanguageProvider({ children }: { children: ReactNode }) {
  const [bangla, set] = useState(() => localStorage.getItem("matrinova-bangla") !== "false");
  const setBangla = (next: boolean) => {
    set(next);
    localStorage.setItem("matrinova-bangla", String(next));
  };
  return <Context.Provider value={{ bangla, setBangla }}>{children}</Context.Provider>;
}

export const useLanguage = () => useContext(Context);

/** Plain text for controls such as select options and placeholders. */
export function useLabel() {
  const { bangla } = useLanguage();
  return (bn: string, en: string) => bangla ? bn : `${bn} · ${en}`;
}
