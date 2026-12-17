**Puzzle Maker {{VERSION}}**: rompecabezas 3D con dibujo por transferencia de tóner. Los archivos de cada plataforma se adjuntan solos; Windows y Linux pueden tardar unos minutos distintos en aparecer.

## Windows 10/11 (64 bits)
- `PuzzleMaker-Setup-x86_64.exe`: instalador para el usuario actual (no pide permisos de administrador).
- `PuzzleMaker-portable-x86_64.zip`: sin instalar; descomprimir todo y abrir `PuzzleMaker.exe`.

Windows SmartScreen va a avisar porque no está firmado: «Más información» → «Ejecutar de todas formas». Si algo falla, adjuntar `%LOCALAPPDATA%\PuzzleMaker\puzzle.log` en un issue.

## Linux (Flatpak, x86_64 y aarch64)
```
flatpak install --user PuzzleMaker-x86_64.flatpak     # o aarch64
flatpak run io.github.fschpp.PuzzleMaker
```
Hace falta tener Flatpak y el repositorio Flathub (para el runtime de GNOME).

---
`SHA256SUMS-*.txt` permite verificar las descargas. Licencia GPL-3.0-or-later. Construido desde el commit `{{COMMIT}}`.
