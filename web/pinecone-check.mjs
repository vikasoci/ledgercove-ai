import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch();
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1060 },
  });
  page.setDefaultTimeout(25000);
  const results = [];
  page.on("response", async (r) => {
    if (r.url().includes("/api/ask")) {
      const a = await r.json();
      results.push(a.provider);
      console.log(a.provider, a.search_ms, a.hits?.length);
    }
  });
  await page.goto("http://127.0.0.1:8765");
  await page.getByText("How much interest did I earn?").click();
  await page.getByText(/1,450.00 across/).waitFor();
  await page.getByText(/Verified demo fields · Pinecone/).waitFor();
  await page.locator("nav").getByText("RAG Lab").click();
  await page.getByText("Connected", { exact: true }).waitFor();
  await page.getByText("Fixed · 38 / 38 vectors").waitFor();
  await page.getByText("Semantic · 54 / 54 vectors").waitFor();
  await page.getByText("Compare local and Pinecone").click();
  await page.getByText(/Pinecone · 54 chunks/).waitFor();
  assert.deepEqual(results, ["Pinecone", "Local vectors", "Pinecone"]);
  await page.screenshot({ path: "../docs/Pinecone.png", fullPage: true });
  await page.getByText("Compare all four").click();
  await page.getByText("semantic · reranked").waitFor();
  await page.waitForTimeout(400);
  assert.deepEqual(results.slice(3), Array(4).fill("Pinecone"));
  await page.getByLabel("Search backend").selectOption("local");
  await page.reload();
  await page.locator("nav").getByText("RAG Lab").click();
  assert.equal(await page.getByLabel("Search backend").inputValue(), "local");
  await page.getByLabel("Search backend").selectOption("pine");
  console.log("Live checks passed");
} finally {
  await browser.close();
}
