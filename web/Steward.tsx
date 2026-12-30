import { useEffect, useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  Download,
  FileSearch,
  Landmark,
  ListChecks,
  Play,
  ShieldCheck,
  Sparkles,
  Wallet,
} from "lucide-react";
import "./steward.css";

const icons = [ClipboardCheck, Landmark, FileSearch, Wallet];
const summaries = [
  "Inspect forms, match interest and check open items.",
  "Compare 1099-INT forms with bank postings.",
  "Review expected forms and checklist gaps.",
  "Find the largest debit and propose a flag.",
];
const states = {
  running: "Reviewing",
  waiting: "Approval needed",
  applying: "Saving decision",
  complete: "Complete",
  interrupted: "Interrupted",
};
const money = (n: number | null) =>
  n === null
    ? "Unknown"
    : (n / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
async function request(path = "", body?: object) {
  const r = await fetch("/api/steward" + path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json", "X-Ledger": "1" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const v = await r.json();
  if (!r.ok)
    throw Error(
      typeof v.detail === "string" ? v.detail : "Check the selected actions.",
    );
  return v;
}

export default function Steward({ cloud, refresh, view }) {
  const [info, setInfo] = useState<any>(),
    [id, select] = useState(""),
    [run, setRun] = useState<any>(),
    [tab, open] = useState("New review"),
    [scope, pick] = useState("Annual review"),
    [prompt, type] = useState(""),
    [mode, choose] = useState(localStorage.getItem("review-mode") || "Ollama"),
    [busy, work] = useState(false),
    [error, fail] = useState(""),
    [output, show] = useState<any>(),
    [selected, check] = useState<string[]>([]),
    [note, comment] = useState("");
  const path = "/run/" + id;
  function history() {
    return request()
      .then(setInfo)
      .catch((e) => fail(e.message));
  }
  useEffect(() => {
    history();
  }, []);
  function follow(next) {
    select(next);
    setRun(null);
    open("Activity");
    comment("");
    check([]);
    fail("");
  }
  useEffect(() => {
    if (!id) return;
    let stopped = false,
      timer: number;
    async function poll() {
      try {
        const r = await request(path);
        if (stopped) return;
        setRun(r);
        if (["running", "applying"].includes(r.status))
          timer = window.setTimeout(poll, 600);
        else {
          history();
          if (r.status === "complete") refresh();
          if (r.status === "waiting") check(r.proposals.map((p) => p.key));
        }
      } catch (e: any) {
        if (!stopped) fail(e.message);
      }
    }
    poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [id, run?.status === "submitting"]);
  async function act(fn) {
    work(true);
    fail("");
    try {
      await fn();
    } catch (e: any) {
      fail(e.message);
    } finally {
      work(false);
    }
  }
  function submit(action: string) {
    act(async () => {
      await request(
        path + (action === "resume" ? "/resume" : "/decision"),
        action === "resume"
          ? {}
          : { action, selected: action === "approve" ? selected : [], note },
      );
      setRun({ ...run, status: "submitting" });
    });
  }
  const list = info?.runs || [];
  const events = run?.events || [];
  const rec = run?.facts?.reconcile_financial_records;
  const search = run?.facts?.search_financial_evidence;
  const forms = run?.facts?.list_financial_documents?.forms || [];
  const live =
    run && ["running", "applying", "submitting"].includes(run.status);
  const reviewList = (runs) => (
    <>
      {runs.length === 0 && <p>No reviews here yet.</p>}
      {runs.map((r) => (
        <button key={r.id} className="past" onClick={() => follow(r.id)}>
          <span className="grow">
            {r.scope}
            <small>
              {r.created} UTC · {r.id.slice(0, 8)}
            </small>
          </span>
          <small>{states[r.status]}</small>
          <ArrowRight size={15} />
        </button>
      ))}
    </>
  );
  return (
    <div className="steward">
      <div className="wrap subnav">
        {[
          "New review",
          "Activity",
          "Approvals",
          "Reports",
          "Agent Lab",
          "MCP tools",
        ].map((t) => (
          <button
            key={t}
            className={tab === t ? "" : "plain"}
            onClick={() => {
              open(t);
              history();
              fail("");
            }}
          >
            {t}
            {t === "Approvals"
              ? " (" + list.filter((r) => r.status === "waiting").length + ")"
              : ""}
          </button>
        ))}
      </div>
      {error && (
        <p role="alert" className="warning">
          {error}
        </p>
      )}
      {tab === "New review" && (
        <div className="grid">
          <section>
            <h2>
              <Sparkles /> Plan a review
            </h2>
            <p>
              Pick a task for the 2025 demo household. You decide which changes
              to apply.
            </p>
            <div className="choices">
              {info?.scopes.map((s, i) => {
                const Icon = icons[i];
                return (
                  <button
                    key={s}
                    aria-pressed={scope === s}
                    className={scope === s ? "selected" : ""}
                    onClick={() => pick(s)}
                  >
                    <Icon size={23} />
                    <strong>{s}</strong>
                    <small>{summaries[i]}</small>
                  </button>
                );
              })}
            </div>
            <label>
              Review focus{" "}
              <small>
                Optional instructions for prioritizing checks within this scope.
              </small>
              <input
                value={prompt}
                maxLength={300}
                onChange={(e) => type(e.target.value)}
                placeholder="Check bank interest first"
                className="wide"
              />
            </label>
            <div className="wrap">
              <select
                aria-label="Review model"
                value={mode}
                onChange={(e) => {
                  choose(e.target.value);
                  localStorage.setItem("review-mode", e.target.value);
                }}
              >
                <option value="Ollama">Ollama · {info?.model}</option>
                <option value="Rules">Rules only</option>
                {info?.nebius && <option>Nebius</option>}
              </select>
              <button
                disabled={busy || !info}
                onClick={() =>
                  act(async () => {
                    const r = await request("/start", {
                      scope,
                      prompt,
                      mode,
                      cloud,
                    });
                    follow(r.id);
                    history();
                  })
                }
              >
                <Play size={17} />
                Start review
              </button>
            </div>
            <small>
              {cloud ? "Pinecone" : "Local vectors"} for evidence ·{" "}
              {mode === "Nebius"
                ? "Focus sent to Nebius. Use sample data only."
                : "Local planning"}{" "}
              ·{" "}
              {info?.trace
                ? "Demo trace summaries enabled"
                : "Local activity log"}
            </small>
          </section>
          <div>
            <section className="coveCard">
              <h2>Review history</h2>
              <p>Pick up where you left off.</p>
            </section>
            <section>{reviewList(list.slice(0, 5))}</section>
          </div>
        </div>
      )}
      {tab === "Approvals" && (
        <section>
          <h2>Approval center</h2>
          <p>
            Open a paused review to edit the proposed changes or reject them.
          </p>
          {reviewList(list.filter((r) => r.status === "waiting"))}
        </section>
      )}
      {tab === "Reports" && (
        <section>
          <h2>Completed reviews</h2>
          {reviewList(list.filter((r) => r.status === "complete"))}
        </section>
      )}
      {tab === "MCP tools" && (
        <div className="grid">
          <section>
            <h2>MCP tool explorer</h2>
            <p>
              Run a read-only tool over the demo via local stdio. Record changes
              require a saved human decision.
            </p>
            {info?.tools.map((n, i) => (
              <div className="row" key={n}>
                <strong className="grow">{n}</strong>
                {i < 5 ? (
                  <button
                    className="soft"
                    disabled={busy}
                    onClick={() =>
                      act(async () =>
                        show({
                          name: n,
                          value: await request(
                            "/tool/" + n + "?cloud=" + cloud,
                            {},
                          ),
                        }),
                      )
                    }
                  >
                    Run
                  </button>
                ) : (
                  <button onClick={() => open("Approvals")}>Approvals</button>
                )}
              </div>
            ))}
          </section>
          <section>
            <h2>Tool response</h2>
            {busy ? (
              <p>Calling MCP…</p>
            ) : output ? (
              <>
                <p>{output.name}</p>
                <pre>{JSON.stringify(output.value, null, 2)}</pre>
              </>
            ) : (
              <p>Select a read tool to inspect its result.</p>
            )}
          </section>
        </div>
      )}
      {(tab === "Activity" || tab === "Agent Lab") &&
        (!run ? (
          <section>
            <h2>Review history</h2>
            {reviewList(list)}
          </section>
        ) : (
          <>
            <div className="grid">
              <section>
                <div className="between">
                  <h2>{run.scope}</h2>
                  <span className="soft status">
                    {states[run.status] || "Updating…"}
                  </span>
                </div>
                <small>
                  {id.slice(0, 8)} · {run.mode} · {run.created} UTC
                </small>
                {run.prompt && <p>Focus · {run.prompt}</p>}
                {live && (
                  <>
                    <progress
                      aria-label="Review progress"
                      max={Math.max(
                        1,
                        Object.keys(run.facts).length +
                          run.plan.filter((k) => !run.facts[k]).length +
                          1,
                      )}
                      value={Object.keys(run.facts).length}
                    />
                    <p aria-live="polite">
                      {events.at(-1)?.action || "Connecting to the MCP server…"}
                    </p>
                  </>
                )}
                {run.status === "interrupted" && (
                  <>
                    <p>
                      Review interrupted. Check the tool connection and resume
                      from the last checkpoint. If the source records changed,
                      start a new review.
                    </p>
                    <button disabled={busy} onClick={() => submit("resume")}>
                      Resume review
                    </button>
                  </>
                )}
                {events.some(
                  (e) => e.offline || e.provider === "Policy fallback",
                ) && (
                  <p className="warning">
                    Model selection was unavailable for one or more checks. The
                    rules fallback is shown in the activity log.
                  </p>
                )}
                {tab === "Agent Lab" && (
                  <div className="wrap">
                    {[
                      ["Tool events", events.filter((e) => e.tool).length],
                      [
                        "Model tokens",
                        events.reduce((v, e) => v + (e.tokens || 0), 0),
                      ],
                      [
                        "Step time",
                        (events.reduce((v, e) => v + e.ms, 0) / 1000).toFixed(
                          1,
                        ) + "s",
                      ],
                    ].map(([label, v]) => (
                      <div className="metric" key={label}>
                        <small>{label}</small>
                        <h2>{v}</h2>
                      </div>
                    ))}
                  </div>
                )}
                {rec && (
                  <>
                    <h3>Interest reconciliation</h3>
                    <small>
                      1099-INT vs. separate synthetic posting register
                    </small>
                    <table>
                      <thead>
                        <tr>
                          <th>Payer</th>
                          <th>Statement</th>
                          <th>Posted</th>
                          <th>Gap</th>
                        </tr>
                      </thead>
                      <tbody>
                        {rec.rows.map((r) => (
                          <tr key={r.bank}>
                            <td>{r.bank}</td>
                            <td>{money(r.statement)}</td>
                            <td>{money(r.posted)}</td>
                            <td>
                              <strong>{money(r.gap)}</strong>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </>
                )}
                {run.findings?.map((t, i) => (
                  <p key={i}>{t}</p>
                ))}
                {search && (
                  <small>
                    Evidence search · {search.provider} {search.warning}
                  </small>
                )}
                {forms.length > 0 && (
                  <details>
                    <summary>Inspect {forms.length} source statements</summary>
                    <div className="wrap">
                      {forms.map((s) => (
                        <button
                          key={s.id}
                          className="chip"
                          onClick={() => view(s)}
                        >
                          {s.name} · {money(s.cents)}
                        </button>
                      ))}
                    </div>
                  </details>
                )}
                {run.status === "complete" && (
                  <>
                    <h3>Financial review report</h3>
                    <p>
                      {run.applied
                        ? "Selected changes saved."
                        : "No changes applied."}{" "}
                      {run.decision?.note}
                    </p>
                    {run.proposals.map((a) => (
                      <small key={a.key}>
                        {run.applied && run.decision.selected.includes(a.key)
                          ? "Applied"
                          : "Skipped"}{" "}
                        · {a.label}
                      </small>
                    ))}
                    <div className="wrap">
                      {["pdf", "csv"].map((k) => (
                        <a
                          key={k}
                          className="soft file"
                          href={"/api/steward" + path + "/report?kind=" + k}
                        >
                          <Download size={16} /> Download {k.toUpperCase()}
                        </a>
                      ))}
                    </div>
                  </>
                )}
              </section>
              <div>
                {run.status === "waiting" && (
                  <section>
                    <h2>
                      <ShieldCheck /> Approval center
                    </h2>
                    <p>
                      Uncheck changes to exclude them. Nothing is applied until
                      you approve.
                    </p>
                    {run.proposals.map((a) => (
                      <label className="row" key={a.key}>
                        <input
                          type="checkbox"
                          checked={selected.includes(a.key)}
                          onChange={(e) =>
                            check(
                              e.target.checked
                                ? [...selected, a.key]
                                : selected.filter((x) => x !== a.key),
                            )
                          }
                        />
                        {a.label}
                      </label>
                    ))}
                    <input
                      className="wide"
                      value={note}
                      maxLength={240}
                      placeholder="Optional reviewer note"
                      onChange={(e) => comment(e.target.value)}
                    />
                    <div className="wrap">
                      <button
                        disabled={busy || !selected.length}
                        onClick={() => submit("approve")}
                      >
                        Approve selected
                      </button>
                      <button
                        className="soft"
                        disabled={busy}
                        onClick={() => submit("reject")}
                      >
                        Reject all
                      </button>
                    </div>
                  </section>
                )}
                <section>
                  <h2>
                    <ListChecks /> Activity log
                  </h2>
                  {[...events].reverse().map((e, i) => (
                    <div key={i} className="row">
                      <CheckCircle2 size={17} />
                      <div className="grow">
                        <strong>{e.agent}</strong>
                        <small>{e.action}</small>
                        <small>
                          {e.tool || e.provider}{" "}
                          {e.ms > 0 && " · " + e.ms + " ms"}{" "}
                          {e.tokens > 0 && " · " + e.tokens + " tokens"}
                        </small>
                      </div>
                    </div>
                  ))}
                </section>
              </div>
            </div>
            <section>
              <h2>Other reviews</h2>
              {reviewList(list.filter((r) => r.id !== id))}
            </section>
          </>
        ))}
    </div>
  );
}
