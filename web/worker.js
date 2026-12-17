/* Web Worker (de módulo): carga Pyodide y ejecuta el motor Python (puzzle_core.py) sin bloquear la página.
   Pyodide se baja de la CDN de jsDelivr; para alojarlo vos (sin internet / sin CDN) abrí la página
   con ?pyodide=/ruta/a/pyodide/  (carpeta con pyodide.js, pyodide.asm.wasm, pyodide-lock.json y los .whl). */
"use strict";
const PYODIDE_VERSION = "314.0.8";
const PACKAGES = ["numpy", "pillow", "shapely"];
const PY_FILES = ["puzzle_core.py", "web_api.py"];

const params = new URL(self.location.href).searchParams;
let base = params.get("pyodide") || `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
if (!base.endsWith("/")) base += "/";
base = new URL(base, self.location.href).href;
const build = params.get("v") || "";            // para saltar la caché cuando se publica una versión nueva

let py = null, session = null;
const post = (m) => self.postMessage(m);

async function init(lang) {
  post({ type: "stage", stage: "web_stage_python" });
  const { loadPyodide } = await import(base + "pyodide.mjs");      // worker de módulo (Pyodide >= 314)
  py = await loadPyodide({ indexURL: base });
  post({ type: "stage", stage: "web_stage_pkgs" });
  await py.loadPackage(PACKAGES);
  post({ type: "stage", stage: "web_stage_engine" });
  py.FS.mkdirTree("/home/pyodide/lib");
  for (const f of PY_FILES) {
    const r = await fetch(new URL("py/" + f + (build ? "?v=" + build : ""), self.location.href));
    if (!r.ok) throw new Error(`${f}: HTTP ${r.status}`);
    py.FS.writeFile("/home/pyodide/lib/" + f, await r.text());
  }
  py.runPython('import sys; sys.path.insert(0, "/home/pyodide/lib"); import web_api; session = web_api.Session()');
  session = py.globals.get("session");
  return JSON.parse(session.meta(lang));
}

// Mensaje de un error de Python: solo la última línea, sin "ValueError: "
function cleanError(e) {
  const lines = String((e && e.message) || e).trim().split("\n");
  return lines[lines.length - 1].replace(/^[A-Za-z]*(Error|Exception):\s*/, "");
}

function unpack(res) {                          // tupla de Python -> [json, bytes]
  const out = [...res];
  if (res.destroy) res.destroy();
  return out;
}

const handlers = {
  async init(m) { return { meta: await init(m.lang) }; },
  setLang(m) { session.set_lang(m.lang); return {}; },
  setImage(m) { return { size: JSON.parse(session.set_image(m.w, m.h, m.rgba)) }; },
  update(m) {                                   // recalcular + vista previa de la hoja k
    const r = JSON.parse(session.compute(m.params));
    if (r.n_sheets > 0) {
      const [info, png] = unpack(session.preview(m.k, m.number));
      Object.assign(r, JSON.parse(info), { png });
    }
    return r;
  },
  preview(m) {                                  // solo cambiar de hoja / numerar piezas
    const res = session.preview(m.k, m.number);
    if (!res) return { n_sheets: 0 };
    const [info, png] = unpack(res);
    return Object.assign(JSON.parse(info), { png });
  },
  export(m) {
    const progress = (frac, text) => post({ type: "progress", id: m.id, frac, text });
    const [info, zip] = unpack(session.export(m.params, m.mode, m.k, progress));
    return Object.assign(JSON.parse(info), { zip });
  },
};

self.onmessage = async (e) => {
  const m = e.data;
  try {
    const out = await handlers[m.type](m);
    post({ id: m.id, ...out });
  } catch (err) {
    post({ id: m.id, error: cleanError(err), raw: String(err && err.stack || err) });
  }
};
