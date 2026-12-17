# PROGRESS — puzzle_transfer.py

_Última actualización: 2026-12-17 (desplegables, es/en/pt y versión web con Pyodide)_

## Current Focus
Panel con secciones desplegables, interfaz en español/inglés/portugués y versión web estática (Pyodide) lista para GitHub Pages. El motor está en `puzzle_core.py` (compartido); `puzzle_transfer.py` es solo la GUI GTK. Pendiente: primer despliegue en Pages y prueba real de impresión con una impresora distinta de la Bambu Lab A1.

## Todo List

### [ ] Todo
- [ ] Primera corrida en GitHub de `flatpak-release` y `windows-portable` (todavía no se ejecutaron en Actions)
- [ ] Probar el instalador de Windows y el Flatpak en equipos reales
- [ ] Activar Settings → Pages → Source: GitHub Actions, hacer push a `main` y abrir el sitio publicado
- [ ] Verificar en el primer despliegue la CDN real de Pyodide (`cdn.jsdelivr.net/pyodide/v314.0.8/full/`); solo se probó con Pyodide local. Si falla, alojar Pyodide en el sitio (`?pyodide=`, ver WEB.md)
- [ ] Probar la web en Firefox, Safari y un celular real (solo se probó Chromium headless, también con viewport de celular)
- [ ] Revisar las traducciones (sobre todo portugués: "mesa" para la cama de impresión, "filme" para la película) en la tabla `TR`
- [ ] Imprimir la pieza de prueba con la impresora/filamento reales y elegir la holgura (hoy por defecto 0,15 mm)
- [ ] Validar con papel y película reales los valores de brillo/contraste/saturación que convienen
- [ ] Verificar las medidas nominales de cama de la lista `PRINTERS` con tu modelo exacto
- [ ] Probar la película en una cama distinta de la A1: las constantes `FRONT`, `BACK_CUT` y `CROSS_*` se midieron solo con A1 + A4

### [/] In Progress
- [/] Prueba en uso real de la interfaz

### [x] Done
- [x] Releases: Flatpak (x86_64 y aarch64) y Windows (MSYS2 + PyInstaller + Inno Setup) con `packaging/lanzador.py --autoprueba`; se publican al subir una etiqueta `vX.Y.Z`
- [x] `.gitignore` con `_site/`, `__pycache__/` y `*.pyc`
- [x] Versión web (carpeta `web/`): worker de módulo + Pyodide 314.0.8 (numpy, pillow, shapely), `tools/build_site.py`, workflow de Pages, tests (`pytest`, e2e opcional); ver `WEB.md`
- [x] Motor separado en `puzzle_core.py`; `Planner.build()` y `sheet_preview()` compartidos entre GUI y web
- [x] Extrusión propia con `shapely.constrained_delaunay_triangles` (reemplaza a trimesh/mapbox_earcut); mismas piezas que antes (volumen, caras, estanqueidad)
- [x] Interfaz en español, inglés y portugués con selector (tabla `TR`, idioma guardado en `~/.config/puzzle_transfer.json`)
- [x] Secciones del panel lateral como desplegables (`Gtk.Expander`)
- [x] Cama de la impresora 3D y papel configurables: listas precargadas (`PRINTERS`, `PAPERS`) + medidas personalizadas + botón ancho↔alto; clase `Setup` calcula corte, cruces, banda, marcas, área útil y marco
- [x] Piezas superpuestas: columnas/filas dimensionadas con el tamaño real de cada pieza (`GAP` = 3 mm)
- [x] 1. Holgura configurable (`Holgura (mm)`) + botón «Pieza de prueba…» (subcarpeta `prueba`)
- [x] 2. Mapa de armado → `mapa_armado.pdf`; opción de numerar piezas en la película
- [x] 3. Brillo, contraste, saturación y blanco y negro, con vista previa en la hoja
- [x] 4. Marco/bandeja → `4_marco.3mf` (hueco exacto del puzzle armado, pared 3 mm, fondo 0,8 mm)
- [x] 5. Guardar/abrir proyecto `.json`; «Exportar solo la hoja en vista»
- [x] 6. Exportación en hilo aparte con barra de progreso

## Latest Blockers/Discoveries
- Pyodide 314 ya no admite workers clásicos: el worker se crea con `{ type: "module" }` y carga `pyodide.mjs`.
- `trimesh` y `mapbox_earcut` no existen en Pyodide; shapely 2.1 sí trae la triangulación restringida que se usa para extruir.
- Los `.3mf` exportados desde Pyodide y desde CPython tienen las mismas caras y volúmenes y son estancos (mismos nombres de archivo; los PDF difieren menos de 1 % en tamaño).
- Se corrigió un error de la primera versión multilenguaje: las etiquetas de los campos numéricos salían como `sp_cols`, `sp_rows`… en español (y dos en portugués). Hay un test que lo detecta (`test_ningun_texto_es_su_propia_clave`).
- En la web las imágenes se reducen a 4096 px de lado mayor (`MAX_SIDE` en `app.js`); el proyecto `.json` es compatible con el de escritorio pero no incluye la imagen.
- Con A1 + A4 el resultado es idéntico al anterior (marcas, banda, acomodo, película y marco), verificado contra la versión previa.
- Si el papel no entra a lo ancho de la cama (hace falta ≥ 3 mm libres por lado) se muestra un error y se bloquea la exportación; el largo sobrante se corta (línea impresa).
- Causa de la superposición: `sep = TAB*m + 3` solo contaba una pestaña; dos pestañas enfrentadas suman `2*TAB*m`.
- Con las piezas separadas por su tamaño real a veces hacen falta más hojas que antes (p. ej. 5×5 de 30 mm = 2 hojas).
- El número en la película se transfiere a la cara de la pieza: sirve para pruebas, apagado para la versión final.
- El mapa va en un PDF aparte para no gastar una hoja de película al imprimir `pelicula.pdf`.
- El marco se omite (con aviso) si el puzzle armado no entra en la cama.
- Probado: núcleo con 0 solapes, y la interfaz completa bajo Xvfb (cargar, holgura, prueba, proyecto, exportar). No probado en impresora.
