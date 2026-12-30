import React, { useState as state, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import {
  Sparkles,
  Plus,
  ArrowRight,
  Send,
  ArrowUpRight,
  ShoppingBasket,
  Train,
  BriefcaseBusiness,
  ReceiptText,
  FileText,
  Sun,
  Moon,
  X,
  Trash2,
  Download,
  Flag,
  FlaskConical,
  Database,
  ChevronRight,
  Lock,
} from "lucide-react";
import "@fontsource/dm-sans/400.css";
import "@fontsource/dm-sans/500.css";
import "@fontsource/dm-sans/700.css";
import "@fontsource/fraunces/600.css";
import "./style.css";
import Steward from "./Steward";
const pages = [
  "Overview",
  "Transactions",
  "Tax prep",
  "Documents",
  "RAG Lab",
  "AI Steward",
];
const months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const usd = (v: number, full = false) =>
  (v / 100).toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: full || v % 100 ? 2 : 0,
  });
const logo = <img width="46" alt="" src="/mark.svg" />;
async function api(path: string, params = {}, body?: any) {
  const r = await fetch("/api/" + path + "?" + new URLSearchParams(params), {
    method: path === "state" ? "GET" : "POST",
    headers: {
      "X-Ledger": "1",
      ...(body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
    },
    body: body instanceof FormData ? body : JSON.stringify(body),
  });
  const data = await r.json();
  if (!r.ok)
    throw Error(
      typeof data.detail === "string" ? data.detail : "Check your input.",
    );
  return data;
}
function App() {
  const [page, go] = state(0),
    [space, setSpace] = state("demo"),
    [year, setYear] = state(2025),
    [data, set] = state<any>(),
    [modal, show] = state(""),
    [dark, theme] = state(false),
    [notice, msg] = state(""),
    [busy, work] = state(false),
    [source, preview] = state<any>(),
    [q, type] = state(""),
    [chat, talk] = state<any[]>([]),
    [filters, filter] = state<any>({}),
    [limit, more] = state(25),
    [lab, results] = state<any[]>([]),
    [settings, configure] = state<any>({
      mode: "hybrid",
      strategy: "semantic",
      rerank: true,
      k: 5,
      cloud: false,
    }),
    [connection, setConnection] = state<any>(null),
    [checking, setChecking] = state(false),
    [pending, setPending] = state(""),
    [askError, setAskError] = state(""),
    [labq, query] = state("How much interest did I earn?");
  const scope = { space, year },
    demo = space === "demo";
  const load = () => api("state", scope).then(set);
  useEffect(() => {
    let active = true;
    set(undefined);
    talk([]);
    results([]);
    filter({});
    type("");
    query("How much interest did I earn?");
    setConnection(null);
    setAskError("");
    configure({ ...settings, cloud: false });
    api("state", scope)
      .then((d) => {
        if (!active) return;
        configure((prev) => ({
          ...prev,
          cloud:
            demo &&
            year === 2025 &&
            d.pine &&
            localStorage.getItem("cove-db") !== "local",
        }));
        set(d);
      })
      .catch((e) => msg(e.message));
    return () => {
      active = false;
    };
  }, [space, year]);
  useEffect(() => {
    if (notice) {
      const t = setTimeout(() => msg(""), 5500);
      return () => clearTimeout(t);
    }
  }, [notice]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") show("");
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  const eligible = demo && year === 2025;
  async function refresh(sync = false, create = false) {
    setChecking(true);
    try {
      if (sync) await api("sync");
      let info = await api("pinecone", { create });
      if (
        !sync &&
        info.connected &&
        localStorage.getItem("auto-demo") === "yes" &&
        info.rows.some((r) => r.actual < r.expected)
      ) {
        await api("sync");
        info = await api("pinecone");
      }
      setConnection(info);
      if (sync) msg("Demo sync submitted. Refresh counts after indexing.");
    } catch (e: any) {
      msg(e.message);
    } finally {
      setChecking(false);
    }
  }
  useEffect(() => {
    if (page === 4 && eligible) refresh();
  }, [page, space, year]);
  function selectDb(enabled: boolean) {
    localStorage.setItem("cove-db", enabled ? "pine" : "local");
    configure({ ...settings, cloud: enabled });
  }
  if (!data) return <main>{notice || "Opening LedgerCove…"}</main>;
  const { transactions: tx, docs, items } = data;
  const done = items.filter((x) => x.done).length;
  const sum = (rows, positive) =>
    rows.reduce((v, t) => v + Math.max(0, positive ? t.amount : -t.amount), 0);
  const income = sum(tx, true),
    spend = sum(tx, false);
  const chart = months.map((month, i) => {
    let a = tx.filter((t) => +t.date.slice(5, 7) === i + 1);
    return { month, Income: sum(a, true) / 100, Spending: sum(a, false) / 100 };
  });
  const filtered = tx.filter(
    (t) =>
      (!filters.search ||
        t.merchant.toLowerCase().includes(filters.search.toLowerCase())) &&
      ["account", "category"].every(
        (k) => !filters[k] || t[k] === filters[k],
      ) &&
      (!filters.from || t.date >= filters.from) &&
      (!filters.to || t.date <= filters.to) &&
      (!filters.flag || t.flag),
  );
  const patch = (key, v) => {
    filter({ ...filters, [key]: v });
    more(25);
  };
  async function task(fn) {
    work(true);
    try {
      await fn();
    } catch (e: any) {
      msg(e.message);
    } finally {
      work(false);
    }
  }
  const update = (path, params) =>
    task(async () => {
      await api(path, { ...scope, ...params });
      await load();
    });
  function view(s) {
    const d = docs.find((x) => x.id === s.id);
    if (d) {
      preview({ ...d, page: s.page || 1 });
      show("Preview");
    }
  }
  function upload(file: File) {
    task(async () => {
      const form = new FormData();
      form.append("file", file);
      const r = await api("upload", { year }, form);
      show("");
      msg(r.message);
      filter({});
      if (!demo && year === r.year) await load();
      setSpace("private");
      setYear(r.year);
      talk([]);
      results([]);
      go(file.name.toLowerCase().endsWith(".csv") ? 1 : 3);
    });
  }
  function ask(question: string, fromLab = false) {
    question = question.trim();
    if (!question || busy) return;
    if (fromLab) show("Ask Cove");
    setPending(question);
    setAskError("");
    type("");
    task(async () => {
      try {
        const r = await api(
          "ask",
          {},
          {
            ...scope,
            q: question,
            ...(fromLab ? settings : { cloud: settings.cloud }),
          },
        );
        if (!r.answer)
          throw Error(
            "No answer returned. Check the workspace and year, then try again.",
          );
        talk([{ question, ...r }, ...chat]);
      } catch (e: any) {
        type(question);
        setAskError(e.message);
      } finally {
        setPending("");
      }
    });
  }
  function run(compare, providers = false) {
    task(async () => {
      const runs = providers
        ? [
            [settings.strategy, settings.rerank, false],
            [settings.strategy, settings.rerank, true],
          ]
        : compare
          ? [
              ["fixed", false],
              ["fixed", true],
              ["semantic", false],
              ["semantic", true],
            ]
          : [[settings.strategy, settings.rerank]];
      const out: any[] = [];
      results([]);
      for (const [strategy, rerank, cloud = settings.cloud] of runs) {
        const r = await api(
          "ask",
          {},
          {
            ...scope,
            ...settings,
            q: labq,
            lab: true,
            strategy,
            rerank,
            cloud,
          },
        );
        out.push({ ...r, strategy, rerank, cloud });
        results([...out]);
      }
    });
  }
  function download() {
    const cells = (row) =>
      row
        .map(
          (v) =>
            '"' +
            String(v)
              .replace(/^[\s]*[=+@-]/, (m) =>
                typeof v === "string" ? "'" + m : m,
              )
              .replaceAll('"', '""') +
            '"',
        )
        .join(",");
    const blob = new Blob(
      [
        [
          ["Date", "Merchant", "Amount", "Category", "Account", "Review"],
          ...filtered.map((t) => [
            t.date,
            t.merchant,
            t.amount / 100,
            t.category,
            t.account,
            t.flag,
          ]),
        ]
          .map(cells)
          .join("\n"),
      ],
      { type: "text/csv" },
    );
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "ledgercove-" + year + ".csv";
    link.click();
    URL.revokeObjectURL(link.href);
  }
  const rows = (list, edit = false) =>
    list.length ? (
      list.map((t) => {
        const Icon =
          t.amount > 0
            ? BriefcaseBusiness
            : t.category === "Groceries"
              ? ShoppingBasket
              : t.category === "Transport"
                ? Train
                : ReceiptText;
        return (
          <div className="row" key={t.id}>
            <span className={"icon " + (t.amount > 0 ? "green" : "")}>
              <Icon size={21} />
            </span>
            <div className="grow">
              <strong>{t.merchant}</strong>
              <small>
                {new Date(t.date + "T12:00").toLocaleDateString("en-US", {
                  month: "short",
                  day: "numeric",
                  year: "numeric",
                })}{" "}
                · {t.account}
              </small>
            </div>
            {edit ? (
              <>
                <input
                  className="category"
                  aria-label="Edit category"
                  defaultValue={t.category}
                  onBlur={(e) => {
                    if (t.category !== e.target.value)
                      update("edit", {
                        id: t.id,
                        category: e.target.value,
                        flag: !!t.flag,
                      });
                  }}
                />
                <button
                  className="plain"
                  aria-label="Flag for review"
                  onClick={() =>
                    update("edit", {
                      id: t.id,
                      category: t.category,
                      flag: !t.flag,
                    })
                  }
                >
                  <Flag size={17} fill={t.flag ? "#eeac4e" : "none"} />
                </button>
              </>
            ) : (
              <span className={"pill " + (t.amount > 0 ? "green" : "")}>
                {t.category}
              </span>
            )}
            <b className={t.amount > 0 ? "positive" : ""}>
              {t.amount > 0 ? "+" : ""}
              {usd(t.amount, true)}
            </b>
          </div>
        );
      })
    ) : (
      <p>No matching transactions. Check your filters or import a CSV.</p>
    );
  const assistant = (wide = false) => (
    <div className="chat">
      <small>
        {demo ? "Demo household" : "Private workspace"} · {year}
      </small>
      {pending && <p role="status">Looking up “{pending}”</p>}
      {askError && <p role="alert">{askError}</p>}
      {!docs.length && (
        <p>
          No documents in this workspace for {year}. For the sample interest
          answer, select Demo household and 2025.
        </p>
      )}
      {!pending && !chat.length && (
        <>
          <p>
            Ask about your {year} records and see the sources behind each
            answer.
          </p>
          {[
            "How much interest did I earn?",
            "What was my net cash flow?",
            "Find Schedule B instructions",
          ].map(
            (s, i) =>
              (wide || i < 2) && (
                <button key={s} className="suggest" onClick={() => ask(s)}>
                  {s}
                  <ArrowUpRight size={16} />
                </button>
              ),
          )}
        </>
      )}
      {!pending &&
        !askError &&
        chat.slice(0, 1).map((r, i) => (
          <article key={i}>
            <div className="bubble">{r.question}</div>
            <p>{r.answer}</p>
            <div className="wrap">
              {r.sources.map((s, j) => (
                <button key={j} className="chip" onClick={() => view(s)}>
                  [{j + 1}] {s.name} · p. {s.page}
                </button>
              ))}
            </div>
            <small>
              {r.engine} · {r.provider && r.provider + " · "}
              {r.ms} ms {r.warning}
            </small>
          </article>
        ))}
      {settings.cloud && (
        <small>
          Demo document queries use Pinecone embeddings. Keep personal details
          in Private workspace.
        </small>
      )}
      {data.remote && demo && (
        <small>Demo questions and evidence may go to OpenRouter.</small>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(q);
        }}
      >
        <input
          aria-label="Ask Cove"
          placeholder={busy ? "Working…" : "Ask a question…"}
          value={q}
          onChange={(e) => type(e.target.value)}
          maxLength={600}
        />
        <button disabled={busy} aria-label="Send">
          <Send size={18} />
        </button>
      </form>
      {wide &&
        chat.slice(1).map((r, i) => (
          <details key={i}>
            <summary>{r.question}</summary>
            {r.answer}
          </details>
        ))}
    </div>
  );
  const tax = (
    <section className="tax">
      <h2>Tax prep</h2>
      <h3>
        {done} of {items.length}
      </h3>
      checklist items complete
      <div className="meter">
        <div>
          <i style={{ width: (done / items.length) * 100 + "%" }} />
        </div>
        {Math.round((done / items.length) * 100)}%
      </div>
      <button className="link" onClick={() => go(2)}>
        {done === items.length
          ? "Review checklist"
          : "Review " + (items.length - done) + " open items"}{" "}
        <ArrowRight size={18} />
      </button>
    </section>
  );
  return (
    <div className={dark ? "dark" : ""}>
      <header>
        <div className="bar">
          <button className="brand" onClick={() => go(0)}>
            {logo}LedgerCove
          </button>
          <nav>
            {pages.map((p, i) => (
              <button
                key={p}
                className={page === i ? "active" : ""}
                onClick={() => go(i)}
              >
                {p}
              </button>
            ))}
          </nav>
          <button className="soft" onClick={() => show("Ask Cove")}>
            <Sparkles size={17} /> Ask Cove
          </button>
          <button
            aria-label="Toggle theme"
            className="plain"
            onClick={() => theme(!dark)}
          >
            {dark ? <Sun /> : <Moon size={20} />}
          </button>
        </div>
      </header>
      <main>
        <div className="heading">
          <div>
            <h1>{page ? pages[page] : "Financial overview"}</h1>
            <div className="scope">
              <select
                aria-label="Workspace"
                disabled={busy}
                value={space}
                onChange={(e) => setSpace(e.target.value)}
              >
                <option value="demo">Demo household</option>
                <option value="private">Private workspace</option>
              </select>{" "}
              /{" "}
              <select
                disabled={busy}
                aria-label="Year"
                value={year}
                onChange={(e) => setYear(+e.target.value)}
              >
                {data.years.map((y) => (
                  <option key={y} value={y}>
                    Jan – Dec {y}
                  </option>
                ))}
              </select>
            </div>
          </div>
          {page === 0 && eligible ? (
            <button onClick={() => go(5)}>
              <Sparkles size={18} />
              Smart review
            </button>
          ) : (
            page !== 5 && (
              <button
                onClick={() =>
                  show(page === 3 ? "Upload document" : "Import CSV")
                }
              >
                <Plus size={19} />
                {page === 3 ? "Upload document" : "Import CSV"}
              </button>
            )
          )}
        </div>
        {page === 5 &&
          (eligible ? (
            <Steward cloud={settings.cloud} refresh={load} view={view} />
          ) : (
            <section>
              <h2>Demo workspace only</h2>
              <p>
                AI Steward uses synthetic financial statements. Your private
                records stay separate.
              </p>
              <button
                onClick={() => {
                  setSpace("demo");
                  setYear(2025);
                }}
              >
                Open 2025 demo
              </button>
            </section>
          ))}
        {page === 0 && (
          <>
            <div className="grid">
              <section>
                <h2>Net cash flow</h2>
                <h3>{usd(income - spend)}</h3>
                <div className="legend">
                  <span>
                    Income <b>{usd(income)}</b>
                  </span>
                  <span>
                    Spending <b>{usd(spend)}</b>
                  </span>
                </div>
                <div className="chart">
                  <ResponsiveContainer>
                    <BarChart
                      data={chart}
                      margin={{ left: 0, right: 4, top: 10, bottom: 0 }}
                    >
                      <CartesianGrid vertical={false} stroke="var(--line)" />
                      <XAxis
                        dataKey="month"
                        axisLine={false}
                        tickLine={false}
                        tickMargin={9}
                        fontSize={12}
                        stroke="var(--muted)"
                      />
                      <YAxis
                        width={56}
                        tickFormatter={(v) => "$" + v.toLocaleString()}
                        fontSize={11}
                        axisLine={false}
                        tickLine={false}
                        stroke="var(--muted)"
                      />
                      <Tooltip
                        formatter={(v: any) => usd(v * 100)}
                        contentStyle={{
                          background: "var(--card)",
                          borderRadius: 10,
                        }}
                        cursor={{ fill: "#90abac21" }}
                      />
                      <Bar
                        dataKey="Income"
                        fill="var(--teal)"
                        radius={[3, 3, 0, 0]}
                      />
                      <Bar
                        dataKey="Spending"
                        fill="#edac49"
                        radius={[3, 3, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>
              {tax}
            </div>
            <div className="grid lower">
              <section>
                <div className="between">
                  <h2>Recent transactions</h2>
                  <button className="link" onClick={() => go(1)}>
                    View all <ArrowRight size={15} />
                  </button>
                </div>
                {rows(tx.slice(0, 4))}
              </section>
              <section>
                <h2>{logo} Ask Cove</h2>
                {assistant()}
              </section>
            </div>
          </>
        )}
        {page === 1 && (
          <section>
            <div className="wrap filters">
              <input
                placeholder="Search merchants"
                value={filters.search || ""}
                onChange={(e) => patch("search", e.target.value)}
              />
              {["account", "category"].map((k) => (
                <select
                  key={k}
                  value={filters[k] || ""}
                  onChange={(e) => patch(k, e.target.value)}
                >
                  <option value="">
                    All {k === "account" ? "accounts" : "categories"}
                  </option>
                  {Array.from(new Set<string>(tx.map((t) => t[k]))).map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              ))}
              {["from", "to"].map((k) => (
                <label key={k}>
                  {k}{" "}
                  <input
                    type="date"
                    value={filters[k] || ""}
                    onChange={(e) => patch(k, e.target.value)}
                  />
                </label>
              ))}
              <label>
                <input
                  type="checkbox"
                  checked={!!filters.flag}
                  onChange={(e) => patch("flag", e.target.checked)}
                />{" "}
                Review
              </label>
              <button className="soft" onClick={() => filter({})}>
                Clear
              </button>
              <button onClick={download}>
                <Download size={16} />
                Export
              </button>
            </div>
            <p>
              {filtered.length} rows · Income {usd(sum(filtered, true))} ·
              Spending {usd(sum(filtered, false))} · Net{" "}
              {usd(sum(filtered, true) - sum(filtered, false))}
            </p>
            <details>
              <summary>Spending by category and recurring merchants</summary>
              {["category", "merchant"].map((k) => {
                const groups = new Map<string, any[]>();
                filtered
                  .filter((t) => t.amount < 0)
                  .forEach((t) =>
                    groups.set(t[k], [...(groups.get(t[k]) || []), t]),
                  );
                return (
                  <div key={k}>
                    <h4>
                      {k === "category"
                        ? "Categories"
                        : "Merchants in 3+ months"}
                    </h4>
                    {[...groups]
                      .filter(
                        ([n, g]) =>
                          k === "category" ||
                          new Set(g.map((t) => t.date.slice(0, 7))).size >= 3,
                      )
                      .map(([n, g]) => (
                        <p key={n}>
                          {n} · {usd(sum(g, false))}
                        </p>
                      ))}
                  </div>
                );
              })}
            </details>
            {rows(filtered.slice(0, limit), true)}
            {filtered.length > limit && (
              <button onClick={() => more(limit + 50)}>Show more</button>
            )}
          </section>
        )}
        {page === 2 && (
          <div className="grid">
            <section>
              <h2>Preparation checklist</h2>
              <p>
                Mark the records you’ve reviewed. Customize your review with
                flags in Transactions.
              </p>
              {items.map((t, i) => (
                <label key={i} className="row">
                  <input
                    type="checkbox"
                    checked={t.done}
                    onChange={() => update("check", { idx: i, done: !t.done })}
                  />
                  {t.name}
                </label>
              ))}
              <button
                onClick={() => {
                  filter({ flag: true });
                  go(1);
                }}
              >
                Review flagged transactions ({tx.filter((t) => t.flag).length})
              </button>
            </section>
            <div>
              {tax}
              <section>
                <h2>Document vault</h2>
                <p>
                  {docs.length} files for {year}. This checklist tracks your
                  review, not filing eligibility.
                </p>
                <button onClick={() => go(3)}>
                  View documents <ArrowRight size={16} />
                </button>
              </section>
            </div>
          </div>
        )}
        {page === 3 && (
          <section>
            <h2>{demo ? "Demo library" : "Local document vault"}</h2>
            <p>
              {demo
                ? "Synthetic records and selected IRS excerpts. Uploads go to your private workspace."
                : "Stored on this computer. Open an extracted document to verify its text before using it."}
            </p>
            {!docs.length && <p>No documents for {year} yet.</p>}
            {docs.map((d) => (
              <div className="row" key={d.id}>
                <FileText />
                <button className="plain grow" onClick={() => view(d)}>
                  {d.name}
                </button>
                <small>{d.pages.length} page(s)</small>
                {!demo && (
                  <button
                    className="plain"
                    aria-label="Delete document"
                    onClick={() => {
                      if (
                        confirm("Delete this document and its extracted text?")
                      ) {
                        update("delete", { id: d.id });
                        talk([]);
                        results([]);
                      }
                    }}
                  >
                    <Trash2 size={18} />
                  </button>
                )}
                <button
                  className="plain"
                  aria-label="Preview"
                  onClick={() => view(d)}
                >
                  <ChevronRight />
                </button>
              </div>
            ))}
          </section>
        )}
        {page === 4 && (
          <>
            {eligible ? (
              <section className="infra">
                <div className="between">
                  <h2>
                    <Database /> Pinecone
                  </h2>
                  <span
                    className={"pill " + (connection?.connected ? "green" : "")}
                  >
                    {checking
                      ? "Checking…"
                      : connection?.connected
                        ? "Connected"
                        : "Offline"}
                  </span>
                </div>
                {connection?.error && <p role="alert">{connection.error}</p>}
                <small>
                  {connection?.index || "Demo index"} · 384 dimensions · cosine{" "}
                  {connection?.connected &&
                    " · " +
                      connection.total +
                      " vectors · " +
                      connection.ms +
                      " ms connection check"}
                </small>
                <div className="namespaces">
                  {connection?.rows.map((r) => (
                    <div key={r.namespace}>
                      <strong>
                        {r.strategy === "fixed" ? "Fixed" : "Semantic"} ·{" "}
                        {r.actual ?? "—"} / {r.expected} vectors
                      </strong>
                      <small>{r.namespace}</small>
                    </div>
                  ))}
                </div>
                <div className="wrap">
                  <button
                    disabled={checking || busy}
                    className="soft"
                    onClick={() => refresh()}
                  >
                    {connection?.connected
                      ? "Refresh counts"
                      : "Test connection"}
                  </button>
                  {connection?.missing && (
                    <button
                      disabled={checking}
                      onClick={() => {
                        if (
                          confirm(
                            "Create ledgercove-rag on AWS us-east-1? Pinecone usage charges may apply.",
                          )
                        )
                          refresh(false, true);
                      }}
                    >
                      Create index
                    </button>
                  )}
                  <button
                    disabled={checking || busy || !connection?.connected}
                    onClick={() => refresh(true)}
                  >
                    Sync demo vectors
                  </button>
                  <label>
                    Search with{" "}
                    <select
                      aria-label="Search backend"
                      value={settings.cloud ? "pine" : "local"}
                      disabled={busy}
                      onChange={(e) => selectDb(e.target.value === "pine")}
                    >
                      <option value="pine">Pinecone</option>
                      <option value="local">Local vectors</option>
                    </select>
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      defaultChecked={
                        localStorage.getItem("auto-demo") === "yes"
                      }
                      onChange={(e) => {
                        localStorage.setItem(
                          "auto-demo",
                          e.target.checked ? "yes" : "no",
                        );
                        if (e.target.checked) refresh();
                      }}
                    />{" "}
                    Auto-sync on refresh
                  </label>
                </div>
                <small>
                  Only synthetic records and public IRS excerpts sync. Private
                  uploads stay local.
                </small>
              </section>
            ) : (
              <p>
                Local search only. Pinecone is available for the 2025 demo
                household.
              </p>
            )}
            <section>
              <h2>
                <FlaskConical /> Retrieval experiment
              </h2>
              <p>
                Ask Cove for an answer with sources. Use Run search to see
                ranked passages only.
              </p>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  ask(labq, true);
                }}
              >
                <input
                  aria-label="RAG Lab question"
                  maxLength={600}
                  value={labq}
                  onChange={(e) => query(e.target.value)}
                />
                <button disabled={busy || !labq.trim()}>
                  <Sparkles size={16} />
                  Ask Cove
                </button>
              </form>
              {data.remote && demo && (
                <small>Demo questions and evidence may go to OpenRouter.</small>
              )}
              <div className="wrap filters">
                {[
                  ["strategy", "semantic", "fixed"],
                  ["mode", "hybrid", "dense", "keyword"],
                ].map(([key, ...opts]) => (
                  <label key={key}>
                    {key}{" "}
                    <select
                      value={settings[key]}
                      onChange={(e) =>
                        configure({ ...settings, [key]: e.target.value })
                      }
                    >
                      {opts.map((o) => (
                        <option key={o}>{o}</option>
                      ))}
                    </select>
                  </label>
                ))}
                <label>
                  Top K{" "}
                  <select
                    value={settings.k}
                    onChange={(e) =>
                      configure({ ...settings, k: +e.target.value })
                    }
                  >
                    {[1, 3, 5, 10].map((n) => (
                      <option key={n}>{n}</option>
                    ))}
                  </select>
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={settings.rerank}
                    onChange={(e) =>
                      configure({ ...settings, rerank: e.target.checked })
                    }
                  />{" "}
                  Rerank
                </label>
                <button disabled={busy || !labq} onClick={() => run(false)}>
                  Run search
                </button>
                <button
                  disabled={busy || !labq}
                  className="soft"
                  onClick={() => run(true)}
                >
                  Compare all four
                </button>
                {eligible && (
                  <button
                    className="soft"
                    disabled={
                      busy ||
                      !labq ||
                      settings.mode === "keyword" ||
                      !connection?.connected
                    }
                    onClick={() => run(false, true)}
                  >
                    Compare local and Pinecone
                  </button>
                )}
              </div>
              <small>
                BAAI / bge-small-en-v1.5 · 384 dimensions ·{" "}
                {settings.mode === "keyword"
                  ? "Local BM25"
                  : settings.cloud
                    ? "Pinecone selected"
                    : "Local vectors"}
              </small>
            </section>
            <div className="experiments">
              {lab.map((r) => (
                <section key={r.strategy + String(r.rerank) + String(r.cloud)}>
                  <h2>
                    {r.strategy} · {r.rerank ? "reranked" : "baseline"}
                  </h2>
                  <p>
                    {r.provider} · {r.count} chunks · {r.search_ms} ms search ·{" "}
                    {r.ms} ms total {r.warning}
                  </p>
                  {r.hits.map((h, i) => (
                    <details key={h.key}>
                      <summary>
                        #{i + 1} {h.name} · p. {h.page} · {h.score}
                      </summary>
                      <small>
                        Original rank {h.rank} · Dense {h.dense ?? "—"} · BM25{" "}
                        {h.bm25}
                      </small>
                      <pre>{h.text}</pre>
                      <button onClick={() => view(h)}>Open source</button>
                    </details>
                  ))}
                </section>
              ))}
            </div>
          </>
        )}
        <footer>
          <Lock size={14} />
          {demo
            ? "Demo household · Synthetic financial data"
            : "Private workspace · Local storage"}{" "}
          · Preparation aid only
        </footer>
      </main>
      {modal && (
        <div
          className="overlay"
          onClick={(e) => {
            if (e.target === e.currentTarget) show("");
          }}
        >
          <section role="dialog" aria-modal="true">
            <div className="between">
              <h2>{modal === "Preview" ? source.name : modal}</h2>
              <button
                className="plain"
                aria-label="Close"
                onClick={() => show("")}
              >
                <X />
              </button>
            </div>
            {modal === "Ask Cove" ? (
              assistant(true)
            ) : modal === "Preview" ? (
              <>
                {source.url && (
                  <a href={source.url} target="_blank" rel="noreferrer">
                    Official IRS PDF ↗
                  </a>
                )}
                <div className="wrap">
                  {source.pages.map((_, i) => (
                    <button
                      key={i}
                      className={source.page === i + 1 ? "" : "soft"}
                      onClick={() => preview({ ...source, page: i + 1 })}
                    >
                      Page {i + 1}
                    </button>
                  ))}
                </div>
                <pre>{source.pages[source.page - 1]}</pre>
              </>
            ) : (
              <>
                <p>
                  {modal === "Import CSV"
                    ? "UTF-8 CSV with Date, Merchant or Description, and signed Amount. Optional Account, Category and ID. Use negative amounts for spending. Identical rows without unique IDs are skipped."
                    : "PDF, JPG or PNG up to 10 MB and 40 pages. Check the extracted text after upload. Assigned year " +
                      year}
                </p>
                <p>
                  Files are processed in your private workspace on this
                  computer.
                </p>
                <input
                  className="wide"
                  type="file"
                  disabled={busy}
                  accept={
                    modal === "Import CSV" ? ".csv" : ".pdf,.jpg,.jpeg,.png"
                  }
                  onChange={(e) =>
                    e.target.files?.[0] && upload(e.target.files[0])
                  }
                />
              </>
            )}
          </section>
        </div>
      )}
      {(notice || busy) && <aside role="status">{notice || "Working…"}</aside>}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
