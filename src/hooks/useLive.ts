import { useCallback, useEffect, useRef, useState } from "react";

const IDLE_MS = 5 * 60 * 1000;

/**
 * Load from the server and keep it fresh while someone is at the screen. An unattended page stops
 * asking, so it cannot keep an admin session alive past its idle limit.
 */
export function useLive<T>(load: () => Promise<T>, everyMs = 15000) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const latest = useRef(load);
  latest.current = load;
  const turn = useRef(0);

  const refresh = useCallback(async () => {
    const mine = ++turn.current;
    try {
      const next = await latest.current();
      if (mine !== turn.current) return;
      setData(next);
      setError("");
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    let used = Date.now();
    const touch = () => {
      const wasIdle = Date.now() - used > IDLE_MS;
      used = Date.now();
      if (wasIdle) void refresh();
    };
    const events = ["pointerdown", "pointermove", "keydown", "scroll"] as const;
    for (const e of events) window.addEventListener(e, touch, { passive: true });
    void refresh();
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible" && Date.now() - used < IDLE_MS) void refresh();
    }, everyMs);
    return () => {
      turn.current++;
      for (const e of events) window.removeEventListener(e, touch);
      window.clearInterval(timer);
    };
  }, [refresh, everyMs]);

  return { data, error, refresh };
}
