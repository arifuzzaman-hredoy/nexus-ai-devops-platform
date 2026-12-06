const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Severity = "low" | "medium" | "high" | "critical";

export interface Citation {
  chunk_id: string;
  title: string;
  score: number;
}

export interface AiAnalysis {
  incident_id: number;
  summary: string;
  predicted_severity: Severity;
  severity_confidence: number;
  severity_source: string;
  recommended_actions: string[];
  citations: Citation[];
  model_version: string | null;
  generated_by: string;
  latency_ms: number;
}

export interface Incident {
  id: number;
  title: string;
  description: string;
  service: string;
  severity: Severity;
  status: string;
  source: string;
  tags: string[];
  ai_analysis: AiAnalysis | null;
  created_at: string;
  updated_at: string;
}

export interface IncidentList {
  items: Incident[];
  total: number;
}

export interface RagAnswer {
  answer: string;
  provider: string;
  citations: Citation[];
  matches: { chunk_id: string; doc_id: string; title: string; score: number }[];
  latency_ms: number;
  cached: boolean;
}

export interface RagStats {
  chunks: number;
  documents: number;
  embedder: string;
  store: string;
  dimension: number;
}

export interface Prediction {
  severity: Severity;
  confidence: number;
  probabilities: Record<string, number>;
  model_version: string;
  latency_ms: number;
}

export interface Health {
  status: string;
  checks: Record<string, string>;
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: unknown };
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body);
    } catch {
      // keep the status text
    }
    throw new ApiError(detail, response.status);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

const keyHeader = (apiKey: string) => ({ "X-API-Key": apiKey });

export const getHealth = () => request<Health>("/health/ready");
export const getRagStats = () => request<RagStats>("/api/v1/rag/stats");
export const getModelInfo = () =>
  request<{ loaded: boolean; version: string | null; metrics: Record<string, number> }>(
    "/api/v1/predictions/model",
  );
export const getIncidents = () => request<IncidentList>("/api/v1/incidents?limit=25");

export const createIncident = (
  payload: {
    title: string;
    description: string;
    service: string;
    severity: Severity;
  },
  apiKey: string,
) =>
  request<Incident>("/api/v1/incidents", {
    method: "POST",
    headers: keyHeader(apiKey),
    body: JSON.stringify(payload),
  });

export const analyzeIncident = (id: number, apiKey: string) =>
  request<AiAnalysis>(`/api/v1/incidents/${id}/analyze`, {
    method: "POST",
    headers: keyHeader(apiKey),
  });

export const queryRag = (question: string) =>
  request<RagAnswer>("/api/v1/rag/query", {
    method: "POST",
    body: JSON.stringify({ question, top_k: 4 }),
  });

export const predictSeverity = (features: {
  service: string;
  error_rate: number;
  latency_p95_ms: number;
  cpu_percent: number;
  memory_percent: number;
  deploy_recent: boolean;
  requests_per_minute: number;
}) =>
  request<Prediction>("/api/v1/predictions/severity", {
    method: "POST",
    body: JSON.stringify({ ...features, hour_of_day: new Date().getHours(), open_incidents: 0 }),
  });
