// Cliente HTTP do backend Flask (BV Tax Engine).

declare global {
  interface Window {
    __BV_API__?: string;
  }
}

const LS_KEY = "bv:api_base";
const LOCAL_FLASK_BASE = "http://127.0.0.1:5001";

export function getApiBase(): string {
  if (typeof window !== "undefined") {
    if (window.__BV_API__) return window.__BV_API__;
    try {
      const v = localStorage.getItem(LS_KEY);
      if (v) return v;
    } catch {
      /* noop */
    }
  }
  const env = (import.meta as any).env?.VITE_FLASK_BASE_URL as string | undefined;
  if (env) return env;
  if (typeof window !== "undefined") {
    const h = window.location.hostname;
    const port = window.location.port;
    if ((h === "localhost" || h === "127.0.0.1") && port !== "5001") {
      return LOCAL_FLASK_BASE;
    }
  }
  return ""; // mesma origem somente quando o próprio Flask servir a página
}

export function setApiBase(url: string) {
  const clean = url.trim().replace(/\/+$/, "");
  try {
    if (clean) localStorage.setItem(LS_KEY, clean);
    else localStorage.removeItem(LS_KEY);
    localStorage.removeItem("bv:session_id");
    localStorage.removeItem("bv:detection");
    for (let i = localStorage.length - 1; i >= 0; i--) {
      const k = localStorage.key(i);
      if (k && k.startsWith("bv:detection:")) localStorage.removeItem(k);
    }
  } catch {
    /* noop */
  }
  if (typeof window !== "undefined") window.__BV_API__ = clean || undefined;
}

export async function validateSession(id: string): Promise<boolean> {
  try {
    await req<unknown>(`/api/sessions/${id}`);
    return true;
  } catch (e) {
    const msg = e instanceof Error ? e.message : String(e);
    if (/\b404\b|not\s*found|não\s*encontrada/i.test(msg)) return false;
    return true;
  }
}


async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  const base = getApiBase();
  const shouldRetryOnFlask = () =>
    typeof window !== "undefined" &&
    (window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1") &&
    base !== LOCAL_FLASK_BASE;

  const doFetch = (apiBase: string) =>
    fetch(apiBase + path, {
      headers: { Accept: "application/json", ...(init.headers || {}) },
      ...init,
    });

  try {
    res = await doFetch(base);
  } catch (e) {
    if (shouldRetryOnFlask()) {
      try {
        res = await doFetch(LOCAL_FLASK_BASE);
      } catch {
        throw new Error(
          `Backend Flask inacessível em "${LOCAL_FLASK_BASE}". Confirme que o motor está rodando.`,
        );
      }
    } else {
      throw new Error(
        `Backend Flask inacessível em "${getApiBase() || "mesma origem"}". Configure a URL do motor.`,
      );
    }
  }
  const ct = res.headers.get("content-type") || "";
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    if (text.includes("Only HTML requests are supported") || text.trim().startsWith("<")) {
      if (shouldRetryOnFlask()) {
        const retry = await doFetch(LOCAL_FLASK_BASE);
        if (retry.ok && (retry.headers.get("content-type") || "").includes("application/json")) {
          return (await retry.json()) as T;
        }
        const retryText = await retry.text().catch(() => "");
        throw new Error(`${retry.status} ${retry.statusText} — ${retryText.slice(0, 200) || path}`);
      }
      throw new Error(
        `O endpoint ${path} não chegou ao Flask real. Reinicie o frontend para ativar o proxy /api -> http://127.0.0.1:5001.`,
      );
    }
    throw new Error(`${res.status} ${res.statusText} — ${text.slice(0, 200) || path}`);
  }
  if (ct.includes("application/json")) return (await res.json()) as T;
  // se não veio JSON, o backend provavelmente não é o Flask esperado
  const text = await res.text();
  if (text.trim().startsWith("<")) {
    throw new Error(`${path} retornou HTML. O backend configurado não é o Flask do BV Tax Engine.`);
  }
  return text as unknown as T;
}

// ----- tipos leves (o backend é fonte da verdade; só tipamos o que usamos) -----
export interface UploadedFileInfo {
  name?: string;
  filename?: string;
  size?: number;
  size_kb?: number;
  sheets?: number | string[];
  uploaded_at?: string;
  rows?: number;
  status?: string;
  hash?: string;
}

export interface UiAlert {
  tone?: "info" | "success" | "warning" | "danger" | string;
  title?: string;
  detail?: string;
  label?: string;
  severity?: string;
  sheet?: string;
}

export interface UiSummary {
  period?: {
    label?: string;
    short?: string;
    fechamento?: string;
    closing_date?: string;
  } | null;
  // Contrato real do Flask:
  uploads?: {
    base?: UploadedFileInfo | null;
    balancete?: UploadedFileInfo | null;
  };
  status?: string; // "idle" | "uploaded" | "crossed" | "treated" | "simulated" | ...
  counts?: Record<string, number>;
  sheets?: SimulationSheetLike[] | Record<string, SimulationSheetLike>;
  alerts?: UiAlert[];
  manual_inputs?: { label: string; value?: string | number; sheet?: string }[];
  export_blocked?: boolean;
  write_validated_released?: boolean;
  // Campos opcionais usados pela UI (Flask pode não retornar — UI degrada bem):
  validations?: { label: string; ok: boolean; meta?: string }[];
  cross?: { status?: "idle" | "running" | "done" | "error"; progress?: number; issues?: number };
  pipeline?: Record<string, unknown>;
  [k: string]: unknown;
}

// Forward decl. — `SimulationSheet` é definido adiante.
type SimulationSheetLike = {
  key?: string;
  name?: string;
  title?: string;
  status?: string;
  rows?: number;
  issues?: number;
  to?: string;
  [k: string]: unknown;
};

export interface PendingAccount {
  account: string;
  description?: string;
  balance?: number | string;
  source?: string;
  suggested_destinations?: unknown;
  group_suggestions?: Record<string, string>;
  lead_group_suggestion?: string;
  iss_group_suggestion?: string;
  lalur_group_suggestion?: string;
  [k: string]: unknown;
}

export interface Detection {
  pending_count: number;
  pending_accounts: PendingAccount[];
  known_accounts: number;
  ignored_accounts: number;
  balancete_account_count: number;
  plano_account_count: number;
}

export interface CrossResponse {
  ok: boolean;
  detection: Detection;
  session?: unknown;
}

export type TreatmentDestination = "Ignorar" | "Lead" | "ISS" | "LALUR";

export interface Treatment {
  account: string;
  destination: TreatmentDestination;
  group?: string;
  position_rule?: "append_to_group" | string;
  notes?: string;
}

export interface TreatmentsResponse {
  ok?: boolean;
  treatments: Treatment[];
  accounts?: PendingAccount[];
}

export interface SimulationSheet {
  key?: string;
  name?: string;
  title?: string;
  status?: "ok" | "alert" | "pending" | string;
  rows?: number;
  issues?: number;
  to?: string;
  [k: string]: unknown;
}

export interface SimulationResult {
  inserted_accounts?: number;
  sheets?: SimulationSheet[] | Record<string, SimulationSheet>;
  alerts?: UiAlert[];
  pendencies?: { label: string; sheet?: string }[];
  divergences?: { label: string; sheet?: string; delta?: number | string }[];
  manual_inputs?: { label: string; value?: string | number; sheet?: string }[];
  engines?: string[];
  finished_at?: string;
  [k: string]: unknown;
}

export interface SimulateResponse {
  ok: boolean;
  simulation: SimulationResult;
  session?: unknown;
}

// Plano de contas vindo do backend (/references). Tipagem mínima — UI degrada bem.
export interface ReferenceAccount {
  account?: string;
  cosif?: string;
  code?: string;
  description?: string;
  desc?: string;
  type?: string;
  group?: string;
  destination?: string;
  treatment?: string;
  status?: string;
  balance?: number | string;
  saldo?: number | string;
  ignored?: boolean;
  is_new?: boolean;
  [k: string]: unknown;
}
export interface ReferencesPayload {
  plano?: ReferenceAccount[];
  accounts?: ReferenceAccount[];
  groups?: { name: string; destination?: string; accounts?: string[] }[];
  ignored?: ReferenceAccount[];
  planoCount?: number;     // total real de contas (backend), não só preview
  ignoredCount?: number;
  planoPreview?: number;   // tamanho do preview retornado
  ignoredPreview?: number;
  [k: string]: unknown;
}

// Índice de sheets disponíveis (/sheets) e payload por sheet (/sheets/:name).
export interface SheetsIndex {
  sheets?: { name: string; key?: string; status?: string; rows?: number }[];
  [k: string]: unknown;
}
export interface SheetColumn {
  key: string;
  label?: string;
  align?: "left" | "right" | "center";
  format?: string;
}
// Célula real vinda do motor — pode trazer fórmula/origem.
export interface SheetCell {
  value?: unknown;
  formula?: string;
  formula_text?: string;
  origin?: string;
  address?: string;
  [k: string]: unknown;
}
export interface SheetPayload {
  name?: string;
  title?: string;
  subtitle?: string;
  status?: string;
  columns?: SheetColumn[];
  rows?: Record<string, unknown>[]; // pode conter SheetCell em cada coluna
  cells?: SheetCell[][];            // formato matriz alternativo
  totals?: Record<string, unknown>;
  alerts?: UiAlert[];
  [k: string]: unknown;
}

// Detection é amarrado a (api_base, session_id, modo). Sem isso, trocar de
// backend ou de sessão deixava resíduo do detection antigo aparecendo em
// outra empresa/arquivo. A chave global "bv:detection" foi removida; usamos
// "bv:detection:<scope>" e limpamos o resto agressivamente em setApiBase().
const DETECTION_KEY_PREFIX = "bv:detection";
function detectionScope(): string {
  if (typeof window === "undefined") return "ssr";
  const base = getApiBase() || "same-origin";
  let sid = "";
  try { sid = localStorage.getItem("bv:session_id") || ""; } catch { /* noop */ }
  return `${base}|${sid || "no-session"}`;
}
function detectionKey(): string {
  return `${DETECTION_KEY_PREFIX}:${detectionScope()}`;
}
export function saveDetection(d: Detection) {
  try { localStorage.setItem(detectionKey(), JSON.stringify(d)); } catch { /* noop */ }
}
export function readDetection(): Detection | null {
  try {
    const raw = localStorage.getItem(detectionKey());
    return raw ? (JSON.parse(raw) as Detection) : null;
  } catch { return null; }
}
export function clearDetection() {
  try {
    // limpa a chave atual e qualquer resíduo do esquema antigo
    localStorage.removeItem(detectionKey());
    localStorage.removeItem("bv:detection");
    for (let i = localStorage.length - 1; i >= 0; i--) {
      const k = localStorage.key(i);
      if (k && k.startsWith(`${DETECTION_KEY_PREFIX}:`)) localStorage.removeItem(k);
    }
  } catch { /* noop */ }
}

// Normaliza o ui-summary do Flask:
// - uploads.{base,balancete}: o Flask pode retornar booleano + campos irmãos
//   (base_file, base_size_kb, base_sheets, balancete_file, etc.). Aqui isso
//   vira UploadedFileInfo para o componente consumir sem ramificar.
// - period.fechamento aceita também period.closing_date.
export function normalizeUiSummary(raw: UiSummary | null | undefined): UiSummary {
  if (!raw || typeof raw !== "object") return {};
  const out: UiSummary = { ...raw };

  // period
  const p = (raw.period ?? null) as UiSummary["period"];
  if (p) {
    out.period = {
      ...p,
      fechamento: p.fechamento ?? p.closing_date,
      closing_date: p.closing_date ?? p.fechamento,
    };
  }

  // uploads
  const u = (raw.uploads ?? {}) as Record<string, unknown>;
  const toUploaded = (
    flag: unknown,
    nested: unknown,
    fileName: unknown,
    sizeKb: unknown,
    sheets: unknown,
  ): UploadedFileInfo | null => {
    if (nested && typeof nested === "object") return nested as UploadedFileInfo;
    if (!flag) return null;
    const name = (typeof fileName === "string" ? fileName : undefined) ?? "arquivo";
    const kb = typeof sizeKb === "number" ? sizeKb : Number(sizeKb);
    const size = Number.isFinite(kb) ? Math.round(kb * 1024) : undefined;
    return {
      name,
      filename: name,
      size,
      size_kb: Number.isFinite(kb) ? kb : undefined,
      sheets: sheets as UploadedFileInfo["sheets"],
      status: "Arquivo recebido",
    };
  };
  out.uploads = {
    base: toUploaded(u.base, u.base, u.base_file, u.base_size_kb, u.base_sheets),
    balancete: toUploaded(
      u.balancete,
      u.balancete,
      u.balancete_file,
      u.balancete_size_kb,
      u.balancete_sheets,
    ),
  };

  return out;
}

// Normaliza /references do Flask. Contrato real:
//   { references: {
//       plano_de_contas: { preview: [...], count, ... },
//       contas_ignoradas: { preview: [...], count, ... },
//       groups?: [...]
//     } }
// Expõe para a UI:
//   refs.plano    = plano_de_contas.preview
//   refs.accounts = plano_de_contas.preview (alias)
//   refs.ignored  = contas_ignoradas.preview
export function normalizeReferences(raw: any): ReferencesPayload {
  if (!raw || typeof raw !== "object") return { plano: [], accounts: [], ignored: [], groups: [] };
  const planoNode = raw.plano_de_contas ?? raw.plano ?? raw.accounts ?? null;
  const ignNode = raw.contas_ignoradas ?? raw.ignored ?? null;
  const plano: ReferenceAccount[] = Array.isArray(planoNode)
    ? planoNode
    : Array.isArray(planoNode?.preview)
      ? planoNode.preview
      : Array.isArray(planoNode?.rows)
        ? planoNode.rows
        : [];
  const ignored: ReferenceAccount[] = Array.isArray(ignNode)
    ? ignNode
    : Array.isArray(ignNode?.preview)
      ? ignNode.preview
      : Array.isArray(ignNode?.rows)
        ? ignNode.rows
        : [];
  const planoCount = Number(planoNode?.count ?? planoNode?.total ?? plano.length) || plano.length;
  const ignoredCount = Number(ignNode?.count ?? ignNode?.total ?? ignored.length) || ignored.length;
  return {
    ...raw,
    plano,
    accounts: plano,
    ignored,
    groups: Array.isArray(raw.groups) ? raw.groups : [],
    planoCount,
    ignoredCount,
    planoPreview: plano.length,
    ignoredPreview: ignored.length,
  };
}



export const api = {
  createSession: async (period?: { month: number; year: number }): Promise<{ session_id: string }> => {
    const r = await req<{
      ok?: boolean;
      session_id?: string;
      session?: { session_id?: string };
    }>("/api/sessions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        company: "Banco BV",
        month: period?.month,
        year: period?.year,
      }),
    });
    const session_id = r.session?.session_id ?? r.session_id;
    if (!session_id) throw new Error("Resposta de /api/sessions sem session_id");
    return { session_id };
  },
  getSession: (id: string) => req<unknown>(`/api/sessions/${id}`),
  uiSummary: async (id: string): Promise<UiSummary> => {
    const raw = await req<UiSummary | { ok?: boolean; summary?: UiSummary }>(
      `/api/sessions/${id}/ui-summary`,
    );
    const unwrapped =
      raw && typeof raw === "object" && "summary" in raw && raw.summary
        ? (raw.summary as UiSummary)
        : (raw as UiSummary);
    return normalizeUiSummary(unwrapped);
  },

  uploadBase: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<{ ok?: boolean; snapshot?: UploadedFileInfo } & UploadedFileInfo>(
      `/api/sessions/${id}/upload/base`,
      { method: "POST", body: fd },
    ).then((r) => r.snapshot ?? r);
  },
  uploadBalancete: (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<{ ok?: boolean; snapshot?: UploadedFileInfo } & UploadedFileInfo>(
      `/api/sessions/${id}/upload/balancete`,
      { method: "POST", body: fd },
    ).then((r) => r.snapshot ?? r);
  },
  cross: async (id: string): Promise<Detection> => {
    const result = await req<CrossResponse>(`/api/sessions/${id}/cross`, { method: "POST" });
    const detection = (result as CrossResponse).detection ?? (result as unknown as Detection);
    saveDetection(detection);
    return detection;
  },

  treatments: async (id: string): Promise<TreatmentsResponse> => {
    const r = await req<{
      ok?: boolean;
      accounts?: PendingAccount[];
      treatments?: Treatment[] | Record<string, Partial<Treatment>>;
    }>(`/api/sessions/${id}/treatments`);
    const raw = r.treatments;
    const list: Treatment[] = Array.isArray(raw)
      ? raw
      : raw && typeof raw === "object"
        ? Object.entries(raw).map(([account, v]) => ({
            account: (v as Treatment).account ?? account,
            destination: ((v as Treatment).destination ?? "Ignorar") as TreatmentDestination,
            group: (v as Treatment).group,
            position_rule: (v as Treatment).position_rule,
            notes: (v as Treatment).notes,
          }))
        : [];
    return { ok: r.ok, accounts: r.accounts ?? [], treatments: list };
  },
  saveTreatments: (id: string, body: { treatments: Treatment[] }) =>
    req<{ ok?: boolean }>(`/api/sessions/${id}/treatments`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  references: async (id: string): Promise<ReferencesPayload> => {
    const raw = await req<any>(`/api/sessions/${id}/references`);
    const refs = (raw && typeof raw === "object" && "references" in raw && raw.references)
      ? raw.references
      : raw;
    return normalizeReferences(refs);
  },
  leadGroups: (id: string) => req<unknown>(`/api/sessions/${id}/lead/groups`),
  sheets: async (id: string): Promise<SheetsIndex> => {
    const r = await req<any>(`/api/sessions/${id}/sheets`);
    // Flask pode retornar:
    //   ["LAIR", "LEAD", ...]
    //   { sheets: ["LAIR", ...] }
    //   { sheets: [{ name: "LAIR", status, rows }] }
    //   { ok, sheets: ... }
    const node = Array.isArray(r) ? r : (r?.sheets ?? r);
    const raw = Array.isArray(node) ? node : node?.sheets ?? [];
    const list = (Array.isArray(raw) ? raw : []).map((s: any) =>
      typeof s === "string"
        ? { name: s }
        : { name: String(s?.name ?? s?.key ?? s?.title ?? ""), key: s?.key, status: s?.status, rows: s?.rows },
    ).filter((s: any) => s.name);
    return { sheets: list };
  },
  sheet: async (id: string, name: string, signal?: AbortSignal): Promise<SheetPayload> => {
    const r = await req<SheetPayload | { ok?: boolean; sheet?: SheetPayload }>(
      `/api/sessions/${id}/sheets/${encodeURIComponent(name)}`,
      { signal },
    );
    if (r && typeof r === "object" && "sheet" in r && (r as any).sheet) {
      return (r as any).sheet as SheetPayload;
    }
    return r as SheetPayload;
  },
  logs: (id: string) => req<unknown>(`/api/sessions/${id}/logs`),
  simulate: async (id: string, body?: unknown): Promise<SimulationResult> => {
    const result = await req<SimulateResponse>(`/api/sessions/${id}/simulate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body ?? {}),
    });
    const sim =
      (result as SimulateResponse).simulation ?? (result as unknown as SimulationResult);
    return sim;
  },
  saveManualInputs: (id: string, body: unknown) =>
    req<unknown>(`/api/sessions/${id}/manual-inputs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  processEasyway: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return req<{
        ok: boolean;
        easyway?: {
          tipo_arquivo: string;
          row_count: number;
          records: Record<string, unknown>[];
          metadata: Record<string, string | null>;
          original_file_name: string;
          excel_file_name: string;
          metadata_file_name: string;
          download_url: string;
          metadata_download_url: string;
        };
        error?: string;
      }>("/api/easyway/process", { method: "POST", body: fd });
    },

  emailPreview: (sessionId: string, type: string, body?: string) => {
    const params = body ? `?body=${encodeURIComponent(body)}` : "";
    return req<{
      ok: boolean;
      data?: Record<string, unknown>;
      html?: string;
      error?: string;
    }>(`/api/sessions/${sessionId}/email-preview/${type}${params}`);
  },

  sendEmail: (
    sessionId: string,
    type: string,
    payload: {
      to: string[];
      cc?: string[];
      subject?: string;
      body?: string;
      password: string;
    },
  ) =>
    req<{ ok: boolean; message?: string; error?: string }>(
      `/api/sessions/${sessionId}/email/${type}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      },
    ),
};

export function formatBytes(n?: number): string {
  if (!n || n <= 0) return "—";
  const u = ["B", "KB", "MB", "GB"];
  let i = 0;
  let v = n;
  while (v >= 1024 && i < u.length - 1) {
    v /= 1024;
    i++;
  }
  return `${v.toFixed(v >= 10 || i === 0 ? 0 : 1).replace(".", ",")} ${u[i]}`;
}
