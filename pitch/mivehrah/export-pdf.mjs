import { spawn } from "node:child_process";
import { mkdir, copyFile, access } from "node:fs/promises";
import { constants } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const htmlPath = path.join(__dirname, "index.html");
const outDir = path.join(__dirname, "dist");
const pdfPath = path.join(outDir, "MivehRah-Pitch-Deck-Roadmap.pdf");
const artifactsDir = "/opt/cursor/artifacts";
const artifactPdf = path.join(artifactsDir, "MivehRah-Pitch-Deck-Roadmap.pdf");

await mkdir(outDir, { recursive: true });
await mkdir(artifactsDir, { recursive: true });

const fileUrl = pathToFileURL(htmlPath).href;

async function tryPuppeteer() {
  try {
    const puppeteer = await import("puppeteer-core");
    const browser = await puppeteer.default.launch({
      headless: true,
      executablePath: "/usr/local/bin/google-chrome",
      args: ["--no-sandbox", "--disable-setuid-sandbox", "--font-render-hinting=none"],
    });
    const page = await browser.newPage();
    await page.setViewport({ width: 1280, height: 720, deviceScaleFactor: 2 });
    await page.goto(fileUrl, { waitUntil: "networkidle0", timeout: 120000 });
    await page.evaluate(() => document.fonts.ready);
    await page.evaluate(() => {
      document.body.classList.remove("screen-mode");
      const slides = Array.from(document.querySelectorAll(".slide"));
      slides.forEach((s) => s.classList.add("active"));
      if (typeof window.ensureChart === "function") window.ensureChart();
    });
    await new Promise((r) => setTimeout(r, 1800));
    await page.emulateMediaType("print");
    await page.pdf({
      path: pdfPath,
      width: "1280px",
      height: "720px",
      printBackground: true,
      preferCSSPageSize: true,
      margin: { top: 0, right: 0, bottom: 0, left: 0 },
    });
    await browser.close();
    return true;
  } catch (err) {
    console.error("Puppeteer path failed:", err);
    return false;
  }
}

function runChromePrint() {
  return new Promise((resolve, reject) => {
    const args = [
      "--headless=new",
      "--disable-gpu",
      "--no-sandbox",
      "--disable-setuid-sandbox",
      "--no-pdf-header-footer",
      `--print-to-pdf=${pdfPath}`,
      fileUrl,
    ];
    const child = spawn("/usr/local/bin/google-chrome", args, { stdio: "inherit" });
    child.on("exit", (code) => {
      if (code === 0) resolve(true);
      else reject(new Error(`chrome exited ${code}`));
    });
  });
}

let ok = await tryPuppeteer();
if (!ok) {
  console.log("Falling back to chrome --print-to-pdf");
  await runChromePrint();
}

const repoPdf = path.join(__dirname, "MivehRah-Pitch-Deck-Roadmap.pdf");
await access(pdfPath, constants.R_OK);
await copyFile(pdfPath, artifactPdf);
await copyFile(pdfPath, repoPdf);
console.log(JSON.stringify({ pdfPath, artifactPdf, repoPdf }, null, 2));
