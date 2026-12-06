"use client";

import { useCallback, useEffect, useState } from "react";

import IncidentPanel from "@/components/IncidentPanel";
import RagPanel from "@/components/RagPanel";
import SeverityPanel from "@/components/SeverityPanel";
import {
  ApiError,
  getHealth,
  getIncidents,
  getModelInfo,
  getRagStats,
  type Health,
  type Incident,
  type RagStats,
} from "@/lib/api";

export default function Dashboard() {
  const [apiKey, setApiKey] = useState("dev-local-key");
  const [health, setHealth] = useState<Health | null>(null);
  const [stats, setStats] = useState<RagStats | null>(null);
  const [model, setModel] = useState<{ loaded: boolean; version: string | null; metrics: Record<string, number> } | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const saved = window.localStorage.getItem("nexus-api-key");
    if (saved) setApiKey(saved);
  }, []);

  useEffect(() => {
    window.localStorage.setItem("nexus-api-key", apiKey);
  }, [apiKey]);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [healthResponse, statsResponse, modelResponse, incidentsResponse] = await Promise.all([
        getHealth(),
        getRagStats(),
        getModelInfo(),
        getIncidents(),
      ]);
      setHealth(healthResponse);
      setStats(statsResponse);
      setModel(modelResponse);
      setIncidents(incidentsResponse.items);
      setError(null);
    } catch (caught) {
      const message = caught instanceof ApiError ? `${caught.status}: ${caught.message}` : String(caught);
      setError(`API unavailable at ${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"} (${message})`);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const online = health?.status === "ready";
  const accuracy = model?.metrics?.accuracy;

  return (
    <main className="shell">
      <header className="topbar">
        <div className="brand">
          <span className="logo">N</span>
          <div>
            <h1>NEXUS AI</h1>
            <p>Enterprise AI DevOps / MLOps / LLMOps control plane</p>
          </div>
        </div>
        <div className="topbar-actions">
          <span className={`status ${online ? "online" : "offline"}`}>
            <i /> {online ? "API ready" : "API offline"}
          </span>
          <label className="key-input">
            <span>API key</span>
            <input
              type="password"
              value={apiKey}
              onChange={(event) => setApiKey(event.target.value)}
              placeholder="X-API-Key"
              autoComplete="off"
            />
          </label>
          <button className="ghost" onClick={() => void refresh()} disabled={loading}>
            {loading ? "Refreshing" : "Refresh"}
          </button>
        </div>
      </header>

      {error && <div className="banner error">{error}</div>}

      <section className="stats">
        <article className="stat">
          <span>Incidents</span>
          <strong>{incidents.length}</strong>
          <small>latest 25 loaded</small>
        </article>
        <article className="stat">
          <span>Runbook chunks</span>
          <strong>{stats?.chunks ?? "—"}</strong>
          <small>
            {stats ? `${stats.store} · ${stats.embedder}` : "vector store"}
          </small>
        </article>
        <article className="stat">
          <span>Severity model</span>
          <strong>{model?.loaded ? "loaded" : "missing"}</strong>
          <small>{model?.version ?? "train with make train"}</small>
        </article>
        <article className="stat">
          <span>Model accuracy</span>
          <strong>{typeof accuracy === "number" ? `${(accuracy * 100).toFixed(1)}%` : "—"}</strong>
          <small>holdout evaluation</small>
        </article>
      </section>

      <section className="grid">
        <IncidentPanel
          apiKey={apiKey}
          incidents={incidents}
          onChanged={() => void refresh()}
          onError={setError}
        />
        <div className="column">
          <RagPanel onError={setError} />
          <SeverityPanel onError={setError} />
        </div>
      </section>

      <footer className="footer">
        <span>FastAPI · PostgreSQL · Redis · Chroma · MLflow · Prometheus · Grafana · Loki</span>
        <a href={`${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/docs`} target="_blank" rel="noreferrer">
          Open API docs
        </a>
      </footer>
    </main>
  );
}
