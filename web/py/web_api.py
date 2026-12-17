"""Capa de pegamento de la versión web: corre dentro de Pyodide (en un Web Worker).

Toda la lógica está en puzzle_core.py (la misma que usa la interfaz de escritorio); acá solo se
guarda el estado de la sesión (imagen y último cálculo) y se exponen funciones simples para JS.
Los parámetros llegan como JSON; las respuestas vuelven como JSON o bytes.
"""
import io, json, os, tempfile, zipfile

from PIL import Image

import puzzle_core as core
from puzzle_core import t

try:                                    # dentro de Pyodide
    from pyodide.ffi import to_js
except ImportError:                     # en CPython (pruebas): devuelve los bytes tal cual
    to_js = lambda b: b


class Session:
    def __init__(self):
        self.planner = core.Planner()
        self.img = None
        self.plan = None
        self.params = None

    # ---------------------------------------------------------------- metadatos y estado
    def meta(self, lang):
        """Todo lo que la interfaz necesita saber del motor (única fuente de verdad)."""
        core.set_lang(lang)
        return json.dumps(dict(
            langs=core.LANGS, tr={k: list(v) for k, v in core.TR.items()},
            printers=core.PRINTERS, papers=core.PAPERS, paper_keys=core.PAPER_KEYS,
            project_spins=core.PROJECT_SPINS, clear=core.CLEAR, min_piece=core.MIN_PIECE))

    def set_lang(self, code):
        core.set_lang(code)

    def set_image(self, w, h, rgba):
        """rgba: bytes RGBA del navegador. La transparencia se pasa a fondo blanco."""
        img = Image.frombytes("RGBA", (int(w), int(h)), bytes(rgba))
        bg = Image.new("RGB", img.size, "white")
        bg.paste(img, mask=img.getchannel("A"))
        self.img, self.plan = bg, None
        return json.dumps([bg.width, bg.height])

    # ---------------------------------------------------------------- cálculo y vista previa
    def _setup(self, p):
        return core.Setup(p["bed_w"], p["bed_d"], p["paper_w"], p["paper_h"])

    def compute(self, params_json):
        """Recalcula hojas y piezas. Equivale a recompute() de la GUI de escritorio."""
        p = json.loads(params_json)
        self.plan, self.params = None, p
        try:
            cfg = self._setup(p)
        except ValueError as e:
            return json.dumps(dict(film_info=str(e), status=str(e), n_sheets=0))
        out = dict(film_info=cfg.info(), n_sheets=0)
        if self.img is None:
            out["status"] = t("pick_image")
            return json.dumps(out)
        crop = tuple(p["crop"]) if p.get("crop") else None
        try:
            self.plan = self.planner.build(self.img, crop, p, cfg)
        except Exception as e:
            out["status"] = str(e)
            return json.dumps(out)
        n = len(self.plan["sheets"])
        out.update(n_sheets=n, info=self.plan["info"],
                   status=f"{self.plan['info']}\n{t('sheets_many' if n > 1 else 'sheets_one', n=n)}")
        return json.dumps(out)

    def preview(self, k, number):
        """PNG de la hoja k. -> (rótulo del marco, bytes PNG)"""
        if self.plan is None:
            return None
        n = len(self.plan["sheets"])
        k = max(1, min(int(k), n))
        im = core.sheet_preview(self.plan, k, bool(number))
        buf = io.BytesIO()
        im.save(buf, "PNG", compress_level=1)
        return json.dumps(dict(label=t("frame_sheet_k", k=k, n=n), k=k)), to_js(buf.getvalue())

    # ---------------------------------------------------------------- exportación
    def export(self, params_json, mode, k, progress=None):
        """mode: 'all' (todas las hojas), 'only' (solo la hoja k) o 'test' (pieza de prueba).
        -> (JSON con nombre y avisos, bytes del .zip). Los archivos son los mismos que escribe la GUI."""
        p = json.loads(params_json)
        if self.plan is None:
            raise ValueError(t("err_no_sheets"))
        plan = self.plan
        cols, rows, cw, ch, clear = plan["dims"]
        full = mode != "test"
        opts = dict(number=p.get("number", False), map=full, frame=full and p.get("frame", True),
                    tray=p.get("tray", True), dims=(cols, rows, cw, ch), setup=plan["cfg"])
        thick = float(p["thick"])
        n = len(plan["sheets"])
        only = None
        sheets, ids = plan["sheets"], plan["ids"]
        if mode == "only":
            k = max(1, min(int(k), n))
            only = {k}
        with tempfile.TemporaryDirectory() as tmp:
            sub = os.path.join(tmp, "prueba") if mode == "test" else tmp
            os.makedirs(sub, exist_ok=True)
            if mode == "test":
                sheets, ids = core.test_layout(cols, rows, cw, ch, int(p["seed"]),
                                               bool(p["straight"]), clear, plan["cfg"])
            notes = core.export(sub, sheets, ids, plan["src"], plan["m"], thick, opts, progress, only)
            if mode == "test":
                msg = t("done_test", n=len(sheets[0]), c=clear)
                name = "puzzle_transfer_prueba.zip"
            else:
                what = t("what_sheet", k=min(only)) if only else t("what_sheets", n=n)
                msg = t("done_export", what=what)
                name = "puzzle_transfer.zip" if not only else f"puzzle_transfer_hoja{min(only)}.zip"
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for root, _, files in os.walk(tmp):
                    for f in sorted(files):
                        full_path = os.path.join(root, f)
                        z.write(full_path, os.path.relpath(full_path, tmp))
        return json.dumps(dict(name=name, message="\n".join([msg] + notes))), to_js(buf.getvalue())
