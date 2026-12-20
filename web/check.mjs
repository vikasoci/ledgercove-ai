import { chromium } from "playwright";
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1060 } });
page.on("pageerror", console.error);
page.setDefaultTimeout(60000);
await page.goto("http://127.0.0.1:8765");
await page.getByText("Net cash flow", { exact: true }).waitFor();
await page.waitForTimeout(1300);
await page.screenshot({ path: "../docs/dashboard.png", fullPage: true });
await page.setViewportSize({ width: 390, height: 840 });
await page.waitForTimeout(500);
console.log(
  "mobile width",
  await page.locator("body").evaluate((b) => b.scrollWidth),
);
await page.screenshot({ path: "../.local/mobile.png", fullPage: true });
await page.setViewportSize({ width: 1440, height: 1060 });
await page.getByText("How much interest did I earn?").click();
await page.getByText(/1,450.00 across/).waitFor();
await page
  .getByText(/Bay Bank/)
  .first()
  .click();
await page.getByRole("dialog").waitFor();
await page.getByLabel("Close").click();
for (const name of ["Transactions", "Tax prep", "Documents", "RAG Lab"]) {
  await page.locator("nav").getByText(name).click();
  await page.waitForTimeout(300);
  if (name === "RAG Lab") {
    await page.getByText("Compare all four").click();
    await page.getByText("semantic · reranked").waitFor();
  }
  await page.screenshot({ path: "../docs/" + name.split(" ")[0] + ".png" });
}
await browser.close();
