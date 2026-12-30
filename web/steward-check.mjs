import { chromium } from "playwright";
import assert from "node:assert/strict";
const b = await chromium.launch();
try {
  const p = await b.newPage({ viewport: { width: 1460, height: 1050 } });
  p.setDefaultTimeout(95000);
  p.on("pageerror", (e) => console.error("UI", e.message));
  let id;
  p.on("response", async (r) => {
    if (r.url().endsWith("/steward/start")) id = (await r.json()).id;
  });
  const btn = (name) => p.getByRole("button", { name, exact: true });
  const shot = async (name) =>
    p.screenshot({ path: "../docs/" + name + ".png" });
  const steward = () => btn("AI Steward").click();
  await p.goto("http://127.0.0.1:8787");
  await steward();
  await p.getByText("Annual review", { exact: true }).first().waitFor();
  await p
    .getByPlaceholder("Check bank interest first")
    .fill("Check bank interest first and investigate discrepancies.");
  await shot("Steward");
  await btn("Start review").click();
  await btn("Approve selected").waitFor();
  console.log("Approval paused", id);
  await p.reload();
  await steward();
  await p.locator(".past").first().click();
  await btn("Approve selected").waitFor();
  await p.getByLabel(/Flag this largest/).uncheck();
  await p
    .getByPlaceholder("Optional reviewer note")
    .fill("Verify Union Bank posting.");
  await shot("Approval");
  await btn("Approve selected").click();
  const link = p.getByText("Download PDF");
  await link.waitFor();
  const [file] = await Promise.all([p.waitForEvent("download"), link.click()]);
  await file.saveAs("../docs/Example-Review.pdf");
  const run = await (
    await p.request.get("http://127.0.0.1:8787/api/steward/run/" + id)
  ).json();
  console.log(
    run.status,
    run.events.map((e) => [e.tool || e.agent, e.provider, e.ms]),
  );
  assert.deepEqual(run.decision.selected, ["interest"]);
  assert.ok(run.applied);
  assert.equal(run.facts.reconcile_financial_records.rows[1].gap, 5000);
  assert.equal(run.facts.search_financial_evidence.provider, "Pinecone");
  assert.ok(run.events.some((e) => e.provider === "Ollama"));
  await btn("Agent Lab").click();
  await shot("Agent-Lab");
  await btn("MCP tools").click();
  await btn("Run").nth(1).click();
  await p.locator("pre").filter({ hasText: "9600000" }).waitFor();
  await shot("MCP");
  await p.setViewportSize({ width: 390, height: 844 });
  await btn("New review").click();
  console.log(
    "Mobile width",
    await p.locator("body").evaluate((e) => e.scrollWidth),
  );
} finally {
  await b.close();
}
