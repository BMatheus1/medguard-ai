import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { performance } from "node:perf_hooks";

const loadModule = createRequire(import.meta.url);
const { chromium } = loadModule(process.env.PLAYWRIGHT_MODULE || "playwright");

async function main() {
  const key = process.env.MEDGUARD_OPERATOR_KEY;
  assert(key, "Configure MEDGUARD_OPERATOR_KEY.");
  const browser = await chromium.launch({ headless: true, executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE });
  try {
    const page = await browser.newPage();
    await page.goto(process.env.MEDGUARD_UI_URL || "http://127.0.0.1:3000");
    await page.getByLabel("Chave de acesso").fill(key);
    await page.getByRole("button", { name: "Entrar no painel" }).click();
    await page.getByRole("heading", { name: "Linha do tempo integrada" }).waitFor();
    const started = performance.now();
    const panel = page.locator("section").filter({ has: page.getByRole("heading", { name: "Linha do tempo integrada" }) });
    await panel.getByLabel("Modalidade").selectOption("fusion");
    const occurrence = panel.locator("article").filter({ hasText: "Associação multimodal" }).first();
    await occurrence.getByRole("button", { name: "Evidências da associação" }).click();
    await occurrence.getByRole("link", { name: "Abrir origem" }).first().waitFor();
    assert.equal(await occurrence.getByRole("link", { name: "Abrir origem" }).count(), 2);
    console.log("BROWSER_FILTER_AND_EVIDENCE_MS", (performance.now() - started).toFixed(2));
    await occurrence.getByRole("link", { name: "Prontuário" }).click();
    await page.getByRole("heading", { name: "Linha do tempo integrada" }).waitFor();
    await page.getByRole("button", { name: "Reprocessar" }).click();
    await page.getByText("Reprocessamento enfileirado.").waitFor();
    console.log("BROWSER_MONITORING_OK");
  } finally {
    await browser.close();
  }
}
main().catch((error) => { console.error(error.message); process.exitCode = 1; });
