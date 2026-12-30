"""The stdio boundary exposes only the synthetic 2025 household."""

import csv
import json
import os
import re
from decimal import Decimal

from mcp.server.fastmcp import FastMCP

import ledger

mcp = FastMCP("LedgerCove", log_level="ERROR")
READS = [
    "list_financial_documents",
    "get_financial_summary",
    "reconcile_financial_records",
    "check_tax_readiness",
    "search_financial_evidence",
]
WRITE = "apply_review_updates"


def setup():
    with ledger.db() as c:
        c.execute(
            """create table if not exists reviews(id text primary key, status text, snapshot text, decision text, applied integer default 0, created text default current_timestamp)"""
        )


def docs():
    with ledger.db() as c:
        return [
            dict(dict(d), pages=json.loads(d["pages"]))
            for d in c.execute(
                "select * from docs where space='demo' and year=2025 order by id"
            )
        ]


@mcp.tool()
def list_financial_documents() -> dict:
    """Extract labeled amounts and citations from the demo statements."""
    forms = []
    issues = []
    seen = set()
    for d in docs():
        if d["url"]:
            continue
        text = d["pages"][0]
        m = re.search(r"Box (\w+) (.+?): \$([\d,.]+)", text)
        if not m or "2025" not in text or " • " not in d["name"]:
            issues.append("Check unreadable statement " + d["name"])
            continue
        payer, form = d["name"].split(" • ", 1)
        key = (payer, form, m[1])
        if key in seen:
            issues.append("Check duplicate " + d["name"])
            continue
        seen.add(key)
        forms.append(
            dict(
                id=d["id"],
                name=d["name"],
                payer=payer,
                form=form,
                field=m[2],
                cents=int(Decimal(m[3].replace(",", "")) * 100),
                page=1,
            )
        )
    return dict(forms=forms, issues=issues)


@mcp.tool()
def get_financial_summary() -> dict:
    """Calculate ledger income, spending, net cash flow and largest expense for 2025."""
    with ledger.db() as c:
        where = " from tx where space='demo' and date like '2025-%'"
        income, expense, count = c.execute(
            "select sum(max(amount,0)),-sum(min(amount,0)),count(*)" + where
        ).fetchone()
        largest = c.execute(
            "select id,merchant,amount,date,flag"
            + where
            + " and amount<0 order by amount,date,id limit 1"
        ).fetchone()
        if not count:
            raise ValueError("No records")
        return dict(
            income=income,
            spend=expense,
            net=income - expense,
            count=count,
            largest=dict(largest) if largest else None,
        )


@mcp.tool()
def reconcile_financial_records() -> dict:
    """Compare statement interest to the independent synthetic bank posting register."""
    postings = {}
    with open("data/interest-postings.csv") as f:
        for row in csv.DictReader(f):
            if row["date"].startswith("2025-"):
                k = row["payer"]
                postings[k] = postings.get(k, 0) + int(row["amount_cents"])
    inventory = list_financial_documents()
    statements = {
        x["payer"]: x["cents"] for x in inventory["forms"] if x["form"] == "1099-INT"
    }
    rows = []
    for bank in sorted(set(statements) | set(postings)):
        a, b = statements.get(bank), postings.get(bank)
        rows.append(
            dict(
                bank=bank,
                statement=a,
                posted=b,
                gap=None if a is None or b is None else a - b,
            )
        )
    return dict(
        rows=rows,
        total=sum(statements.values()),
        posted=sum(postings.values()),
        issues=inventory["issues"],
    )


@mcp.tool()
def check_tax_readiness() -> dict:
    """Find open review items and expected demo forms lacking evidence."""
    inventory = list_financial_documents()
    forms = inventory["forms"]
    with ledger.db() as c:
        checked = {
            i
            for (i,) in c.execute(
                "select idx from checks where space='demo' and year=2025 and done=1"
            )
        }
    expected = ["W-2", "1099-INT", "1099-DIV", "1099-B", "1098", "1098-T"]
    absent = [f for f in expected if not any(x["form"] == f for x in forms)]
    return dict(
        missing=absent,
        open=[n for i, n in enumerate(ledger.items) if i not in checked],
        issues=inventory["issues"],
    )


@mcp.tool()
def search_financial_evidence() -> dict:
    """Find supporting bank interest evidence using hybrid retrieval."""
    import rag

    serial = json.dumps(docs())
    result = rag.retrieve(
        dict(
            q="Both bank statements 1099-INT interest income",
            serial=serial,
            strategy="semantic",
            mode="hybrid",
            k=5,
            cloud=os.getenv("STEWARD_SEARCH") == "pinecone",
            space="demo",
            year=2025,
            rerank=True,
        )
    )
    return dict(
        provider=result["provider"],
        warning=result["warning"],
        sources=[
            dict(id=h["id"], name=h["name"], page=h["page"]) for h in result["hits"]
        ],
    )


def apply(run_id):
    with ledger.db() as c:
        c.execute("begin immediate")
        r = c.execute("select * from reviews where id=?", (run_id,)).fetchone()
        if not r or not r["decision"]:
            raise ValueError("Review approval required")
        choice = json.loads(r["decision"])
        if choice["action"] != "approve":
            raise ValueError("Not approved")
        if r["applied"]:
            return dict(applied=choice["selected"])
        if r["status"] != "applying":
            raise ValueError("Invalid review state")
        options = {a["key"]: a for a in json.loads(r["snapshot"])["proposals"]}
        for key in choice["selected"]:
            item = options[key]
            if key == "interest":
                if reconcile_financial_records() != item["basis"]:
                    raise ValueError("Changed records")
                c.execute("insert or replace into checks values('demo',2025,1,0)")
            elif key == "expense":
                t = item["basis"]
                if get_financial_summary()["largest"] != t:
                    raise ValueError("Changed records")
                c.execute(
                    "update tx set flag=1 where id=? and space='demo' and date like '2025-%'",
                    (t["id"],),
                )
            else:
                raise ValueError("Unknown change")
        c.execute("update reviews set applied=1 where id=?", (run_id,))
    return dict(applied=choice["selected"])


@mcp.tool()
def apply_review_updates(run_id: str) -> dict:
    """Apply only the changes approved in the local review center, once."""
    return apply(run_id)


if __name__ == "__main__":
    mcp.run(transport="stdio")
