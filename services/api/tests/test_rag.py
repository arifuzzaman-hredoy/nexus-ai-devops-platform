"""RAG ingestion, retrieval quality and citations."""

from __future__ import annotations

QUASAR_DOC = {
    "documents": [
        {
            "id": "custom-quasar",
            "title": "Quasar rollout policy",
            "text": (
                "# Runbook: Quasar rollout policy\n\n"
                "## Symptoms\n\nA quasar deployment wedges the orbital scheduler.\n\n"
                "## Immediate actions\n\n"
                "- Freeze the quasar rollout and notify the orbital team.\n"
                "- Roll back the quasar scheduler to the previous stable orbit.\n"
            ),
            "metadata": {"team": "orbital"},
        }
    ]
}


def test_corpus_is_seeded_at_startup(client):
    response = client.get("/api/v1/rag/stats")
    assert response.status_code == 200
    body = response.json()
    assert body["chunks"] > 0
    assert body["embedder"] == "hash"
    assert body["store"] == "memory"


def test_query_retrieves_database_runbook_with_citations(client):
    response = client.post(
        "/api/v1/rag/query",
        json={"question": "Database connection pool exhausted, API returning 503"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["matches"], "expected at least one runbook match"
    assert body["citations"]
    assert any("connection" in match["title"].lower() for match in body["matches"][:3])
    assert "runbook" in body["answer"].lower()
    assert body["provider"] == "extractive"
    assert body["latency_ms"] >= 0


def test_ingest_requires_api_key(client):
    response = client.post("/api/v1/rag/documents", json=QUASAR_DOC)
    assert response.status_code == 401


def test_ingest_then_retrieve_custom_document(client, auth_headers):
    ingest = client.post("/api/v1/rag/documents", json=QUASAR_DOC, headers=auth_headers)
    assert ingest.status_code == 200, ingest.text
    assert ingest.json()["documents"] == 1
    assert ingest.json()["chunks"] >= 1
    assert ingest.json()["collection"] == "nexus_runbooks"

    response = client.post(
        "/api/v1/rag/query", json={"question": "How do I roll back the quasar scheduler?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["matches"][0]["doc_id"] == "custom-quasar"
    assert body["matches"][0]["score"] > 0.1
    assert body["answer"]


def test_query_with_unknown_topic_is_graceful(client):
    response = client.post(
        "/api/v1/rag/query", json={"question": "Recipe for a mango smoothie with basil"}
    )
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["answer"], str) and body["answer"]
    for match in body["matches"]:
        assert 0 <= match["score"] <= 1


def test_query_validates_top_k(client):
    response = client.post("/api/v1/rag/query", json={"question": "valid question", "top_k": 99})
    assert response.status_code == 422
