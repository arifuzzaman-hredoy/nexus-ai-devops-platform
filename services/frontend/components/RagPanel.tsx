"use client";

import { useState } from "react";

import { ApiError, queryRag, type RagAnswer } from "@/lib/api";

interface Props {
  onError: (message: string) => void;
}

export default function RagPanel({ onError }: Props) {
  const [question, setQuestion] = useState("Database connection pool exhausted, API returning 503");
  const [answer, setAnswer] = useState<RagAnswer | null>(null);
  const [busy, setBusy] = useState(false);

  async function ask(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      setAnswer(await queryRag(question));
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
          <h2>Runbook RAG</h2>
          <p>Grounded answers with citations from the operational corpus.</p>
        </div>
        {answer && <span className="pill">{answer.provider}</span>}
      </div>

      <form className="rag-form" onSubmit={ask}>
        <textarea
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          rows={3}
          required
          minLength={3}
        />
        <button type="submit" disabled={busy}>
          {busy ? "Retrieving…" : "Ask runbooks"}
        </button>
      </form>

      {answer && (
        <div className="answer">
          <p>{answer.answer}</p>
          <p className="confidence">
            {answer.latency_ms} ms {answer.cached ? "· cached" : ""}
          </p>
          {answer.citations.length > 0 && (
            <ul className="source-list">
              {answer.matches.map((match) => (
                <li key={match.chunk_id}>
                  <strong>{match.title}</strong>
                  <span>{match.score.toFixed(3)}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
