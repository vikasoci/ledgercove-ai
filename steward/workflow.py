"""Bounded tool loops with a durable, server-enforced approval gate."""

import asyncio
import json
import os
import sys
import time
from contextlib import asynccontextmanager
from typing import TypedDict

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

import ledger

from .tools import READS, WRITE

DOC, TOTAL, COMPARE, CHECK, SEARCH = READS
AGENTS = {
    DOC: "Document intelligence",
    TOTAL: "Reconciliation",
    COMPARE: "Reconciliation",
    CHECK: "Tax readiness",
    SEARCH: "Verification",
}
PURPOSE = {
    DOC: "Inspect statement fields and page references",
    TOTAL: "Calculate ledger totals and largest expense",
    COMPARE: "Match bank interest to posted amounts",
    CHECK: "Identify open checklist items and missing form types",
    SEARCH: "Retrieve evidence supporting bank interest",
}
SCOPES = {
    "Annual review": [DOC, TOTAL, COMPARE, CHECK],
    "Income reconciliation": [DOC, COMPARE],
    "Tax readiness": [DOC, CHECK],
    "Expense review": [TOTAL],
}


class State(TypedDict, total=False):
    id: str
    scope: str
    prompt: str
    cloud: bool
    mode: str
    facts: dict
    plan: list
    events: list
    proposals: list
    findings: list
    decision: dict
    report: str


def usd(v):
    return "Unknown" if v is None else ("-" if v < 0 else "") + f"${abs(v) / 100:,.2f}"


def load(id):
    with ledger.db() as c:
        r = c.execute("select * from reviews where id=?", (id,)).fetchone()
        if not r:
            raise KeyError(id)
        return {
            **json.loads(r["snapshot"]),
            "status": r["status"],
            "decision": json.loads(r["decision"] or "null"),
            "created": r["created"],
            "applied": bool(r["applied"]),
        }


def save(s, status):
    with ledger.db() as c:
        c.execute(
            "update reviews set snapshot=?,status=? where id=?",
            (json.dumps(s), status, s["id"]),
        )


@asynccontextmanager
async def tools_session(use_cloud=False):
    env = {
        "LEDGER_DB": str(ledger.DB.resolve()),
        "STEWARD_SEARCH": "pinecone" if use_cloud else "local",
        "LANGSMITH_TRACING": "false",
    }
    client = MultiServerMCPClient(
        {
            "finance": dict(
                transport="stdio",
                command=sys.executable,
                args=["-m", "steward.tools"],
                env=env,
            )
        }
    )
    async with client.session("finance") as session:
        tools = await load_mcp_tools(session)
        yield {t.name: t for t in tools}


async def invoke(tools, name, args=None):
    blocks = await asyncio.wait_for(tools[name].ainvoke(args or {}), timeout=55)
    return json.loads(blocks[0]["text"])


def model_name(mode):
    return (
        os.getenv("NEBIUS_MODEL", "")
        if mode == "Nebius"
        else os.getenv("STEWARD_MODEL") or "qwen3:1.7b"
    )


def chat_model(mode):
    if mode == "Nebius":
        from langchain_openai import ChatOpenAI

        m = ChatOpenAI(
            model=model_name(mode),
            base_url="https://api.studio.nebius.com/v1/",
            api_key=os.environ["NEBIUS_API_KEY"],
            temperature=0,
            timeout=20,
            max_retries=0,
        )
    else:
        from langchain_ollama import ChatOllama

        m = ChatOllama(
            model=model_name(mode),
            base_url="http://127.0.0.1:11434",
            temperature=0,
            reasoning=False,
            num_ctx=2048,
            num_predict=100,
        )
    return m


from langchain.agents import create_agent
from langchain.tools import tool


@tool(return_direct=True)
def request_follow_up() -> str:
    """Escalate when a check identifies an exception that needs review."""
    return "follow-up"


@tool(return_direct=True)
def confirm_check() -> str:
    """Return a check that has no exceptions to the supervisor."""
    return "clear"


def signals(name, r):
    if name == DOC:
        return {"invalid_or_duplicate": len(r["issues"]), "empty": not r["forms"]}
    if name == COMPARE:
        return {
            "unmatched_banks": sum(x["gap"] != 0 for x in r["rows"]),
            "missing_rows": not r["rows"],
        }
    if name == TOTAL:
        return {
            "unbalanced": r["income"] - r["spend"] != r["net"],
            "no_transactions": not r["count"],
        }
    if name == CHECK:
        return {"unreviewed": len(r["open"]), "missing": len(r["missing"])}
    return {"no_evidence": not r["sources"], "search_warning": bool(r["warning"])}


async def assess(mode, name, result):
    # Each specialist can only report a finding. No model has access to the write tool.
    flags = signals(name, result)
    expected = "follow-up" if any(flags.values()) else "clear"
    if mode == "Rules":
        return expected, 0, "Rules"
    role = AGENTS[name]
    assistant = create_agent(
        chat_model(mode),
        tools=[request_follow_up, confirm_check],
        system_prompt=f"You are the {role} reviewer. Check {PURPOSE[name]}. Call request_follow_up for any positive count or true exception. Otherwise call confirm_check. Use one tool only.",
    )
    out = await asyncio.wait_for(
        assistant.ainvoke(
            {"messages": [("user", json.dumps(flags))]}, config={"recursion_limit": 5}
        ),
        timeout=25,
    )
    tokens = sum(
        (getattr(x, "usage_metadata", None) or {}).get("total_tokens", 0)
        for x in out["messages"]
    )
    responses = [x.content for x in out["messages"] if x.type == "tool"]
    # Model suggestions never override accounting controls.
    return expected, tokens, mode if responses == [expected] else "Policy fallback"


async def choose(mode, names, prompt):
    if mode == "Rules":
        return names[0], 0, "Rules"
    schemas = [
        dict(
            type="function",
            function=dict(
                name=n,
                description=PURPOSE[n],
                parameters={"type": "object", "properties": {}, "required": []},
            ),
        )
        for n in names
    ]
    m = chat_model(mode)
    result = await asyncio.wait_for(
        m.bind_tools(schemas).ainvoke(
            [
                (
                    "system",
                    "Choose exactly one available read tool. No parameters. Never issue write actions.",
                ),
                ("human", prompt),
            ]
        ),
        timeout=30,
    )
    tokens = (result.usage_metadata or {}).get("total_tokens", 0)
    for call in result.tool_calls:
        if call["name"] in names:
            return call["name"], tokens, mode
    return names[0], tokens, "Policy fallback"


def event(agent, action, start=None, **kw):
    return dict(
        agent=agent,
        action=action,
        ms=round((time.monotonic() - start) * 1000) if start else 0,
        **kw,
    )


def remaining(s):
    plan = list(SCOPES[s["scope"]])
    rec = s["facts"].get(COMPARE)
    if rec and any(x["gap"] != 0 for x in rec["rows"]):
        plan.append(SEARCH)
    if (
        CHECK in plan
        and s["facts"].get(CHECK, {}).get("missing")
        and SEARCH not in plan
    ):
        plan.append(SEARCH)
    return [n for n in plan if n not in s["facts"]]


def verify(s):
    f = s["facts"]
    items = []
    actions = []
    if DOC in f:
        d = f[DOC]
        items.append(
            f"{len(d['forms'])} statements inspected. "
            + (" ".join(d["issues"]) or "No duplicate form keys detected.")
        )
    if TOTAL in f:
        t = f[TOTAL]
        if t["net"] != t["income"] - t["spend"]:
            raise ValueError("Ledger arithmetic failed")
        items.append(
            f"Ledger income {usd(t['income'])}, spending {usd(t['spend'])}, net {usd(t['net'])}."
        )
        x = t["largest"]
        if x:
            items.append(
                f"Largest debit: {x['merchant']} on {x['date']} for {usd(abs(x['amount']))}."
            )
            if not x["flag"]:
                actions.append(
                    dict(
                        key="expense",
                        label="Flag this largest debit for manual review",
                        basis=x,
                    )
                )
    if COMPARE in f:
        r = f[COMPARE]
        if r["total"] != sum(
            x["cents"] for x in f[DOC]["forms"] if x["form"] == "1099-INT"
        ):
            raise ValueError("Statement mismatch")
        items.append(
            f"Interest on statements {usd(r['total'])}. Separate bank register {usd(r['posted'])}."
        )
        for row in r["rows"]:
            if row["gap"] != 0:
                items.append(
                    f"{row['bank']} needs review. Statement {usd(row['statement'])}, posted {usd(row['posted'])}, difference {usd(row['gap'])}."
                )
        if any(x["gap"] != 0 for x in r["rows"]):
            actions.append(
                dict(
                    key="interest",
                    label="Set Bank interest to open in Tax prep for follow-up",
                    basis=r,
                )
            )
    if CHECK in f:
        c = f[CHECK]
        items.append("Open at review start: " + (", ".join(c["open"]) or "None") + ".")
        items.append(
            "Missing expected form types: "
            + (", ".join(c["missing"]) or "None in the demo profile")
            + "."
        )
    if SEARCH in f:
        evidence = f[SEARCH]
        ids = {h["id"] for h in evidence["sources"]}
        missing = [
            x["payer"]
            for x in f[DOC]["forms"]
            if x["form"] == "1099-INT" and x["id"] not in ids
        ]
        items.append(
            (
                "Search missed " + ", ".join(missing) + ". Check original statements."
                if missing
                else "Interest references checked against the form inventory."
            )
            if evidence["sources"]
            else "Search unavailable. Verify the source forms manually."
        )
    return items, actions


def make_graph(tools, checkpointer):
    async def supervisor(s):
        todo = remaining(s)
        if not todo:
            return {"plan": []}
        choices = [n for n in todo if n != COMPARE or DOC in s["facts"]]
        start = time.monotonic()
        mode = s["mode"]
        if any(e.get("offline") for e in s["events"]):
            mode = "Rules"
        extra = {}
        try:
            n, tokens, provider = await choose(
                mode,
                choices,
                f"{s['scope']}. {s['prompt'][:300]}\nCompleted: {list(s['facts'])}. Choose the next check.",
            )
        except Exception:
            n, tokens, provider = choices[0], 0, "Model unavailable · rules fallback"
            extra["offline"] = True
        e = event(
            "Supervisor",
            f"Delegated to {AGENTS[n]}",
            start,
            provider=provider,
            tokens=tokens,
            **extra,
        )
        u = dict(plan=[n] + [x for x in todo if x != n], events=s["events"] + [e])
        save({**s, **u}, "running")
        return u

    async def specialist(s):
        name = s["plan"][0]
        agent = AGENTS[name]
        events = s["events"].copy()
        for i in range(2):
            start = time.monotonic()
            try:
                result = await invoke(tools, name)
                break
            except Exception:
                events.append(
                    event(
                        agent,
                        "Retrying read" if i == 0 else "Read unavailable",
                        start,
                        tool=name,
                    )
                )
                save({**s, "events": events}, "running")
                if i:
                    if name != SEARCH:
                        raise
                    result = dict(
                        sources=[],
                        provider="Manual review",
                        warning="Search failed twice.",
                    )
                else:
                    await asyncio.sleep(0.3)
        events.append(
            event(
                agent,
                result.get("warning") or PURPOSE[name],
                start,
                tool=name,
                provider=result.get("provider"),
            )
        )
        started = time.monotonic()
        mode = "Rules" if any(e.get("offline") for e in events) else s["mode"]
        extra = {}
        try:
            disposition, tokens, provider = await assess(mode, name, result)
        except Exception:
            disposition, tokens, _ = await assess("Rules", name, result)
            provider = "Rules fallback"
            extra["offline"] = True
        events.append(
            event(
                agent,
                "Follow-up needed" if disposition == "follow-up" else "Check passed",
                started,
                provider=provider,
                tokens=tokens,
                **extra,
            )
        )
        u = dict(facts={**s["facts"], name: result}, events=events)
        save({**s, **u}, "running")
        return u

    def validate(s):
        items, actions = verify(s)
        return dict(
            findings=items,
            proposals=actions,
            events=s["events"]
            + [event("Verification", "Checked totals and prepared review findings")],
        )

    def approval(s):
        answer = interrupt(
            [dict(key=a["key"], label=a["label"]) for a in s["proposals"]]
        )
        return {"decision": answer}

    async def finish(s):
        events = s["events"].copy()
        if s.get("decision", {}).get("action") == "approve":
            start = time.monotonic()
            result = await invoke(tools, WRITE, {"run_id": s["id"]})
            events.append(
                event(
                    "Approval center",
                    f"Applied {len(result['applied'])} selected changes",
                    start,
                    tool=WRITE,
                )
            )
        elif s.get("decision"):
            events.append(
                event("Approval center", "Rejected changes. No records updated.")
            )
        return dict(
            events=events + [event("Verification", "Report ready")], report="ready"
        )

    graph = StateGraph(State)
    graph.add_node("supervisor", supervisor)
    for agent in set(AGENTS.values()):
        graph.add_node(agent, specialist)
        graph.add_edge(agent, "supervisor")
    graph.add_node("validate", validate)
    graph.add_node("approval", approval)
    graph.add_node("finish", finish)
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges(
        "supervisor", lambda s: AGENTS[s["plan"][0]] if s["plan"] else "validate"
    )
    graph.add_conditional_edges(
        "validate", lambda s: "approval" if s["proposals"] else "finish"
    )
    graph.add_edge("approval", "finish")
    graph.add_edge("finish", END)
    return graph.compile(checkpointer=checkpointer)


async def execute(id):
    s = load(id)
    cfg = {"configurable": {"thread_id": id}, "recursion_limit": 24}
    async with (
        AsyncSqliteSaver.from_conn_string(str(ledger.DB) + ".checkpoints") as saver,
        tools_session(s["cloud"]) as tools,
    ):
        app = make_graph(tools, saver)
        prev = await app.aget_state(cfg)
        arg = (
            None
            if prev.values
            else {
                k: v
                for k, v in s.items()
                if k in State.__annotations__ and v is not None
            }
        )
        if prev.interrupts and s["decision"]:
            arg = Command(resume=s["decision"])
        elif prev.interrupts or (prev.values and not prev.next):
            save(prev.values, "waiting" if prev.interrupts else "complete")
            return
        await app.ainvoke(arg, cfg)
        current = await app.aget_state(cfg)
        save(current.values, "waiting" if current.interrupts else "complete")
