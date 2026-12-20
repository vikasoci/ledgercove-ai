import tempfile
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

import ledger
import rag

tmp = tempfile.TemporaryDirectory()
ledger.DB = Path(tmp.name) / "isolated.db"
from main import app

client = TestClient(app, headers={"x-ledger": "1"})


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    for key in ("OLLAMA_MODEL", "OPENROUTER_API_KEY", "PINECONE_API_KEY"):
        monkeypatch.delenv(key, raising=False)


def ask(q, **kwargs):
    r = client.post("/api/ask", json=dict(q=q, **kwargs))
    assert r.status_code == 200, r.text
    return r.json()


def test_demo():
    assert len(client.get("/api/state").json()["transactions"]) == 1512
    assert "$24,600.00" in ask("What was my net cash flow?")["answer"]
    assert "$4,700.00" in ask("How much did I spend in January?")["answer"]
    assert ask("How much interest did I earn in 2024?")["route"] == "year"
    assert "No transactions" in ask("What was my net cash flow?", year=2027)["answer"]


def test_evidence():
    r = ask("How much interest did I earn?")
    assert len(r["sources"]) == 2 and "$1,450.00" in r["answer"]
    assert not ask("How much did I contribute to my HSA?")["sources"]
    assert ask("Find Schedule B instructions")["sources"][0]["url"].startswith(
        "https://www.irs.gov/"
    )


def test_csv():
    def upload(data):
        return client.post("/api/upload?year=2025", files={"file": ("data.csv", data)})

    data = b"Date,Description,Amount\n2025-01-01,ABC,-45.55\n"
    assert upload(data + b"broken").status_code == 422
    assert "1 transactions" in upload(data).json()["message"]
    assert "1 duplicates" in upload(data).json()["message"]
    assert "-$45.55" in ask("net cash flow", space="private")["answer"]
    assert (
        client.post(
            "/api/ask", json={"space": "private", "cloud": True, "q": "hello"}
        ).status_code
        == 403
    )


def test_docs():
    with pymupdf.open() as doc:
        doc.new_page().insert_text((40, 40), "Riverside scholarship award 2025")
        r = client.post(
            "/api/upload?year=2025", files={"file": ("study.pdf", doc.tobytes())}
        )
        assert r.status_code == 200, r.text
    result = ask("Riverside scholarship award", space="private")
    source = result["sources"][0]
    assert source["page"] == 1
    client.post("/api/delete", params={"id": source["id"]})
    assert not ask("Riverside", space="private")["hits"]


def test_pinecone_contract(monkeypatch):
    from types import SimpleNamespace

    records = {}

    class Store:
        def upsert(self, vectors, namespace, batch_size):
            assert all(
                len(v["values"]) == 384 and "text" not in v["metadata"] for v in vectors
            )
            records[namespace] = vectors

        def query(self, namespace, top_k, vector):
            return SimpleNamespace(
                matches=[
                    SimpleNamespace(id=v["id"], score=0.8)
                    for v in records[namespace][:top_k]
                ]
            )

    monkeypatch.setattr(rag, "pine", Store)
    assert len(client.post("/api/sync").json()) == 2
    assert ask("Interest income", cloud=True, lab=True)["hits"]


def test_table():
    chunks = list(
        rag.split("[[TABLE]]\nDate | Amount\n" + "2025-01-01 | $20\n" * 100, "semantic")
    )
    assert len(chunks) > 1 and all("Date | Amount" in x for x in chunks)


def test_fallback_and_keyword(monkeypatch):
    calls = []

    def unavailable():
        calls.append(True)
        raise RuntimeError("Sensitive provider details")

    monkeypatch.setattr(rag, "pine", unavailable)
    r = ask("How much interest did I earn?", cloud=True)
    assert r["provider"] == "Local vectors" and "Using local" in r["warning"]
    assert "Sensitive" not in r["warning"]
    assert (
        ask("interest", mode="keyword", lab=True, cloud=True)["provider"]
        == "Local BM25"
    )
    assert ask("net cash flow", cloud=True)["route"] == "ledger"
    assert (
        client.post("/api/ask", json=dict(q="test", cloud=True, year=2026)).status_code
        == 403
    )
    assert len(calls) == 1


def test_stats(monkeypatch):
    import cloud
    from types import SimpleNamespace

    monkeypatch.setattr(
        cloud,
        "connect",
        lambda **kw: SimpleNamespace(
            describe_index_stats=lambda: SimpleNamespace(
                namespaces={}, total_vector_count=0
            )
        ),
    )
    r = client.post("/api/pinecone").json()
    assert r["connected"] and all(
        s["actual"] == 0 and s["expected"] > 0 for s in r["rows"]
    )
