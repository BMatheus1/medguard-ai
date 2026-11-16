import assert from "node:assert/strict";
import { createRequire } from "node:module";

const loadModule = createRequire(import.meta.url);
const { chromium } = loadModule(process.env.PLAYWRIGHT_MODULE || "playwright");

async function main() {
  const { MEDGUARD_OPERATOR_KEY: key, MEDGUARD_TEST_PATIENT: patient, MEDGUARD_VIDEO_CLIP: clip } = process.env;
  assert(key && patient && clip, "Configure o operador, o paciente fictício e o recorte local.");
  const browser = await chromium.launch({
    headless: true,
    executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE,
  });
  try {
    const page = await browser.newPage();
    await page.goto(new URL("/video", process.env.MEDGUARD_UI_URL || "http://127.0.0.1:3000").href);
    await page.getByLabel("Chave de acesso").fill(key);
    await page.getByRole("button", { name: "Entrar no painel" }).click();
    await page.getByLabel("Paciente", { exact: true }).selectOption(patient);
    await page.getByLabel("Exercício").selectOption("lateral_arm_raise");
    await page.getByLabel("Modo de análise").selectOption("unilateral");
    await page.getByLabel("Lado analisado").selectOption("right");
    await page.getByLabel("Arquivo de vídeo").setInputFiles(clip);
    await page.getByRole("button", { name: "Enviar arquivo" }).click();
    await page.getByRole("heading", { name: "Repetições completas detectadas · 1" }).waitFor({ timeout: 45_000 });
    const report = page.locator("section").filter({
      has: page.getByRole("heading", { name: "Relatório técnico" }),
    });
    await report.getByText("100% de amostras válidas").waitFor();
    assert.equal(await report.getByText(/Assimetria|Diferença máxima entre lados/).count(), 0);
    await page.waitForFunction(() => document.querySelector("video")?.readyState >= 2 &&
      document.querySelector('svg[aria-label="Esqueleto estimado"] line'));
    await report.getByRole("button", { name: "Ver repetição" }).click();
    await page.waitForFunction(() => document.querySelector("video")?.currentTime > 0.1);
    console.log("Chromium: upload unilateral, relatório, cobertura, esqueleto e navegação por repetição.");
  } finally {
    await browser.close();
  }
}

main().catch((error) => { console.error(error.message); process.exitCode = 1; });
