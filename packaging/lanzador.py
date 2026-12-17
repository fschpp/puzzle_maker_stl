#!/usr/bin/env python3
"""Punto de entrada de los paquetes (Flatpak y Windows).

  puzzle-maker                        abre la ventana
  puzzle-maker --autoprueba CARPETA   prueba el paquete (lo usa CI); deja CARPETA/informe.txt

La autoprueba exporta un rompecabezas completo y además abre la ventana, carga una imagen y
comprueba que se dibuje la hoja: así se detectan bibliotecas, tipografías o datos de GTK faltantes.
"""
import os
import sys
import traceback

APP_ID = "io.github.fschpp.PuzzleMaker"


def preparar_windows():
    """Idioma del sistema (Windows no define LANG) y registro a archivo (el .exe no tiene consola)."""
    if not any(os.environ.get(v) for v in ("LC_ALL", "LC_MESSAGES", "LANG")):
        import ctypes, locale
        code = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage())
        if code:
            os.environ["LANG"] = code
    if sys.stdout is None or sys.stderr is None:
        base = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "PuzzleMaker")
        os.makedirs(base, exist_ok=True)
        log = open(os.path.join(base, "puzzle.log"), "w", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def preparar_gtk():
    """Nombre del programa (para que el escritorio asocie el ícono) e ícono de las ventanas."""
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import GLib
    GLib.set_prgname(APP_ID)                          # antes de inicializar GTK
    from gi.repository import Gtk
    ico = os.path.join(getattr(sys, "_MEIPASS", ""), "puzzle.ico")
    if os.path.isfile(ico):
        Gtk.Window.set_default_icon_from_file(ico)
    else:
        Gtk.Window.set_default_icon_name(APP_ID)


def probar_motor(carpeta):
    import shapely
    from PIL import Image, ImageDraw
    import puzzle_core as core

    assert hasattr(shapely, "constrained_delaunay_triangles"), f"shapely {shapely.__version__} < 2.1"
    img = Image.new("RGB", (400, 400), "white")
    ImageDraw.Draw(img).ellipse((40, 40, 360, 360), fill=(40, 90, 200))
    png = os.path.join(carpeta, "prueba.png")
    img.save(png)
    cfg = core.Setup()
    params = dict(cols=3, rows=3, side=30, clear=core.CLEAR, seed=1, straight=False)
    plan = core.Planner().build(img, None, params, cfg)
    core.export(carpeta, plan["sheets"], plan["ids"], plan["src"], plan["m"], 2,
                dict(number=True, map=True, frame=True, tray=True, dims=plan["dims"][:4], setup=cfg))
    for nombre in ("1_marcas.3mf", "2_banda.3mf", "3_piezas.3mf", "4_marco.3mf",
                   "pelicula.pdf", "mapa_armado.pdf", "posiciones.txt"):
        assert os.path.getsize(os.path.join(carpeta, nombre)) > 0, nombre
    return png


def probar_ventana(png):
    from gi.repository import GLib, Gtk
    import puzzle_transfer

    visto = {}

    def arbol(w):
        yield w
        if isinstance(w, Gtk.Container):
            for h in w.get_children():
                yield from arbol(h)

    def buscar(tipo):
        return [w for v in Gtk.Window.list_toplevels() if v.get_visible()
                for w in arbol(v) if isinstance(w, tipo)]

    def elegir():
        buscar(Gtk.FileChooserButton)[0].set_filename(png)

    def cargar():
        buscar(Gtk.FileChooserButton)[0].emit("file-set")

    def revisar():
        try:
            visto["hoja"] = any(" 1/" in (f.get_label() or "") for f in buscar(Gtk.Frame))
            dlg = Gtk.FileChooserDialog(title="x", action=Gtk.FileChooserAction.SELECT_FOLDER)
            dlg.show()                                # necesita los esquemas de GSettings
            dlg.destroy()
            visto["dialogo"] = True
        finally:
            Gtk.main_quit()

    for ms, paso in ((1000, elegir), (3000, cargar), (6000, revisar)):
        GLib.timeout_add(ms, lambda p=paso: p() and False)
    GLib.timeout_add(30000, Gtk.main_quit)            # por si algo se cuelga
    puzzle_transfer.gui()
    assert visto.get("hoja"), "la ventana no llegó a mostrar la hoja"
    assert visto.get("dialogo"), "no se pudo abrir el diálogo de carpetas"


def autoprueba(carpeta):
    os.makedirs(carpeta, exist_ok=True)
    errores = []
    # las excepciones dentro de callbacks de GTK no cortan el programa: hay que juntarlas
    sys.excepthook = lambda *e: errores.append("".join(traceback.format_exception(*e)))
    try:
        preparar_gtk()
        probar_ventana(probar_motor(carpeta))
    except BaseException:
        errores.append(traceback.format_exc())
    texto = "\n".join(errores) if errores else "autoprueba: bien"
    with open(os.path.join(carpeta, "informe.txt"), "w", encoding="utf-8") as f:
        f.write(texto + "\n")
    print(texto)
    return 1 if errores else 0


def main():
    if sys.platform == "win32":
        preparar_windows()
    if len(sys.argv) == 3 and sys.argv[1] == "--autoprueba":
        return autoprueba(sys.argv[2])
    preparar_gtk()
    import puzzle_transfer
    puzzle_transfer.gui()
    return 0


if __name__ == "__main__":
    if not getattr(sys, "frozen", False):             # instalado como script: los módulos van al lado
        aqui = os.path.dirname(os.path.realpath(__file__))
        sys.path[:0] = [aqui, os.path.dirname(aqui)]  # Flatpak / corrido desde el repo
    sys.exit(main())
