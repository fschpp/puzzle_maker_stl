# Rompecabezas transfer — versión web y estructura

Convierte una imagen en un rompecabezas imprimible en 3D: genera las piezas (`.3mf`), la película para
transferir el dibujo con una impresora de tóner (`.pdf`), el mapa de armado, el marco/bandeja y una pieza de
prueba para calibrar la holgura. Está en **español, inglés y portugués**.

Hay dos interfaces sobre **el mismo motor** (`puzzle_core.py`):

| | Archivo | Cómo se usa |
|---|---|---|
| Escritorio (GTK3) | `puzzle_transfer.py` | `python3 puzzle_transfer.py` |
| Web (Pyodide) | `web/` | página estática de GitHub Pages; todo corre en el navegador |

## Versión web

- No hay servidor: el motor Python corre en el navegador con [Pyodide](https://pyodide.org) dentro de un Web Worker.
  La imagen **no se sube a ningún lado**.
- La primera visita baja Pyodide + numpy + Pillow + shapely (unos 25–30 MB; después queda en caché).
- Exportar descarga un `.zip` con los mismos archivos que escribe la versión de escritorio
  (`1_marcas.3mf`, `2_banda.3mf`, `3_piezas.3mf`, `4_marco.3mf`, `pelicula.pdf`, `mapa_armado.pdf`, `posiciones.txt`).
  La pieza de prueba va en otro `.zip`, con los archivos dentro de `prueba/`.
- Proyecto `.json`: compatible con el de escritorio. En la web guarda solo los ajustes y el nombre de la imagen;
  al abrirlo se elige también la imagen (se pueden seleccionar el `.json` y la imagen juntos, o arrastrarlos a la página).
- Las imágenes se reducen a 4096 px de lado mayor para cuidar la memoria del navegador (se avisa en pantalla).
- Necesita un navegador con *module workers* y WebAssembly: Chrome/Edge 80+, Firefox 114+, Safari 15+.

### Publicar en GitHub Pages

1. Subí el repositorio a GitHub (rama `main`).
2. En **Settings → Pages → Build and deployment → Source**, elegí **GitHub Actions**.
3. Cada `git push` a `main` corre los tests (`pytest`) y publica el sitio (`.github/workflows/pages.yml`).

El sitio queda en `https://<usuario>.github.io/<repositorio>/`.

### Probar localmente

```bash
python3 tools/build_site.py          # arma _site/ (web/ + puzzle_core.py)
python3 -m http.server -d _site 8000 # abrir http://localhost:8000
```
(Hace falta servirlo por HTTP: abrir `index.html` con doble clic no funciona porque usa un Web Worker de módulo.)

### Pyodide: versión y alojamiento propio

La versión se fija en `web/worker.js` (`PYODIDE_VERSION`) y se baja de la CDN de jsDelivr. Para alojarlo vos
(sin CDN, o sin internet) bajá la distribución completa de la misma versión desde
<https://github.com/pyodide/pyodide/releases>, descomprimila dentro del sitio (p. ej. `_site/pyodide/`) y
abrí la página con `?pyodide=pyodide/`. Pyodide 314 requiere worker de módulo (`pyodide.mjs`), por eso el
worker se crea con `{ type: "module" }`.

## Escritorio

```bash
pip install numpy Pillow "shapely>=2.1"
# Debian/Ubuntu: sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0
python3 puzzle_transfer.py
```
El idioma se elige arriba del panel y se guarda en `~/.config/puzzle_transfer.json` (la web lo guarda en `localStorage`).

## Estructura

```
puzzle_core.py        motor (sin interfaz): formas, hojas, película, 3MF, PDF, proyecto, textos traducidos (TR)
puzzle_transfer.py    interfaz GTK3
web/                  interfaz web: index.html, style.css, app.js, worker.js, py/web_api.py
tools/build_site.py   arma _site/ para publicar (copia puzzle_core.py y sella los archivos con un hash)
tests/                pytest (motor, traducciones, capa web) + tests/e2e (navegador headless, opcional)
.github/workflows/    tests + publicación en Pages
```

## Agregar un idioma o cambiar un texto

Todo el texto está en `TR` (`puzzle_core.py`): `clave: (español, inglés, portugués)`. La interfaz de escritorio y la
web leen la misma tabla (la web la recibe del motor al arrancar). Para un idioma nuevo: sumarlo a `LANGS` y una
columna a cada entrada de `TR`. `pytest` verifica que no falte ninguna traducción ni marcador `{x}`.

## Notas técnicas

- La extrusión de los `.3mf` es propia (triangulación de `shapely` ≥ 2.1); ya no depende de `trimesh` ni de
  `mapbox_earcut` (que no existen en Pyodide). Con `shapely` < 2.1 se usa `trimesh` como respaldo.
- El cálculo es el mismo en escritorio y web: se verificó que los `.3mf` exportados por Pyodide y por CPython
  tienen las mismas caras, volúmenes y son estancos.
