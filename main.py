import cloud
import calendar
import json
import os
import re
import time
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

import ledger as l
import rag

load_dotenv()
for key in ("LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING", "LANGCHAIN_TRACING"):
    os.environ[key] = "false"
l.seed()
app = FastAPI(docs_url=None, redoc_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
Space = Literal["demo", "private"]


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method != "GET" and request.headers.get("x-ledger") != "1":
        return JSONResponse({"detail": "Local app requests only"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


def documents(c, space, year):
    return [
        dict(dict(d), pages=json.loads(d["pages"]))
        for d in c.execute(
            "select * from docs where space=? and year=? order by id", (space, year)
        )
    ]


@app.get("/api/state")
def state(space: Space = "demo", year: int = 2025):
    with l.db() as c:
        years = {2025, 2026, year}
        for r in c.execute(
            "select substr(date,1,4) from tx where space=? union select year from docs where space=?",
            (space, space),
        ):
            years.add(int(r[0]))
        tx = [
            dict(r)
            for r in c.execute(
                "select * from tx where space=? and substr(date,1,4)=? order by date desc,rowid desc",
                (space, str(year)),
            )
        ]
        checks = dict(
            c.execute(
                "select idx,done from checks where space=? and year=?", (space, year)
            )
        )
        return dict(
            years=sorted(years),
            transactions=tx,
            docs=documents(c, space, year),
            items=[
                dict(name=n, done=bool(checks.get(i))) for i, n in enumerate(l.items)
            ],
            pine=bool(cloud.config()[0]),
            remote=bool(
                os.getenv("OPENROUTER_MODEL")
                and os.getenv("OPENROUTER_API_KEY")
                and not os.getenv("OLLAMA_MODEL")
            ),
        )


@app.post("/api/check")
def check(space: Space, year: int, idx: int, done: bool):
    with l.db() as c:
        c.execute(
            "insert or replace into checks values(?,?,?,?)", (space, year, idx, done)
        )


@app.post("/api/edit")
def edit(space: Space, id: str, category: str, flag: bool):
    with l.db() as c:
        c.execute(
            "update tx set category=?,flag=? where id=? and space=?",
            (category.strip() or "Other", flag, id, space),
        )


@app.post("/api/upload")
def upload(file: UploadFile, year: int):
    b = file.file.read(10000001)
    if len(b) > 10000000:
        raise HTTPException(413, "File exceeds 10 MB.")
    with l.db() as c:
        if file.filename.lower().endswith(".csv"):
            try:
                rows = l.parse_csv(b)
            except UnicodeError:
                raise HTTPException(422, "Use a UTF-8 CSV.")
            c.executemany(
                "insert or ignore into tx(id,space,date,merchant,amount,category,account) values(?,?,?,?,?,?,?)",
                rows,
            )
            return dict(
                message=f"{c.total_changes} transactions added • {len(rows) - c.total_changes} duplicates skipped",
                year=int(max(r[2] for r in rows)[:4]),
            )
        try:
            pages = l.extract(b)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                422,
                "Could not read this file. Use a PDF, JPG or PNG with legible text.",
            )
        c.execute(
            "insert or ignore into docs values(?,'private',?,?,?, '')",
            (l.digest(b), year, file.filename, json.dumps(pages)),
        )
        return dict(
            message="Document saved locally"
            if c.total_changes
            else "Document already saved",
            year=year,
        )


@app.post("/api/delete")
def delete(id: str):
    with l.db() as c:
        c.execute("delete from docs where id=? and space='private'", (id,))
    rag.build.cache_clear()
    rag.score.cache_clear()


class Question(BaseModel):
    q: str = Field(min_length=1, max_length=600)
    space: Space = "demo"
    year: int = 2025
    strategy: Literal["fixed", "semantic"] = "semantic"
    mode: Literal["hybrid", "keyword", "dense"] = "hybrid"
    rerank: bool = True
    cloud: bool = False
    k: int = Field(default=5, ge=1, le=10)
    lab: bool = False


@app.post("/api/ask")
def ask(req: Question):
    if req.cloud and (req.space != "demo" or req.year != 2025):
        raise HTTPException(403, "Only demo data can use Pinecone.")
    start = time.perf_counter()
    with l.db() as c:
        serial = json.dumps(documents(c, req.space, req.year))
        where = "space=? and substr(date,1,4)=?"
        params = [req.space, str(req.year)]
        labels = []

        def contains(phrase):
            return re.search(r"\b" + re.escape(phrase.lower()) + r"\b", req.q.lower())

        for field in ["category", "account", "merchant"]:
            values = [
                row[0]
                for row in c.execute(
                    f"select distinct {field} from tx where space=?", (req.space,)
                )
                if contains(row[0]) and row[0].lower() != "income"
            ]
            if values:
                where += f" and {field} in (" + ",".join("?" for _ in values) + ")"
                params += values
                labels += values
        for i in range(1, 13):
            if contains(calendar.month_name[i]) or contains(calendar.month_abbr[i]):
                where += " and substr(date,6,2)=?"
                params.append(f"{i:02}")
                labels.append(calendar.month_name[i])
                break
        income, spend, n = c.execute(
            "select coalesce(sum(max(amount,0)),0),coalesce(-sum(min(amount,0)),0),count(*) from tx where "
            + where,
            params,
        ).fetchone()
    args = dict(
        **req.model_dump(),
        serial=serial,
        totals=dict(
            income=income,
            spend=spend,
            count=n,
            label=" / ".join(labels) or "Full ledger",
        ),
    )
    try:
        result = rag.retrieve(args) if req.lab else rag.app_graph.invoke(args)
    except Exception as e:
        if isinstance(e, StopIteration):
            raise HTTPException(503, "Download local models using scripts/models.py.")
        raise HTTPException(
            503,
            "Retrieval or generation failed. Check local models, provider settings and index sync.",
        )
    return dict(
        ms=round((time.perf_counter() - start) * 1000),
        **{
            k: v
            for k, v in result.items()
            if k
            in [
                "engine",
                "hits",
                "answer",
                "count",
                "sources",
                "route",
                "provider",
                "warning",
                "search_ms",
            ]
        },
    )


@app.post("/api/sync")
def sync():
    try:
        with l.db() as c:
            return rag.sync(json.dumps(documents(c, "demo", 2025)))
    except Exception as exc:
        raise HTTPException(503, cloud.message(exc)) from None


@app.post("/api/pinecone")
def status(create: bool = False):
    name = cloud.config()[1]
    with l.db() as c:
        serial = json.dumps(documents(c, "demo", 2025))
    rows = [
        dict(
            strategy=s,
            namespace=rag.namespace(serial, s),
            expected=len(rag.build(serial, s)[0]),
            actual=None,
        )
        for s in ["fixed", "semantic"]
    ]
    result = dict(index=name, rows=rows, connected=False, missing=False)
    start = time.perf_counter()
    try:
        index = cloud.connect(create=create)
        stats = index.describe_index_stats()
        for row in rows:
            ns = stats.namespaces.get(row["namespace"])
            row["actual"] = ns.vector_count if ns else 0
        result.update(
            connected=True,
            ms=round((time.perf_counter() - start) * 1000),
            total=stats.total_vector_count,
        )
    except Exception as exc:
        result.update(
            error=cloud.message(exc),
            missing=type(exc).__name__ == "NotFoundError" and name == "ledgercove-rag",
        )
    return result


from steward.api import router as steward_router

app.include_router(steward_router)

app.mount("/", StaticFiles(directory="web/dist", html=True, check_dir=False))
