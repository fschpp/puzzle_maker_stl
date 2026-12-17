// Ver tests/e2e/README.md. Usa rutas relativas al directorio actual (raíz del repo).
import chromium from "@sparticuz/chromium";
import puppeteer from "puppeteer-core";
import http from "http"; import fs from "fs"; import path from "path";
const WEB = process.env.SITE || path.resolve("_site"), PYO = process.env.PYODIDE_DIR || path.resolve("pyodide");
const MIME = { ".html":"text/html", ".js":"text/javascript", ".mjs":"text/javascript", ".css":"text/css", ".wasm":"application/wasm", ".json":"application/json", ".py":"text/plain", ".zip":"application/zip", ".whl":"application/zip" };
const server = http.createServer((req, res) => {
  let u = decodeURIComponent(req.url.split("?")[0]); if (u === "/") u = "/index.html";
  const file = u.startsWith("/pyo/") ? path.join(PYO, u.slice(5)) : path.join(WEB, u);
  fs.readFile(file, (err, buf) => { if (err) { res.writeHead(404); return res.end("nf"); }
    res.writeHead(200, { "content-type": MIME[path.extname(file)] || "application/octet-stream" }); res.end(buf); });
}).listen(8765);
const log = (...a) => console.log(...a);
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
const DL = "/tmp/e2e_dl"; fs.rmSync(DL, { recursive: true, force: true }); fs.mkdirSync(DL, { recursive: true });
const browser = await puppeteer.launch({ args: [...chromium.args, "--no-sandbox"], executablePath: await chromium.executablePath(), headless: "shell" });
const page = await browser.newPage();
await page.setViewport({ width: 1400, height: 900 });
const errors = [];
page.on("pageerror", e => errors.push("pageerror: " + e.message));
page.on("console", m => { if (["error","warning"].includes(m.type())) errors.push(m.type() + ": " + m.text()); });
const cdp = await page.createCDPSession();
await cdp.send("Browser.setDownloadBehavior", { behavior: "allow", downloadPath: DL });
await page.evaluateOnNewDocument(() => localStorage.setItem("pt_lang", "es"));
const t0 = Date.now();
await page.goto("http://localhost:8765/?pyodide=/pyo/", { waitUntil: "load" });
await page.waitForFunction(() => document.querySelector("#boot").classList.contains("hidden") || document.querySelector("#boot").classList.contains("error"), { timeout: 120000 });
log(`arranque: ${((Date.now()-t0)/1000).toFixed(1)}s | boot error: ${await page.$eval("#boot", e => e.classList.contains("error"))}`);
const txt = (sel) => page.$eval(sel, e => e.textContent.trim());
log("título:", await txt("#title"), "| status:", JSON.stringify(await txt("#status")), "| filmInfo:", JSON.stringify(await txt("#sections .small")));
log("secciones:", await page.$$eval("details > summary", s => s.map(x => x.textContent + (x.parentElement.open ? "(abierta)" : ""))));
log("etiquetas num:", await page.$$eval("#sections label.field > span", s => s.slice(0,14).map(x=>x.textContent)));
log("selects printer:", await page.$eval("#sections select", s => s.selectedOptions[0].textContent));

// 1) cargar imagen
await (await page.$("#file")).uploadFile(path.resolve("tests/e2e/test.png"));
await page.waitForFunction(() => /piez|piece|peça/i.test(document.querySelector("#status").textContent), { timeout: 60000 });
await page.waitForFunction(() => !document.querySelector("#sheet").hidden && document.querySelector("#sheet").complete && document.querySelector("#sheet").naturalWidth > 0, { timeout: 30000 });
log("tras cargar imagen -> status:", JSON.stringify(await txt("#status")), "| marco hoja:", await txt("#capSheet"));
log("sheet img natural:", await page.$eval("#sheet", i => `${i.naturalWidth}x${i.naturalHeight}`));
await page.screenshot({ path: "/tmp/e2e_1_es.png" });
await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2 }); await sleep(700); await page.screenshot({ path: "/tmp/e2e_mobile.png" }); await page.setViewport({ width: 1400, height: 900 }); await sleep(500);

// 2) idioma -> inglés y portugués, en vivo
for (const lang of ["en", "pt"]) {
  await page.select("#lang", lang); await sleep(1800);
  log(`[${lang}] título:`, await txt("#title"), "| botón:", await txt("#pick"), "| status:", JSON.stringify(await txt("#status")), "| marco:", await txt("#capSheet"));
}
await page.select("#lang", "es"); await sleep(1500);

// 3) cambiar parámetros (cols/rows) y ver que recalcula
await page.$eval("#n_cols", e => { e.value = 6; e.dispatchEvent(new Event("input", {bubbles:true})); });
await page.$eval("#n_rows", e => { e.value = 4; e.dispatchEvent(new Event("input", {bubbles:true})); });
await sleep(2500);
log("6x4 -> status:", JSON.stringify(await txt("#status")));
// 4) papel que no entra -> error traducido y export deshabilitado
await page.$eval("#n_paper_w", e => { e.value = 260; e.dispatchEvent(new Event("input", {bubbles:true})); });
await sleep(1500);
log("papel 260 -> status:", JSON.stringify(await txt("#status")), "| export disabled:", await page.$eval("#b_export", b => b.disabled));
await page.$eval("#n_paper_w", e => { e.value = 210; e.dispatchEvent(new Event("input", {bubbles:true})); });
await sleep(1500);

// 5) recorte: activar, achicar desde la esquina y mover
await page.click("#c_crop"); await sleep(500);
await page.$eval("#c_free", e => { if (!e.checked) e.click(); });
const box = await (await page.$("#src")).boundingBox();
const v = await page.evaluate(() => ({ ...S.view }));
const before = await page.evaluate(() => JSON.stringify(S.crop));
await page.mouse.move(box.x + v.ox + 3, box.y + v.oy + 3); await page.mouse.down();
await page.mouse.move(box.x + v.ox + 160, box.y + v.oy + 90, { steps: 6 }); await page.mouse.up(); await sleep(300);
const mid = await page.evaluate(() => JSON.stringify(S.crop.map(Math.round)));
const c = await page.evaluate(() => S.crop);
const cx = box.x + v.ox + ((c[0]+c[2])/2)*v.k, cy = box.y + v.oy + ((c[1]+c[3])/2)*v.k;
await page.mouse.move(cx, cy); await page.mouse.down(); await page.mouse.move(cx - 30, cy - 10, { steps: 5 }); await page.mouse.up(); await sleep(2500);
const after = await page.evaluate(() => JSON.stringify(S.crop.map(Math.round)));
log("recorte:", before, "-> esquina:", mid, "-> mover:", after);
log("status con recorte:", JSON.stringify(await txt("#status")));
await page.screenshot({ path: "/tmp/e2e_2_crop.png" });
// "filas para piezas cuadradas"
await page.click("#b_square"); await sleep(2000);
log("filas tras 'cuadradas':", await page.$eval("#n_rows", e => e.value), "| status:", JSON.stringify(await txt("#status")));

// 6) proyecto: guardar y reabrir
await page.$$eval("details", ds => ds.forEach(d => d.open = true));
await page.click("#b_save"); await sleep(800);
const pj = fs.readdirSync(DL).find(f => f.endsWith(".json"));
const proj = JSON.parse(fs.readFileSync(path.join(DL, pj), "utf8"));
log("proyecto guardado:", pj, "| columnas", proj.columnas, "filas", proj.filas, "| recorte", JSON.stringify(proj.recorte?.map(Math.round)), "| claves:", Object.keys(proj).length);
await page.$eval("#n_cols", e => { e.value = 2; e.dispatchEvent(new Event("input", {bubbles:true})); }); await sleep(800);
await (await page.$("input[type=file][multiple]")).uploadFile(path.join(DL, pj)); await sleep(2500);
log("tras reabrir proyecto -> cols:", await page.$eval("#n_cols", e => e.value), "| recorte:", await page.evaluate(() => JSON.stringify(S.crop.map(Math.round))));

// 7) exportar zip
await page.click("#b_export");
await page.waitForFunction(() => /Exportado|Exported|Exportado/.test(document.querySelector("#status").textContent), { timeout: 120000 });
await sleep(1000);
log("status export:", JSON.stringify(await txt("#status")));
log("descargas:", fs.readdirSync(DL).map(f => `${f} ${fs.statSync(path.join(DL,f)).size}B`));
// 8) pieza de prueba
await page.click("#b_test");
await page.waitForFunction(() => /prueba/.test(document.querySelector("#status").textContent) && /Prueba exportada/.test(document.querySelector("#status").textContent), { timeout: 120000 });
await sleep(800);
log("status prueba:", JSON.stringify(await txt("#status")));
log("descargas:", fs.readdirSync(DL));
log("ERRORES de consola:", errors.length ? errors : "ninguno");
await browser.close(); server.close();
