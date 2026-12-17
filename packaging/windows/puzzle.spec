# PyInstaller (modo carpeta), desde la raíz del repo en una consola MSYS2 UCRT64:
#   python -m PyInstaller --noconfirm packaging/windows/puzzle.spec
import os

AQUI = SPECPATH
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))

a = Analysis(
    [os.path.join(RAIZ, "packaging", "lanzador.py")],
    pathex=[RAIZ],
    datas=[(os.path.join(AQUI, "puzzle.ico"), "."), (os.path.join(RAIZ, "LICENSE"), ".")],
    hiddenimports=["puzzle_core", "puzzle_transfer", "cairo", "gi._gi_cairo"],
    hooksconfig={"gi": {"module-versions": {"Gtk": "3.0", "Gdk": "3.0"}, "icons": ["Adwaita", "hicolor"],
                        "themes": ["Adwaita"], "languages": ["es", "en", "pt", "pt_BR"]}},
    excludes=["tkinter", "matplotlib", "pytest", "trimesh", "scipy"],
)
exe = EXE(PYZ(a.pure), a.scripts, [("X utf8", None, "OPTION")], exclude_binaries=True,
          name="PuzzleMaker", console=False, upx=False, icon=os.path.join(AQUI, "puzzle.ico"))
COLLECT(exe, a.binaries, a.datas, upx=False, name="PuzzleMaker")
