# Prueba de extremo a extremo (opcional)

Abre la página real en Chromium headless, carga una imagen, cambia de idioma, recorta, guarda/abre
proyecto y exporta los .zip. Pensada para correr **sin internet**, con Pyodide en una carpeta local.

```bash
python3 tools/build_site.py
# bajar la distribución completa de Pyodide (la misma versión que PYODIDE_VERSION en web/worker.js)
curl -L -o pyodide.tar.bz2 https://github.com/pyodide/pyodide/releases/download/314.0.8/pyodide-314.0.8.tar.bz2
tar xjf pyodide.tar.bz2            # crea ./pyodide/
npm i puppeteer-core @sparticuz/chromium
node tests/e2e/e2e.mjs
```
Variables: `SITE` (por defecto `_site/`) y `PYODIDE_DIR` (por defecto `pyodide/`).
