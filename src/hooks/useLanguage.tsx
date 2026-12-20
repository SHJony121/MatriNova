import { createContext, useContext, useState, type ReactNode } from "react";

const Context = createContext({ bangla: false, setBangla: (_bangla: boolean) => {} });

/** Bangla only, or Bangla with English. Shared by every screen, including sign-in. */
export function LanguageProvider({ children }: { children: ReactNode }) {
  const [bangla, set] = useState(() => localStorage.getItem("matrinova-bangla") === "true");
  const setBangla = (next: boolean) => {
    set(next);
    localStorage.setItem("matrinova-bangla", String(next));
  };
  return <Context.Provider value={{ bangla, setBangla }}>{children}</Context.Provider>;
}

export const useLanguage = () => useContext(Context);
