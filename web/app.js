/* Interfaz web de "Rompecabezas transfer". Todo el cálculo lo hace el motor Python (puzzle_core.py)
   corriendo en Pyodide dentro de worker.js; acá solo hay interfaz, imagen y recorte. */
"use strict";
const MAX_SIDE = 4096;          // lado mayor máximo de la imagen que se manda al motor (memoria del navegador)
const THUMB_SIDE = 1400;        // miniatura para dibujar el recorte con fluidez
const $ = (s, root = document) => root.querySelector(s);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };

// Textos de arranque (antes de que el motor entregue el diccionario completo)
const BOOT = {
  es: { web_loading: "Cargando el motor de Python… (la primera vez tarda unos segundos)", web_stage_python: "Descargando Python…",
        web_stage_pkgs: "Instalando numpy, Pillow y shapely…", web_stage_engine: "Iniciando el motor…", web_err_engine: "No se pudo iniciar el motor: {e}" },
  en: { web_loading: "Loading the Python engine… (the first time takes a few seconds)", web_stage_python: "Downloading Python…",
        web_stage_pkgs: "Installing numpy, Pillow and shapely…", web_stage_engine: "Starting the engine…", web_err_engine: "Could not start the engine: {e}" },
  pt: { web_loading: "Carregando o motor Python… (na primeira vez leva alguns segundos)", web_stage_python: "Baixando o Python…",
        web_stage_pkgs: "Instalando numpy, Pillow e shapely…", web_stage_engine: "Iniciando o motor…", web_err_engine: "Não foi possível iniciar o motor: {e}" },
};

let meta = null, LANG = "es";
const S = { img: null, thumb: null, scale: 1, name: "", crop: null, k: 1, nSheets: 0, drag: null, view: null,
            pendingCrop: null, sheetUrl: null, busy: false };
const ctl = {};                   // id -> elemento de entrada
const i18n = [];                  // [elemento, clave, propiedad]

/* ------------------------------------------------------------------ idioma */
function detectLang() {
  const saved = localStorage.getItem("pt_lang");
  if (saved) return saved;
  const l = (navigator.language || "es").slice(0, 2).toLowerCase();
  return ["es", "en", "pt"].includes(l) ? l : "es";
}
function t(key, vars) {
  let s;
  if (meta) { const row = meta.tr[key]; s = row ? row[meta.langs.findIndex(([c]) => c === LANG)] : key; }
  else s = (BOOT[LANG] || BOOT.es)[key] || key;
  return vars ? s.replace(/\{(\w+)(?::[^}]*)?\}/g, (_, k) => (vars[k] ?? "")) : s;
}
const reg = (e, key, prop = "textContent") => { i18n.push([e, key, prop]); return e; };
function paperName(n) { return meta.paper_keys[n] ? t(meta.paper_keys[n]) : n; }

/* ------------------------------------------------------------------ comunicación con el worker */
const params = new URLSearchParams(location.search);
const BUILD = (document.querySelector('meta[name="build"]') || {}).content || "";
if (BUILD && BUILD !== "dev") params.set("v", BUILD);          // saltar cachés al publicar una versión nueva
const worker = new Worker("worker.js" + (params.toString() ? "?" + params : ""), { type: "module" });
let nextId = 1; const pending = new Map();
worker.onmessage = (e) => {
  const m = e.data;
  if (m.type === "stage") { $("#bootMsg").textContent = t(m.stage); return; }
  if (m.type === "progress") { const p = pending.get(m.id); if (p && p.onProgress) p.onProgress(m.frac, m.text); return; }
  const p = pending.get(m.id);
  if (!p) return;
  pending.delete(m.id);
  m.error ? p.rej(new Error(m.error)) : p.res(m);
};
worker.onerror = (e) => bootError(e.message || "worker");
function call(type, payload = {}, transfer = [], onProgress = null) {
  return new Promise((res, rej) => {
    const id = nextId++;
    pending.set(id, { res, rej, onProgress });
    worker.postMessage({ id, type, ...payload }, transfer);
  });
}
function bootError(msg) {
  $("#boot").classList.add("error");
  $("#boot").classList.remove("hidden");
  $("#bootMsg").textContent = t("web_err_engine", { e: msg });
}

/* ------------------------------------------------------------------ construcción del panel */
const SPINS = [   // id, mínimo, máximo, paso, valor inicial
  ["bed_w", 60, 1000, 0.1, 256], ["bed_d", 60, 1000, 0.1, 256], ["paper_w", 50, 1000, 0.1, 210], ["paper_h", 50, 1000, 0.1, 297],
  ["cols", 1, 10, 1, 4], ["rows", 1, 10, 1, 4], ["side", 18, 90, 1, 30], ["thick", 1, 6, 1, 2], ["seed", 1, 999, 1, null],
  ["clear", 0, 0.6, 0.01, null], ["bright", 20, 250, 5, 100], ["contrast", 20, 300, 5, 100], ["sat", 0, 300, 5, 100],
];
const SPIN = Object.fromEntries(SPINS.map(([id, ...r]) => [id, r]));

function numField(box, id) {
  const [min, max, step, val] = SPIN[id];
  const inp = el("input", { type: "number", id: "n_" + id, min, max, step, value: val ?? "" });
  ctl[id] = inp;
  box.append(el("label", { className: "field" }, reg(el("span"), "sp_" + id), inp));
  return inp;
}
function checkField(box, id, key, { checked = false, disabled = false, tip = null } = {}) {
  const inp = el("input", { type: "checkbox", id: "c_" + id, checked, disabled });
  ctl[id] = inp;
  const label = el("label", { className: "check" }, inp, reg(el("span"), key));
  if (tip) reg(label, tip, "title");
  box.append(label);
}
function buttonField(box, id, key, { disabled = false, tip = null } = {}) {
  const b = el("button", { type: "button", id: "b_" + id, disabled });
  reg(b, key);
  if (tip) reg(b, tip, "title");
  ctl[id] = b;
  box.append(b);
  return b;
}
function section(key, open) {
  const body = el("div", { className: "body" });
  const sum = reg(el("summary"), key);
  $("#sections").append(el("details", { open }, sum, body));
  return body;
}

function buildUI() {
  reg($("#title"), "win_title");
  reg($("#pick"), "web_choose");
  reg($("#capSrc"), "frame_src");
  reg($("#privacy"), "web_privacy");
  reg($("#sheetPh"), "ph_sheet");
  document.title = t("win_title");

  const langSel = $("#lang");
  for (const [code, name] of meta.langs) langSel.append(el("option", { value: code, textContent: name }));
  langSel.value = LANG;

  let b = section("sec_printer", false);
  b.append(el("label", { className: "field" }, reg(el("span"), "lbl_printer"), ctl.printer = el("select")));
  numField(b, "bed_w"); numField(b, "bed_d");
  b.append(el("label", { className: "field" }, reg(el("span"), "lbl_paper"), ctl.paper = el("select")));
  numField(b, "paper_w"); numField(b, "paper_h");
  buttonField(b, "swap", "btn_swap");
  b.append(ctl.filmInfo = el("div", { className: "small" }));

  b = section("sec_puzzle", true);
  buttonField(b, "square", "btn_square", { disabled: true });
  for (const id of ["cols", "rows", "side", "thick", "seed"]) numField(b, id);
  buttonField(b, "shuffle", "btn_shuffle");
  checkField(b, "straight", "chk_straight");
  checkField(b, "crop", "chk_crop");
  checkField(b, "free", "chk_free", { checked: true, disabled: true });

  b = section("sec_clear", false);
  numField(b, "clear"); reg(ctl.clear.parentElement, "tip_clear", "title");
  buttonField(b, "test", "btn_test", { disabled: true, tip: "tip_test" });

  b = section("sec_image", false);
  for (const id of ["bright", "contrast", "sat"]) numField(b, id);
  checkField(b, "bw", "chk_bw");

  b = section("sec_output", true);
  checkField(b, "number", "chk_num", { tip: "tip_num" });
  checkField(b, "frame", "chk_frame", { checked: true });
  checkField(b, "tray", "chk_tray", { checked: true });
  checkField(b, "only", "chk_only", { tip: "tip_only" });
  ctl.sheet = el("input", { type: "number", id: "n_sheet", min: 1, max: 1, step: 1, value: 1, disabled: true });
  b.append(el("label", { className: "field" }, reg(el("span"), "lbl_sheet"), ctl.sheet));
  buttonField(b, "export", "web_export", { disabled: true }).classList.add("primary");

  b = section("sec_project", false);
  buttonField(b, "save", "btn_save", { disabled: true });
  buttonField(b, "open", "btn_open");
  ctl.projFile = el("input", { type: "file", accept: ".json,application/json,image/*", multiple: true, hidden: true });
  b.append(ctl.projFile);

  ctl.seed.value = ctl.seed.value || String(1 + Math.floor(Math.random() * 999));
  ctl.clear.value = meta.clear;
  fillPresets();
  applyLang();
  wire();
  $("#controls").disabled = false;
  $("#boot").classList.add("hidden");
}

function fillPresets() {
  for (const [sel, list, tr] of [[ctl.printer, meta.printers, (n) => n], [ctl.paper, meta.papers, paperName]]) {
    const idx = sel.selectedIndex;
    sel.replaceChildren(...list.map(([name], i) => el("option", { value: i, textContent: tr(name) })),
                        el("option", { value: list.length, textContent: t("custom") }));
    sel.selectedIndex = idx < 0 ? 0 : idx;
  }
  syncPresets();
}
function syncPresets() {
  for (const [sel, list, a, b] of [[ctl.printer, meta.printers, "bed_w", "bed_d"], [ctl.paper, meta.papers, "paper_w", "paper_h"]]) {
    const w = +ctl[a].value, d = +ctl[b].value;
    const k = list.findIndex(([, pw, pd]) => Math.abs(pw - w) < 0.05 && Math.abs(pd - d) < 0.05);
    sel.selectedIndex = k < 0 ? list.length : k;
  }
}
function applyLang() {
  document.documentElement.lang = LANG;
  document.title = t("win_title");
  for (const [e, key, prop] of i18n) e[prop] = t(key);
  fillPresets();
  if (!S.img) setStatus(t("pick_image"));
  drawSrc(); updateSheetCaption();
}

/* ------------------------------------------------------------------ parámetros */
function numVal(id) {
  const [min, max, , def] = SPIN[id];
  let v = parseFloat(ctl[id].value);
  if (!isFinite(v)) v = def ?? min;
  return Math.min(max, Math.max(min, v));
}
const cropOn = () => ctl.crop.checked;
const cropFree = () => ctl.free.checked;
function readParams() {
  const p = {};
  for (const [id] of SPINS) p[id] = numVal(id);
  Object.assign(p, { straight: ctl.straight.checked, bw: ctl.bw.checked, number: ctl.number.checked,
                     frame: ctl.frame.checked, tray: ctl.tray.checked });
  p.crop = S.img && cropOn() ? cropRect() : null;
  return p;
}

/* ------------------------------------------------------------------ actualización (cálculo + vista previa) */
let debounce = null, running = false, wantFull = false, wantPreview = false;
function scheduleUpdate(delay = 300) { wantFull = true; clearTimeout(debounce); debounce = setTimeout(runLoop, delay); }
function schedulePreview() { wantPreview = true; clearTimeout(debounce); debounce = setTimeout(runLoop, 80); }
async function runLoop() {
  clearTimeout(debounce);
  if (running) return;                                // al terminar vuelve a mirar los pedidos pendientes
  running = true;
  try {
    while (wantFull || wantPreview) {
      const full = wantFull; wantFull = wantPreview = false;
      $("#working").hidden = false; $("#working").textContent = t("web_working");
      try {
        const k = Math.max(1, Math.min(+ctl.sheet.value || 1, S.nSheets || 1));
        const r = full
          ? await call("update", { params: JSON.stringify(readParams()), k, number: ctl.number.checked })
          : await call("preview", { k, number: ctl.number.checked });
        applyResult(r, full);
      } catch (e) { setStatus(t("err_prefix", { e: e.message }), true); }
    }
  } finally { running = false; $("#working").hidden = true; }
}
async function flushUpdates() {              // antes de exportar: aplicar cambios pendientes y esperar
  if (wantFull || wantPreview) { clearTimeout(debounce); runLoop(); }
  while (running || wantFull || wantPreview) await new Promise((r) => setTimeout(r, 30));
}

function applyResult(r, full) {
  if (full) {
    S.nSheets = r.n_sheets || 0;
    ctl.filmInfo.textContent = r.film_info || "";
    setStatus(r.status || "", !S.nSheets && !!S.img);
    ctl.sheet.max = Math.max(1, S.nSheets);
    ctl.sheet.disabled = S.nSheets <= 1;
    ctl.export.disabled = ctl.test.disabled = !S.nSheets;
  }
  if (r.png) {
    S.k = r.k; ctl.sheet.value = r.k; S.sheetLabel = r.label;
    const img = $("#sheet");
    if (S.sheetUrl) URL.revokeObjectURL(S.sheetUrl);
    S.sheetUrl = URL.createObjectURL(new Blob([r.png], { type: "image/png" }));
    img.src = S.sheetUrl; img.hidden = false; $("#sheetPh").hidden = true;
  } else if (full) {
    S.sheetLabel = null; $("#sheet").hidden = true; $("#sheetPh").hidden = false;
  }
  updateSheetCaption();
}
function updateSheetCaption() { $("#capSheet").textContent = S.sheetLabel || t("frame_sheet"); }
function setStatus(msg, err = false) { const s = $("#status"); s.textContent = msg; s.classList.toggle("err", err); }

/* ------------------------------------------------------------------ imagen */
async function loadImageFile(file, cropOrig = null) {
  const url = URL.createObjectURL(file);
  const img = new Image();
  try {
    img.src = url;
    await img.decode();
    const nw = img.naturalWidth, nh = img.naturalHeight;
    const s = Math.min(1, MAX_SIDE / Math.max(nw, nh));
    const w = Math.round(nw * s), h = Math.round(nh * s);
    const cv = el("canvas", { width: w, height: h });
    const ctx = cv.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(img, 0, 0, w, h);
    const data = ctx.getImageData(0, 0, w, h);
    const ts = Math.min(1, THUMB_SIDE / Math.max(w, h));
    const th = el("canvas", { width: Math.round(w * ts), height: Math.round(h * ts) });
    th.getContext("2d").drawImage(cv, 0, 0, th.width, th.height);
    await call("setImage", { w, h, rgba: data.data }, [data.data.buffer]);
    Object.assign(S, { img: { w, h }, thumb: th, scale: s, name: file.name });
    const pc = cropOrig || S.pendingCrop; S.pendingCrop = null;
    S.crop = pc ? pc.map((v) => v * s) : [0, 0, w, h];
    $("#note").textContent = s < 1 ? t("web_downscaled", { n: MAX_SIDE }) : "";
    ctl.save.disabled = false;
    syncCropUI(); drawSrc(); scheduleUpdate(0);
  } catch (e) {
    setStatus(t("err_open_img", { e: e.message || e }), true);
  } finally { URL.revokeObjectURL(url); }
}

/* ------------------------------------------------------------------ recorte (rectángulo sobre la imagen) */
function fitAspect(r, asp) {            // achica r (alrededor de su centro) a la proporción asp
  let [x0, y0, x1, y1] = r; const w = x1 - x0, h = y1 - y0, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  let nw = w, nh = h;
  if (w / h > asp) nw = h * asp; else nh = w / asp;
  return [cx - nw / 2, cy - nh / 2, cx + nw / 2, cy + nh / 2];
}
function cropRect() {
  let r = S.crop || [0, 0, S.img.w, S.img.h];
  if (!cropFree()) r = fitAspect(r, numVal("cols") / numVal("rows"));
  S.crop = r;
  return r.slice();
}
function syncCropUI() {
  ctl.free.disabled = !cropOn();
  ctl.square.disabled = !S.img || (cropOn() && !cropFree());
  $("#src").classList.toggle("crop", cropOn());
}
function drawSrc() {
  const c = $("#src"), dpr = window.devicePixelRatio || 1;
  const W = c.clientWidth, H = c.clientHeight;
  if (c.width !== Math.round(W * dpr) || c.height !== Math.round(H * dpr)) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); }
  const ctx = c.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, W, H);
  if (!S.img) {
    ctx.fillStyle = getComputedStyle(document.body).getPropertyValue("--muted") || "#888";
    ctx.font = "15px system-ui, sans-serif"; ctx.textAlign = "center";
    ctx.fillText(t("web_drop"), W / 2, H / 2);
    return;
  }
  const k = Math.min(W / S.img.w, H / S.img.h), ox = (W - S.img.w * k) / 2, oy = (H - S.img.h * k) / 2;
  S.view = { k, ox, oy };
  ctx.drawImage(S.thumb, ox, oy, S.img.w * k, S.img.h * k);
  if (!cropOn()) return;
  const [x0, y0, x1, y1] = S.crop || [0, 0, S.img.w, S.img.h];
  const rx = ox + x0 * k, ry = oy + y0 * k, rw = (x1 - x0) * k, rh = (y1 - y0) * k;
  ctx.fillStyle = "rgba(0,0,0,.45)";
  ctx.beginPath(); ctx.rect(ox, oy, S.img.w * k, S.img.h * k); ctx.rect(rx, ry, rw, rh); ctx.fill("evenodd");
  ctx.strokeStyle = "#ffd54a"; ctx.lineWidth = 2; ctx.strokeRect(rx, ry, rw, rh);
  ctx.fillStyle = "#ffd54a";
  for (const [hx, hy] of [[rx, ry], [rx + rw, ry], [rx, ry + rh], [rx + rw, ry + rh]]) ctx.fillRect(hx - 5, hy - 5, 10, 10);
}
function toImg(ev) {
  const b = $("#src").getBoundingClientRect(), { k, ox, oy } = S.view;
  return [(ev.clientX - b.left - ox) / k, (ev.clientY - b.top - oy) / k];
}
function onDown(ev) {
  if (!S.img || !cropOn() || !S.view) return;
  const [x, y] = toImg(ev), r = cropRect(), tol = 14 / S.view.k;
  let hit = null;
  for (const [cx, cy, name] of [[r[0], r[1], "tl"], [r[2], r[1], "tr"], [r[0], r[3], "bl"], [r[2], r[3], "br"]])
    if (Math.hypot(x - cx, y - cy) < tol) hit = name;
  if (!hit && x > r[0] && x < r[2] && y > r[1] && y < r[3]) hit = "move";
  if (!hit) return;
  S.drag = { hit, x, y, r }; $("#src").setPointerCapture(ev.pointerId); ev.preventDefault();
}
function onMove(ev) {
  if (!S.drag) return;
  const [x, y] = toImg(ev), { hit, r } = S.drag, { w: W, h: H } = S.img, min = 20;
  let [x0, y0, x1, y1] = r;
  if (hit === "move") {
    const dx = Math.max(-x0, Math.min(W - x1, x - S.drag.x)), dy = Math.max(-y0, Math.min(H - y1, y - S.drag.y));
    x0 += dx; x1 += dx; y0 += dy; y1 += dy;
  } else {
    if (hit.includes("l")) x0 = Math.max(0, Math.min(x, x1 - min)); else x1 = Math.min(W, Math.max(x, x0 + min));
    if (hit.includes("t")) y0 = Math.max(0, Math.min(y, y1 - min)); else y1 = Math.min(H, Math.max(y, y0 + min));
    if (!cropFree()) {                                  // mantener columnas:filas, anclado en la esquina opuesta
      const asp = numVal("cols") / numVal("rows"), w = x1 - x0, h = y1 - y0;
      let nw = w, nh = h; if (w / h > asp) nw = h * asp; else nh = w / asp;
      if (hit.includes("l")) x0 = x1 - nw; else x1 = x0 + nw;
      if (hit.includes("t")) y0 = y1 - nh; else y1 = y0 + nh;
    }
  }
  S.crop = [x0, y0, x1, y1]; drawSrc();
}
function onUp() { if (S.drag) { S.drag = null; scheduleUpdate(0); } }
function onWheel(ev) {
  if (!S.img || !cropOn()) return;
  ev.preventDefault();
  const r = cropRect(), f = ev.deltaY < 0 ? 0.95 : 1 / 0.95;
  const cx = (r[0] + r[2]) / 2, cy = (r[1] + r[3]) / 2;
  let w = (r[2] - r[0]) * f, h = (r[3] - r[1]) * f;
  const s = Math.min(1, S.img.w / w, S.img.h / h); w *= s; h *= s;
  let x0 = Math.max(0, Math.min(S.img.w - w, cx - w / 2)), y0 = Math.max(0, Math.min(S.img.h - h, cy - h / 2));
  S.crop = [x0, y0, x0 + w, y0 + h]; drawSrc(); scheduleUpdate(250);
}

/* ------------------------------------------------------------------ exportar y proyecto */
function setBusy(on) {
  S.busy = on; $("#controls").disabled = on; $("#lang").disabled = on;
  $("#progress").hidden = $("#progressText").hidden = !on;
  if (on) { $("#progress").value = 0; $("#progressText").textContent = ""; }
}
async function doExport(mode) {
  if (S.busy || !S.nSheets) return;
  await flushUpdates();
  if (!S.nSheets) return;
  setBusy(true); setStatus(t("st_exporting"));
  try {
    const m = mode === "test" ? "test" : (ctl.only.checked ? "only" : "all");
    const r = await call("export", { params: JSON.stringify(readParams()), mode: m, k: S.k }, [], (f, text) => {
      $("#progress").value = f; $("#progressText").textContent = text || "";
    });
    const a = el("a", { href: URL.createObjectURL(new Blob([r.zip], { type: "application/zip" })), download: r.name });
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 20000);
    setStatus(r.message);
  } catch (e) { setStatus(t("err_prefix", { e: e.message }), true); }
  finally { setBusy(false); }
}

const CHECK_KEYS = { straight: "bordes_rectos", bw: "blanco_negro", number: "numerar_pelicula", frame: "marco",
                     tray: "marco_con_fondo", crop: "recorte_activo", free: "proporcion_libre" };
function saveProject() {
  const d = { version: 1, imagen: S.name, imagen_rel: S.name,
              impresora: ctl.printer.selectedOptions[0]?.textContent, papel: ctl.paper.selectedOptions[0]?.textContent };
  for (const [spin, key] of Object.entries(meta.project_spins)) d[key] = numVal(spin.slice(3));
  for (const [id, key] of Object.entries(CHECK_KEYS)) d[key] = ctl[id].checked;
  d.recorte = S.crop ? S.crop.map((v) => v / S.scale) : null;      // en píxeles de la imagen original
  const a = el("a", { href: URL.createObjectURL(new Blob([JSON.stringify(d, null, 1)], { type: "application/json" })),
                      download: (S.name.replace(/\.[^.]+$/, "") || "puzzle") + ".json" });
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 20000);
  setStatus(t("msg_saved", { name: a.download }));
}
async function openProject(files) {
  files = [...files];
  const jf = files.find((f) => /\.json$/i.test(f.name)), imf = files.find((f) => f.type.startsWith("image/"));
  try {
    if (!jf) { if (imf) await loadImageFile(imf); return; }
    const d = JSON.parse(await jf.text());
    if (d.version !== 1) throw new Error(t("err_proj_ver"));
    for (const [spin, key] of Object.entries(meta.project_spins)) if (d[key] != null) ctl[spin.slice(3)].value = d[key];
    for (const [id, key] of Object.entries(CHECK_KEYS)) if (d[key] != null) ctl[id].checked = !!d[key];
    syncPresets(); syncCropUI();
    const crop = Array.isArray(d.recorte) ? d.recorte : null;
    if (imf) await loadImageFile(imf, crop);
    else if (S.img) { if (crop) S.crop = crop.map((v) => v * S.scale); drawSrc(); scheduleUpdate(0); }
    else { S.pendingCrop = crop; setStatus(t("web_project_no_img", { name: d.imagen || "" })); }
  } catch (e) { setStatus(t("err_open_proj", { e: e.message }), true); }
}

/* ------------------------------------------------------------------ eventos */
function wire() {
  const upd = () => scheduleUpdate();
  for (const [id] of SPINS) ctl[id].addEventListener("input", () => { if (/^(bed|paper)_/.test(id)) syncPresets(); upd(); });
  for (const id of ["straight", "bw", "frame", "tray", "only"]) ctl[id].addEventListener("change", upd);
  ctl.number.addEventListener("change", schedulePreview);
  ctl.sheet.addEventListener("input", schedulePreview);
  ctl.crop.addEventListener("change", () => { if (cropOn() && !S.crop && S.img) S.crop = [0, 0, S.img.w, S.img.h]; syncCropUI(); drawSrc(); upd(); });
  ctl.free.addEventListener("change", () => { drawSrc(); upd(); });

  for (const [sel, list, a, b] of [[ctl.printer, meta.printers, "bed_w", "bed_d"], [ctl.paper, meta.papers, "paper_w", "paper_h"]])
    sel.addEventListener("change", () => {
      const p = list[+sel.value]; if (!p) return;
      ctl[a].value = p[1]; ctl[b].value = p[2]; upd();
    });
  ctl.swap.addEventListener("click", () => { const w = ctl.paper_w.value; ctl.paper_w.value = ctl.paper_h.value; ctl.paper_h.value = w; syncPresets(); upd(); });
  ctl.shuffle.addEventListener("click", () => { ctl.seed.value = 1 + Math.floor(Math.random() * 999); upd(); });
  ctl.square.addEventListener("click", () => {
    const r = cropOn() ? cropRect() : [0, 0, S.img.w, S.img.h];
    ctl.rows.value = Math.max(1, Math.min(10, Math.round(numVal("cols") * (r[3] - r[1]) / (r[2] - r[0]))));
    upd();
  });
  ctl.export.addEventListener("click", () => doExport("all"));
  ctl.test.addEventListener("click", () => doExport("test"));
  ctl.save.addEventListener("click", saveProject);
  ctl.open.addEventListener("click", () => ctl.projFile.click());
  ctl.projFile.addEventListener("change", () => { openProject(ctl.projFile.files); ctl.projFile.value = ""; });

  $("#pick").addEventListener("click", () => $("#file").click());
  $("#file").addEventListener("change", () => { const f = $("#file").files[0]; if (f) loadImageFile(f); $("#file").value = ""; });
  $("#lang").addEventListener("change", async (e) => {
    LANG = e.target.value; localStorage.setItem("pt_lang", LANG);
    applyLang();
    try { await call("setLang", { lang: LANG }); } catch (_) {}
    scheduleUpdate(0);
  });

  const src = $("#src");
  src.addEventListener("pointerdown", onDown); src.addEventListener("pointermove", onMove);
  src.addEventListener("pointerup", onUp); src.addEventListener("pointercancel", onUp);
  src.addEventListener("wheel", onWheel, { passive: false });
  new ResizeObserver(drawSrc).observe(src);

  window.addEventListener("dragover", (e) => { e.preventDefault(); document.body.classList.add("dragging"); });
  window.addEventListener("dragleave", (e) => { if (!e.relatedTarget) document.body.classList.remove("dragging"); });
  window.addEventListener("drop", (e) => {
    e.preventDefault(); document.body.classList.remove("dragging");
    const fs = [...e.dataTransfer.files]; if (fs.length) openProject(fs);
  });
}

/* ------------------------------------------------------------------ arranque */
(async function main() {
  LANG = detectLang();
  $("#bootMsg").textContent = t("web_loading");
  try {
    const r = await call("init", { lang: LANG });
    meta = r.meta;
    buildUI();
    scheduleUpdate(0);                      // muestra el área útil desde el arranque
  } catch (e) { bootError(e.message); console.error(e.raw || e); }
})();
