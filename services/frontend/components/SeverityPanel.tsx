"use client";

import { useState } from "react";

import { ApiError, predictSeverity, type Prediction } from "@/lib/api";

interface Props {
  onError: (message: string) => void;
}

const DEFAULTS = {
  service: "payments",
  error_rate: 0.35,
  latency_p95_ms: 3200,
  cpu_percent: 88,
  memory_percent: 76,
  deploy_recent: true,
  requests_per_minute: 1500,
};

export default function SeverityPanel({ onError }: Props) {
  const [features, setFeatures] = useState(DEFAULTS);
  const [prediction, setPrediction] = useState<Prediction | null>(null);
  const [busy, setBusy] = useState(false);

  function update<K extends keyof typeof DEFAULTS>(key: K, value: (typeof DEFAULTS)[K]) {
    setFeatures((current) => ({ ...current, [key]: value }));
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      setPrediction(await predictSeverity(features));
    } catch (caught) {
      onError(caught instanceof ApiError ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>Severity model</h2>
          <p>RandomForest trained on incident telemetry.</p>
        </div>
        {prediction && <span className="pill">{prediction.model_version}</span>}
      </div>

      <form className="severity-form" onSubmit={submit}>
        <label>
          Service
          <input
            value={features.service}
            onChange={(event) => update("service", event.target.value)}
            required
          />
        </label>
        <label>
          Error rate
          <input
            type="number"
            step="0.01"
            min="0"
            max="1"
            value={features.error_rate}
            onChange={(event) => update("error_rate", Number(event.target.value))}
          />
        </label>
        <label>
          p95 latency (ms)
          <input
            type="number"
            min="0"
            value={features.latency_p95_ms}
            onChange={(event) => update("latency_p95_ms", Number(event.target.value))}
          />
        </label>
        <label>
          CPU %
          <input
            type="number"
            min="0"
            max="100"
            value={features.cpu_percent}
            onChange={(event) => update("cpu_percent", Number(event.target.value))}
          />
        </label>
        <label>
          Memory %
          <input
            type="number"
            min="0"
            max="100"
            value={features.memory_percent}
            onChange={(event) => update("memory_percent", Number(event.target.value))}
          />
        </label>
        <label>
          Requests / min
          <input
            type="number"
            min="0"
            value={features.requests_per_minute}
            onChange={(event) => update("requests_per_minute", Number(event.target.value))}
          />
        </label>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={features.deploy_recent}
            onChange={(event) => update("deploy_recent", event.target.checked)}
          />
          Recent deployment
        </label>
        <button type="submit" disabled={busy}>
          {busy ? "Predicting…" : "Predict severity"}
        </button>
      </form>

      {prediction && (
        <div className="prediction">
          <div className="prediction-head">
            <span className={`badge ${prediction.severity}`}>{prediction.severity}</span>
            <strong>{(prediction.confidence * 100).toFixed(1)}% confidence</strong>
          </div>
          <div className="probabilities">
            {Object.entries(prediction.probabilities).map(([label, probability]) => (
              <div key={label} className="probability">
                <span>{label}</span>
                <div className="bar">
                  <i style={{ width: `${Math.max(probability * 100, 1)}%` }} />
                </div>
                <span>{(probability * 100).toFixed(1)}%</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
