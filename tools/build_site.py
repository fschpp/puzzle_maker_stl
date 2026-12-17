#!/usr/bin/env python3
"""Arma el sitio estático (carpeta _site/) para GitHub Pages: web/ + puzzle_core.py en py/.
Uso: python3 tools/build_site.py [--out _site]
Sella los archivos con un hash de su contenido para que el navegador no use versiones viejas."""
import argparse, hashlib, pathlib, shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "_site"))
    out = pathlib.Path(ap.parse_args().out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "web", out, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copy(ROOT / "puzzle_core.py", out / "py" / "puzzle_core.py")
    h = hashlib.sha256()
    for f in sorted(p for p in out.rglob("*") if p.is_file()):
        h.update(f.relative_to(out).as_posix().encode())
        h.update(f.read_bytes())
    build = h.hexdigest()[:10]
    idx = out / "index.html"
    html = idx.read_text(encoding="utf-8")
    html = (html.replace('content="dev"', f'content="{build}"')
                .replace('href="style.css"', f'href="style.css?v={build}"')
                .replace('src="app.js"', f'src="app.js?v={build}"'))
    idx.write_text(html, encoding="utf-8")
    (out / ".nojekyll").write_text("")
    print(f"sitio en {out} (build {build})")

if __name__ == "__main__":
    main()
