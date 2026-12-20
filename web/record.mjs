import { chromium } from "playwright";
import { rename } from "node:fs/promises";
const browser = await chromium.launch();
const size = { width: 1440, height: 1000 };
const page = await browser.newPage({
  viewport: size,
  recordVideo: { dir: "../.local", size },
});
page.setDefaultTimeout(30000);
const pause = (ms) => page.waitForTimeout(ms);
const nav = (name) => page.locator("nav").getByText(name).click();
async function caption(t) {
  await page.evaluate((text) => {
    let el = document.querySelector("#caption");
    if (!el) {
      el = document.createElement("div");
      el.id = "caption";
      el.style =
        "position:fixed;bottom:14px;left:50%;transform:translateX(-50%);width:max-content;max-width:94%;background:#073d40;color:white;font:500 22px DM Sans;padding:14px 24px;border-radius:14px;z-index:50;pointer-events:none;text-align:center;box-shadow:0 2px 12px #0002";
      document.body.append(el);
    }
    el.textContent = text;
  }, t);
  await pause(4700);
}
try {
  await page.goto("http://127.0.0.1:8765");
  await page.getByText("Net cash flow", { exact: true }).waitFor();
  await caption(
    "LedgerCove  /  Financial overview     •     I used Codex to turn a dashboard concept into a React and Python app.",
  );
  await page.mouse.move(540, 530);
  await caption(
    "1,512 simulated transactions feed the chart. Income less spending leaves $24,600 for 2025.",
  );
  await nav("Transactions");
  await page.getByPlaceholder("Search merchants").fill("Green Market");
  await caption(
    "Review spending by merchant, account or category. The totals update as you filter.",
  );
  await page.getByText("Import CSV").click();
  await caption(
    "CSV imports go to a separate local workspace. Tests catch malformed rows and repeat imports.",
  );
  await page.getByLabel("Close").click();
  await nav("Tax prep");
  await caption(
    "The household has reviewed six items. Two remain open for follow-up.",
  );
  await nav("Documents");
  await caption(
    "Document search  /  Ten example statements and four IRS excerpts form the retrieval library.",
  );
  await page.getByText("Ask Cove", { exact: true }).first().click();
  await page.getByText("How much interest did I earn?").click();
  await page.getByText(/1,450.00 across/).waitFor();
  await caption(
    "LangGraph routes this question to document search. Code sums both matching interest records.",
  );
  await page
    .getByRole("dialog")
    .getByText(/Bay Bank/)
    .first()
    .click();
  await caption("Open a citation to check the source page and amount.");
  await page.getByLabel("Close").click();
  await nav("RAG Lab");
  await page.getByText("Compare all four").click();
  await page.getByText("semantic · reranked").waitFor();
  await caption(
    "RAG Lab combines keyword and vector search. Compare two splitters with reranking on and off.",
  );
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await page
    .locator(".experiments section")
    .last()
    .locator("summary")
    .first()
    .click();
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await caption(
    "Expand a result to inspect its original rank, scores and supporting passage.",
  );
  await caption(
    "We used Codex to investigate missed deposit queries and added form names to bank-interest searches.",
  );
  await caption(
    "Semantic retrieval with reranking reached 100% recall at five on 25 development queries. Independent evaluation comes next.",
  );
} finally {
  const video = page.video();
  await page.close();
  await rename(await video.path(), "../.local/demo.webm");
  await browser.close();
}
