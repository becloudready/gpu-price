// Usage: node render.mjs <spec.json> <out-dir>
// spec = {"slides": [{"file": "x.png", "kind": "bars"|"hbars"|"movers"|"month"|"trend", ...}]}. Each slide becomes a 1080x1350 PNG.
// Exits non-zero on any problem so the caller can keep its fallback images.
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const [specPath, outDir] = process.argv.slice(2);
if (!specPath || !outDir) { console.error("usage: node render.mjs <spec.json> <out-dir>"); process.exit(2); }
const spec = JSON.parse(fs.readFileSync(specPath, "utf8"));

const candidates = [process.env.CHROME_BIN, "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"].filter(Boolean);
const chrome = candidates.find((c) => spawnSync(c, ["--version"], { stdio: "ignore" }).status === 0);
if (!chrome) { console.error("no Chrome or Chromium found (set CHROME_BIN)"); process.exit(3); }
if (!fs.existsSync(path.join(here, "node_modules", "chart.js"))) { console.error("run npm ci in charts/ first"); process.exit(4); }

const template = fs.readFileSync(path.join(here, "slide.html"), "utf8");
fs.mkdirSync(outDir, { recursive: true });
const tmp = fs.mkdtempSync(path.join(here, ".render-"));
try {
  for (const slide of spec.slides) {
    const html = path.join(tmp, "slide.html");
    // Inline the slide as data; escape "<" so it cannot close the script tag.
    const data = JSON.stringify(slide).replace(/</g, "\\u003c");
    fs.writeFileSync(html, template.replace("/*SLIDE*/", "window.SLIDE=" + data + ";").replaceAll("node_modules/", "../node_modules/"));
    const png = path.join(outDir, slide.file);
    const r = spawnSync(chrome, ["--headless=new", "--no-sandbox", "--disable-gpu", "--allow-file-access-from-files", "--hide-scrollbars",
      "--force-device-scale-factor=1", "--window-size=1080,1350", "--virtual-time-budget=5000", "--enable-logging=stderr", "--v=0",
      `--screenshot=${png}`, "file://" + html], { encoding: "utf8", timeout: 90_000 });
    if (r.status !== 0 || (r.stderr || "").includes("SLIDE_ERROR")) {
      console.error(`render failed for ${slide.file}: ${(r.stderr || "").split("\n").filter((l) => l.includes("SLIDE_ERROR")).join("; ") || "chrome exit " + r.status}`);
      process.exit(5);
    }
    if (!fs.existsSync(png) || fs.statSync(png).size < 20_000) { console.error(`render produced no usable image for ${slide.file}`); process.exit(6); }
    console.log("rendered", slide.file);
  }
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
