import io, re, zipfile, itertools
import numpy as np
import pytest
from PIL import Image
from shapely.geometry import Polygon, box

import puzzle_core as core

LANG_CODES = [c for c, _ in core.LANGS]

# ------------------------------------------------------------------ traducciones
def test_tr_tiene_tres_idiomas_y_marcadores_iguales():
    for key, row in core.TR.items():
        assert len(row) == len(LANG_CODES), key
        marks = [sorted(re.findall(r"\{(\w+)", s)) for s in row]
        assert marks[0] == marks[1] == marks[2], (key, row)

def test_ningun_texto_es_su_propia_clave():
    for key, row in core.TR.items():
        assert key not in row, key

def test_claves_usadas_en_el_codigo_existen():
    import pathlib
    root = pathlib.Path(core.__file__).parent
    src = (root / "puzzle_core.py").read_text(encoding="utf-8") + (root / "puzzle_transfer.py").read_text(encoding="utf-8")
    src += (root / "web" / "py" / "web_api.py").read_text(encoding="utf-8")
    used = set(re.findall(r'\bt\(\s*"([a-z_0-9]+)"', src))
    used |= set(re.findall(r'(?:section|add_spin|add_check|add_button|reg)\(\s*(?:[^,()]+,\s*)?"((?:sp|sec|btn|chk|lbl|tip|frame|web)_[a-z_]+)"', src))
    assert not [k for k in used if k not in core.TR]

def test_web_usa_solo_claves_existentes():
    import pathlib
    js = (pathlib.Path(core.__file__).parent / "web" / "app.js").read_text(encoding="utf-8")
    used = set(re.findall(r'\bt\(\s*"([a-z_0-9]+)"', js))
    used |= set(re.findall(r'"((?:sp|sec|btn|chk|lbl|tip|frame|web|ph)_[a-z_]+)"', js))
    used |= {f"sp_{i}" for i in ["bed_w", "bed_d", "paper_w", "paper_h", "cols", "rows", "side", "thick", "seed", "clear", "bright", "contrast", "sat"]}
    boot = {"web_loading", "web_stage_python", "web_stage_pkgs", "web_stage_engine", "web_err_engine"}
    assert not [k for k in used if k not in core.TR and k not in boot], [k for k in used if k not in core.TR]

@pytest.mark.parametrize("lang", LANG_CODES)
def test_todas_las_claves_se_formatean(lang):
    core.set_lang(lang)
    try:
        for key, row in core.TR.items():
            names = set(re.findall(r"\{(\w+)", row[0]))
            kw = {n: ("x" if n in ("name", "e", "what") else 3.0) for n in names}
            assert core.t(key, **kw)
    finally:
        core.set_lang("es")

# ------------------------------------------------------------------ extrusión propia
SHAPES = {
    "cuadrado": box(0, 0, 10, 10),
    "con agujero": box(0, 0, 20, 20).difference(box(5, 5, 12, 14)),
    "cóncavo": Polygon([(0, 0), (10, 0), (10, 10), (6, 10), (6, 4), (4, 4), (4, 10), (0, 10)]),
    "puzzle": box(0, 0, 10, 10).union(Polygon([(10, 3), (14, 2), (14, 8), (10, 7)])),
}

@pytest.mark.parametrize("name", SHAPES)
def test_extrusion_estanca_y_con_volumen_correcto(name):
    trimesh = pytest.importorskip("trimesh")
    poly = SHAPES[name]
    v, f = core.extrude_polygon(poly, 2.0, 1.0)
    m = trimesh.Trimesh(v, f, process=False)
    assert m.is_watertight and m.is_winding_consistent
    assert m.volume == pytest.approx(poly.area * 2.0, rel=1e-9)
    assert m.bounds[0][2] == pytest.approx(1.0) and m.bounds[1][2] == pytest.approx(3.0)

# ------------------------------------------------------------------ planificación y exportación
def make_img(w=900, h=600):
    return Image.new("RGB", (w, h), (200, 80, 40))

P = dict(cols=4, rows=3, side=30, clear=0.15, seed=7, straight=False, bright=100, contrast=100, sat=100, bw=False)

def test_planner_y_vista_previa():
    cfg = core.Setup(256, 256, 210, 297)
    plan = core.Planner().build(make_img(), None, P, cfg)
    assert len(plan["ids"][0]) + sum(len(x) for x in plan["ids"][1:]) == 12
    im = core.sheet_preview(plan, 1, True)
    assert im.width <= 900 and im.height <= 1000

def test_planner_rechaza_piezas_chicas_con_mensaje_traducido():
    cfg = core.Setup(256, 256, 210, 297)
    wide = make_img(2000, 100)                      # imagen muy apaisada: el alto de la pieza sale diminuto
    for lang, word in (("es", "chicas"), ("en", "small"), ("pt", "pequenas")):
        core.set_lang(lang)
        with pytest.raises(ValueError, match=word):
            core.Planner().build(wide, None, dict(P, cols=1, rows=1), cfg)
    core.set_lang("es")

def test_papel_que_no_entra():
    with pytest.raises(ValueError):
        core.Setup(256, 256, 260, 297)

def test_exportacion_completa(tmp_path):
    cfg = core.Setup(256, 256, 210, 297)
    plan = core.Planner().build(make_img(), None, P, cfg)
    opts = dict(number=True, map=True, frame=True, tray=True, dims=plan["dims"][:4], setup=cfg)
    core.export(str(tmp_path), plan["sheets"], plan["ids"], plan["src"], plan["m"], 2.0, opts)
    names = sorted(p.name for p in tmp_path.iterdir())
    assert {"1_marcas.3mf", "2_banda.3mf", "3_piezas.3mf", "4_marco.3mf", "pelicula.pdf", "mapa_armado.pdf", "posiciones.txt"} <= set(names)
    with zipfile.ZipFile(tmp_path / "3_piezas.3mf") as z:
        assert b"<vertex" in z.read("3D/3dmodel.model")

# ------------------------------------------------------------------ capa web (en CPython)
def test_web_api_flujo_completo():
    import json, web_api
    s = web_api.Session()
    meta = json.loads(s.meta("en"))
    assert set(meta["tr"]) == set(core.TR) and meta["clear"] == core.CLEAR
    img = Image.new("RGBA", (900, 600), (200, 80, 40, 255))
    assert json.loads(s.set_image(900, 600, img.tobytes())) == [900, 600]
    params = dict(bed_w=256, bed_d=256, paper_w=210, paper_h=297, cols=4, rows=3, side=30, thick=2, seed=7, clear=0.15,
                  bright=100, contrast=100, sat=100, straight=False, bw=False, number=True, frame=True, tray=True, crop=None)
    r = json.loads(s.compute(json.dumps(params)))
    assert r["n_sheets"] == 1 and "12 pieces" in r["status"]
    info, png = s.preview(1, True)
    assert png[:4] == b"\x89PNG" and json.loads(info)["k"] == 1
    for mode in ("all", "only", "test"):
        info, z = s.export(json.dumps(params), mode, 1)
        names = zipfile.ZipFile(io.BytesIO(z)).namelist()
        assert (any(n.startswith("prueba/") for n in names)) == (mode == "test")
        assert any(n.endswith("3_piezas.3mf") for n in names)
    bad = json.loads(s.compute(json.dumps(dict(params, paper_w=260))))
    assert bad["n_sheets"] == 0 and "260" in bad["status"]
