import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api, clearDetection, validateSession } from "./flask-api";
import { usePeriod } from "./period-context";

interface SessionCtx {
  sessionId: string | null;
  ensureSession: () => Promise<string>;
  resetSession: () => void;
}

const Ctx = createContext<SessionCtx | null>(null);
const KEY = "bv:session_id";

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const period = usePeriod();
  const [sessionId, setSessionId] = useState<string | null>(null);
  const periodKeyRef = useRef(`${period.year}-${period.month}`);

  useEffect(() => {
    try {
      const s = localStorage.getItem(KEY);
      if (s) setSessionId(s);
    } catch {
      /* noop */
    }
  }, []);

  useEffect(() => {
    const key = `${period.year}-${period.month}`;
    if (periodKeyRef.current === key) return;
    periodKeyRef.current = key;
    try {
      localStorage.removeItem(KEY);
    } catch {
      /* noop */
    }
    clearDetection();
    setSessionId(null);
  }, [period.month, period.year]);

  const ensureSession = useCallback(async () => {
    if (sessionId) {
      const ok = await validateSession(sessionId);
      if (ok) return sessionId;
      try { localStorage.removeItem(KEY); } catch { /* noop */ }
      setSessionId(null);
    }
    const { session_id } = await api.createSession({ month: period.month, year: period.year });
    try {
      localStorage.setItem(KEY, session_id);
    } catch {
      /* noop */
    }
    setSessionId(session_id);
    return session_id;
  }, [period.month, period.year, sessionId]);

  const resetSession = useCallback(() => {
    try {
      localStorage.removeItem(KEY);
    } catch {
      /* noop */
    }
    setSessionId(null);
  }, []);

  return <Ctx.Provider value={{ sessionId, ensureSession, resetSession }}>{children}</Ctx.Provider>;
}

export function useSession() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useSession must be used inside SessionProvider");
  return ctx;
}
