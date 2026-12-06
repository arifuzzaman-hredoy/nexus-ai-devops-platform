"use client";

import { useState } from "react";

import {
  analyzeIncident,
  ApiError,
  createIncident,
  type AiAnalysis,
  type Incident,
  type Severity,
} from "@/lib/api";

const SEVERITIES: Severity[] = ["low", "medium", "high", "critical"];

interface Props {
  apiKey: string;
  incidents: Incident[];
  onChanged: () => void;
  onError: (message: string) => void;
}

export default function IncidentPanel({ apiKey, incidents, onChanged, onError }: Props) {
  const [title, setTitle] = useState("Checkout API returning 503 errors");
  const [service, setService] = useState("payments");
  const [severity, setSeverity] = useState<Severity>("high");
  const [description, setDescription] = useState(
    "Payment requests fail after the latest deployment. Error rate is rising and p95 latency is above 4 seconds.",
  );
  const [busy, setBusy] = useState(false);
  const [analyses, setAnalyses] = useState<Record<number, AiAnalysis>>({});
  const [analyzing, setAnalyzing] = useState<number | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await createIncident({ title, service, severity, description }, apiKey);
      onChanged();
    } catch (caught) {
      onError(caught instanceof ApiError ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  }

  async function analyze(id: number) {
    setAnalyzing(id);
    try {
      const result = await analyzeIncident(id, apiKey);
      setAnalyses((current) => ({ ...current, [id]: result }));
      onChanged();
    } catch (caught) {
      onError(caught instanceof ApiError ? caught.message : String(caught));
    } finally {
      setAnalyzing(null);
    }
  }

  return (
    <section className="card incidents">
      <div className="card-head">
        <div>
          <h2>Incidents</h2>
          <p>Create an incident, then run RAG + ML analysis.</p>
        </div>
        <span className="pill">{incidents.length} loaded</span>
      </div>

      <form className="incident-form" onSubmit={submit}>
        <div className="row">
          <label>
            Title
            <input value={title} onChange={(event) => setTitle(event.target.value)} required minLength={3} />
          </label>
          <label>
            Service
            <input value={service} onChange={(event) => setService(event.target.value)} required />
          </label>
          <label>
            Severity
            <select value={severity} onChange={(event) => setSeverity(event.target.value as Severity)}>
              {SEVERITIES.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
        </div>
        <label>
          Description
          <textarea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            rows={3}
            required
            minLength={5}
          />
        </label>
        <button type="submit" disabled={busy}>
          {busy ? "Creating…" : "Create incident"}
        </button>
      </form>

      <div className="incident-list">
        {incidents.length === 0 && <p className="empty">No incidents yet. Create one above.</p>}
        {incidents.map((incident) => {
          const analysis = analyses[incident.id] ?? incident.ai_analysis ?? undefined;
          return (
            <article key={incident.id} className="incident">
              <div className="incident-head">
                <div>
                  <h3>{incident.title}</h3>
                  <p className="meta">
                    #{incident.id} · {incident.service} · {new Date(incident.created_at).toLocaleString()}
                  </p>
                </div>
                <div className="incident-actions">
                  <span className={`badge ${incident.severity}`}>{incident.severity}</span>
                  <span className="badge neutral">{incident.status}</span>
                  <button
                    className="small"
                    onClick={() => void analyze(incident.id)}
                    disabled={analyzing === incident.id}
                  >
                    {analyzing === incident.id ? "Analyzing…" : "Analyze"}
                  </button>
                </div>
              </div>

              {analysis && "summary" in analysis && (
                <div className="analysis">
                  <p>{analysis.summary}</p>
                  <p className="confidence">
                    {analysis.predicted_severity} · {(analysis.severity_confidence * 100).toFixed(0)}% confidence ·{" "}
                    {analysis.severity_source} · {analysis.generated_by} · {analysis.latency_ms} ms
                  </p>
                  {analysis.recommended_actions.length > 0 && (
                    <ol>
                      {analysis.recommended_actions.map((action) => (
                        <li key={action}>{action}</li>
                      ))}
                    </ol>
                  )}
                  {analysis.citations.length > 0 && (
                    <p className="citations">
                      Sources:{" "}
                      {analysis.citations.map((citation) => (
                        <span key={citation.chunk_id}>
                          {citation.title} ({citation.score.toFixed(2)})
                        </span>
                      ))}
                    </p>
                  )}
                </div>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}
