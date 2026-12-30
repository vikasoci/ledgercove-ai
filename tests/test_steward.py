import asyncio
from contextlib import asynccontextmanager

import pytest
from fastapi import HTTPException

import ledger
from steward import api, tools
from steward import workflow as w


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "DB", tmp_path / "session.db")
    monkeypatch.delenv("STEWARD_TRACE", raising=False)
    ledger.seed()
    tools.setup()
    calls = []

    @asynccontextmanager
    async def session(*args):
        yield {}

    async def read(_, name, args=None):
        calls.append(name)
        if name == w.SEARCH:
            return dict(
                sources=[{"id": "s2"}, {"id": "s3"}], provider="Test", warning=""
            )
        return getattr(tools, name)(**(args or {}))

    monkeypatch.setattr(w, "tools_session", session)
    monkeypatch.setattr(w, "invoke", read)
    return calls


async def start(scope="Annual review", mode="Rules"):
    id = (await api.start(api.Start(scope=scope, mode=mode)))["id"]
    await api.jobs[id]
    return id


def test_review_approval(demo):
    async def check():
        id = await start()
        r = w.load(id)
        assert r["status"] == "waiting" and len(r["proposals"]) == 2
        assert r["facts"][w.COMPARE]["total"] == 145000
        assert r["facts"][w.COMPARE]["rows"][1]["gap"] == 5000
        assert w.SEARCH in demo
        with pytest.raises(ValueError):
            tools.apply(id)
        with pytest.raises(HTTPException):
            api.report(id)
        d = api.Decision(action="approve", selected=["interest"])
        await api.decide(id, d)
        await api.jobs[id]
        assert w.load(id)["applied"] and demo.count(w.WRITE) == 1
        assert "Bank interest" in tools.check_tax_readiness()["open"]
        assert not tools.get_financial_summary()["largest"]["flag"]
        assert api.report(id).body.startswith(b"%PDF")
        assert b"Union Bank" in api.report(id, "csv").body
        with pytest.raises(HTTPException):
            await api.decide(id, d)
        assert tools.apply(id)["applied"] == ["interest"]

    asyncio.run(check())


def test_reject(demo):
    async def check():
        id = await start("Income reconciliation")
        with pytest.raises(HTTPException):
            await api.decide(id, api.Decision(action="approve", selected=["expense"]))
        await api.decide(id, api.Decision(action="reject"))
        await api.jobs[id]
        assert not w.load(id)["applied"] and w.WRITE not in demo
        assert "Bank interest" not in tools.check_tax_readiness()["open"]

    asyncio.run(check())


def test_unavailable_model(demo, monkeypatch):
    async def fail(*a):
        raise TimeoutError

    monkeypatch.setattr(w, "choose", fail)
    id = asyncio.run(start("Tax readiness", "Ollama"))
    r = w.load(id)
    assert r["status"] == "complete" and r["events"][0]["offline"]


def test_retry(demo, monkeypatch):
    real = w.invoke
    attempts = []

    async def flaky(*args):
        attempts.append(1)
        if len(attempts) == 1:
            raise TimeoutError
        return await real(*args)

    monkeypatch.setattr(w, "invoke", flaky)
    r = w.load(asyncio.run(start("Expense review")))
    assert r["status"] == "waiting" and len(attempts) == 2
    assert any(x["action"] == "Retrying read" for x in r["events"])


def test_interruption(demo, monkeypatch):
    original = w.invoke

    async def unavailable(*a):
        raise RuntimeError

    monkeypatch.setattr(w, "invoke", unavailable)
    id = asyncio.run(start("Expense review"))
    assert w.load(id)["status"] == "interrupted"
    monkeypatch.setattr(w, "invoke", original)

    async def retry():
        await api.resume(id)
        await api.jobs[id]

    asyncio.run(retry())
    assert w.load(id)["status"] == "waiting"


def test_bad_sources(demo):
    with ledger.db() as c:
        c.execute(
            "insert into docs select 'copy',space,year,name,pages,url from docs where id='s2'"
        )
        c.execute("delete from docs where id='s3'")
    r = tools.reconcile_financial_records()
    assert r["total"] == 85000 and r["issues"] and r["rows"][1]["gap"] is None


def test_stale_approval(demo):
    async def check():
        id = await start("Expense review")
        with ledger.db() as c:
            c.execute("update tx set amount=-999999 where id='d1-1'")
        await api.decide(id, api.Decision(action="approve", selected=["expense"]))
        await api.jobs[id]
        assert not w.load(id)["applied"]
        assert not tools.get_financial_summary()["largest"]["flag"]

    asyncio.run(check())


def test_read_only_explorer(demo):
    with pytest.raises(HTTPException):
        asyncio.run(api.try_tool(w.WRITE))
