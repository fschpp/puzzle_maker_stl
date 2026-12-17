# PROGRESS — puzzle_transfer.py

_Última actualización: 2026-12-16 (cama y papel configurables)_

## Current Focus
Implementadas las 6 mejoras pedidas y la cama/papel configurables en `puzzle_transfer.py`. Pendiente: prueba real de impresión con una impresora distinta de la Bambu Lab A1.

## Todo List

### [ ] Todo
- [ ] Imprimir la pieza de prueba con la impresora/filamento reales y elegir la holgura (hoy por defecto 0,15 mm)
- [ ] Validar con papel y película reales los valores de brillo/contraste/saturación que convienen
- [ ] Verificar las medidas nominales de cama de la lista `PRINTERS` con tu modelo exacto
- [ ] Probar la película en una cama distinta de la A1: las constantes `FRONT`, `BACK_CUT` y `CROSS_*` se midieron solo con A1 + A4

### [/] In Progress
- [/] Prueba en uso real de la interfaz

### [x] Done
- [x] Cama de la impresora 3D y papel configurables: listas precargadas (`PRINTERS`, `PAPERS`) + medidas personalizadas + botón ancho↔alto; clase `Setup` calcula corte, cruces, banda, marcas, área útil y marco
- [x] Piezas superpuestas: columnas/filas dimensionadas con el tamaño real de cada pieza (`GAP` = 3 mm)
- [x] 1. Holgura configurable (`Holgura (mm)`) + botón «Pieza de prueba…» (subcarpeta `prueba`)
- [x] 2. Mapa de armado → `mapa_armado.pdf`; opción de numerar piezas en la película
- [x] 3. Brillo, contraste, saturación y blanco y negro, con vista previa en la hoja
- [x] 4. Marco/bandeja → `4_marco.3mf` (hueco exacto del puzzle armado, pared 3 mm, fondo 0,8 mm)
- [x] 5. Guardar/abrir proyecto `.json`; «Exportar solo la hoja en vista»
- [x] 6. Exportación en hilo aparte con barra de progreso

## Latest Blockers/Discoveries
- Con A1 + A4 el resultado es idéntico al anterior (marcas, banda, acomodo, película y marco), verificado contra la versión previa.
- Si el papel no entra a lo ancho de la cama (hace falta ≥ 3 mm libres por lado) se muestra un error y se bloquea la exportación; el largo sobrante se corta (línea impresa).
- Causa de la superposición: `sep = TAB*m + 3` solo contaba una pestaña; dos pestañas enfrentadas suman `2*TAB*m`.
- Con las piezas separadas por su tamaño real a veces hacen falta más hojas que antes (p. ej. 5×5 de 30 mm = 2 hojas).
- El número en la película se transfiere a la cara de la pieza: sirve para pruebas, apagado para la versión final.
- El mapa va en un PDF aparte para no gastar una hoja de película al imprimir `pelicula.pdf`.
- El marco se omite (con aviso) si el puzzle armado no entra en la cama.
- Probado: núcleo con 0 solapes, y la interfaz completa bajo Xvfb (cargar, holgura, prueba, proyecto, exportar). No probado en impresora.
