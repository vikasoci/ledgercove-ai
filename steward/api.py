"""Local demo review API. The model has no direct approval capability."""

import asyncio
import csv
import io
import json
import os
import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

import ledger

from . import workflow as w
from .report import report_pdf
from .tools import READS, WRITE, setup

router = APIRouter(prefix="/api/steward")
setup()
with ledger.db() as c:
    c.execute(
        "update reviews set status='interrupted' where status in ('running','applying')"
    )
jobs = {}


class Start(BaseModel):
    scope: str
    prompt: str = Field(default="", max_length=300)
    mode: Literal["Ollama", "Nebius", "Rules"] = "Ollama"
    cloud: bool = False


class Decision(BaseModel):
    action: Literal["approve", "reject"]
    selected: list[Literal["interest", "expense"]] = Field(default_factory=list)
    note: str = Field(default="", max_length=240)


def trace(run):
    # No prompts, amounts, document text, user notes or private records.
    from datetime import datetime, timezone

    from langsmith import Client

    client = Client(
        api_url="https://aws.api.smith.langchain.com",
        api_key=os.environ["LANGSMITH_API_KEY"],
        auto_batch_tracing=False,
    )
    now = datetime.now(timezone.utc)
    client.create_run(
        name="LedgerCove demo review",
        run_type="chain",
        project_name=os.getenv("LANGSMITH_PROJECT") or "LedgerCove-AI",
        inputs={"scope": run["scope"]},
        outputs={
            "status": run["status"],
            "steps": [
                {k: v for k, v in e.items() if k in ("agent", "tool", "ms", "tokens")}
                for e in run["events"]
            ],
        },
        start_time=now,
        end_time=now,
    )


async def worker(id):
    try:
        await w.execute(id)
        if os.getenv("STEWARD_TRACE") == "1" and os.getenv("LANGSMITH_API_KEY"):
            try:
                await asyncio.to_thread(trace, w.load(id))
            except Exception:
                pass
    except (Exception, asyncio.CancelledError):
        with ledger.db() as c:
            c.execute(
                "update reviews set status='interrupted' where id=? and status in ('running','applying')",
                (id,),
            )
    finally:
        jobs.pop(id, None)


def launch(id):
    jobs[id] = asyncio.create_task(worker(id))
    return {"id": id}


def get(id):
    try:
        return w.load(id)
    except KeyError:
        raise HTTPException(404, "Unknown review.")


@router.get("")
def history():
    with ledger.db() as c:
        rows = c.execute(
            "select id,created,status,json_extract(snapshot,'$.scope') as scope from reviews order by rowid desc limit 50"
        ).fetchall()
    return dict(
        runs=[dict(x) for x in rows],
        tools=[*READS, WRITE],
        scopes=list(w.SCOPES),
        model=w.model_name("Ollama"),
        nebius=bool(os.getenv("NEBIUS_API_KEY") and os.getenv("NEBIUS_MODEL")),
        trace=bool(
            os.getenv("STEWARD_TRACE") == "1" and os.getenv("LANGSMITH_API_KEY")
        ),
    )


@router.post("/start")
async def start(request: Start):
    if request.scope not in w.SCOPES:
        raise HTTPException(422, "Choose one of the supported review types.")
    if request.mode == "Nebius" and not history()["nebius"]:
        raise HTTPException(422, "Set the Nebius key and model first.")
    if jobs:
        raise HTTPException(
            409, "A review is running. Open its activity to follow progress."
        )
    id = uuid.uuid4().hex
    state = dict(
        **request.model_dump(),
        id=id,
        facts={},
        plan=w.SCOPES[request.scope],
        events=[],
        findings=[],
        proposals=[],
    )
    with ledger.db() as c:
        c.execute(
            "insert into reviews(id,status,snapshot) values(?,'running',?)",
            (id, json.dumps(state)),
        )
    return launch(id)


@router.get("/run/{id}")
def read(id: str):
    return get(id)


@router.post("/run/{id}/decision")
async def decide(id: str, d: Decision):
    s = get(id)
    keys = {p["key"] for p in s["proposals"]}
    if (
        (d.action == "approve") != bool(d.selected)
        or len(d.selected) != len(set(d.selected))
        or not set(d.selected) <= keys
    ):
        raise HTTPException(422, "Select only proposed actions, or reject all.")
    with ledger.db() as c:
        if not c.execute(
            "update reviews set status='applying',decision=? where id=? and status='waiting' and decision is null",
            (d.model_dump_json(), id),
        ).rowcount:
            raise HTTPException(409, "This review is no longer awaiting approval.")
    return launch(id)


@router.post("/run/{id}/resume")
async def resume(id: str):
    if id in jobs:
        raise HTTPException(409, "Already running.")
    with ledger.db() as c:
        if not c.execute(
            "update reviews set status=case when decision is null then 'running' else 'applying' end where id=? and status='interrupted'",
            (id,),
        ).rowcount:
            raise HTTPException(409, "Only interrupted runs can resume.")
    return launch(id)


@router.post("/tool/{name}")
async def try_tool(name: str, cloud: bool = False):
    if name not in READS:
        raise HTTPException(403, "Only read tools are available here.")
    try:
        async with w.tools_session(cloud) as tools:
            return await w.invoke(tools, name)
    except Exception:
        raise HTTPException(503, "Tool unavailable. Verify the local installation.")


@router.get("/run/{id}/report")
def report(id: str, kind: Literal["pdf", "csv"] = "pdf"):
    s = get(id)
    if s["status"] != "complete":
        raise HTTPException(409, "Complete the review first.")
    if kind == "pdf":
        data = report_pdf(s)
    else:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["Review", "Finding"])
        for finding in s["findings"]:
            writer.writerow([id, finding])
        data = out.getvalue()
    return Response(
        data,
        media_type="application/pdf" if kind == "pdf" else "text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="LedgerCove-{id[:8]}.{kind}"'
        },
    )
