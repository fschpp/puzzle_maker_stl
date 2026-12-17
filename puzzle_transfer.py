#!/usr/bin/env python3
"""Rompecabezas con dibujo por transferencia de tóner (GTK3).
pip install shapely numpy Pillow
(+ PyGObject y pycairo; en Debian/Ubuntu: apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0)
Uso: python3 puzzle_transfer.py            (interfaz)

El motor está en puzzle_core.py (compartido con la versión web); este archivo es solo la interfaz.

- Por defecto se usa la imagen completa, sin recortar: la grilla se reparte sobre
  toda la imagen y el alto de la pieza sale de ella (no se deforma nada).
- "Recortar" muestra un rectángulo sobre la imagen completa: se arrastra para
  moverlo y se redimensiona arrastrando las esquinas (o con la rueda). Con
  "Proporción libre" toma cualquier forma (las piezas se adaptan); sin ella
  mantiene la proporción columnas:filas, o sea piezas cuadradas.
- "Bordes rectos": lados rectos y esquinas sin irregularidad, solo la pestaña es curva.
- Si las piezas no entran en una cama, se reparten en varias hojas.
- Holgura configurable, "Pieza de prueba" (3 piezas vecinas para calibrar), mapa de armado
  (mapa_armado.pdf), ajustes de imagen, marco/bandeja (4_marco.3mf), guardar/abrir proyecto
  (.json) y exportación en segundo plano con barra de progreso.
- Idiomas: español, inglés y portugués (selector arriba del panel). Se guarda en
  ~/.config/puzzle_transfer.json; la primera vez toma el idioma del sistema.
"""
import os, threading
import random

import puzzle_core as core
from puzzle_core import (PRINTERS, PAPERS, CLEAR, LANGS, PROJECT_SPINS, Setup, Planner, t, pname,
                         set_lang, load_lang, save_lang, sheet_preview, test_layout, export,
                         project_save, project_load)
from PIL import Image, ImageOps


def gui():
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gtk, Gdk, GdkPixbuf, GLib
    import cairo

    set_lang(load_lang())
    win = Gtk.Window(border_width=10)
    win.set_default_size(1280, 800)
    root = Gtk.Box(spacing=12)
    side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, border_width=4)
    status = Gtk.Label(wrap=True, max_width_chars=30, xalign=0)
    progress = Gtk.ProgressBar(show_text=True, no_show_all=True)
    chooser = Gtk.FileChooserButton()
    spins = {}
    state = {}
    planner = Planner()
    tr_items, tr_tips = [], []      # widgets y sus claves de traducción (se refrescan al cambiar de idioma)

    def reg(w, key, kind="label"):
        tr_items.append((w, key, kind))
        return w

    def tip(w, key):
        tr_tips.append((w, key))
        return w

    # Selector de idioma (rotulado en dos idiomas a propósito, para poder encontrarlo siempre)
    lang_row = Gtk.Box(spacing=6)
    lang_row.pack_start(Gtk.Label(label="Idioma / Language", xalign=0), True, True, 0)
    lang_cb = Gtk.ComboBoxText()
    for code, name_ in LANGS:
        lang_cb.append(code, name_)
    lang_cb.set_active_id(core.LANG)
    lang_row.pack_start(lang_cb, False, False, 0)
    side.pack_start(lang_row, False, False, 0)
    side.pack_start(chooser, False, False, 0)

    # Cada sección es un Gtk.Expander; los widgets nuevos se agregan a su caja interior
    cur = {"box": side}

    def add_spin(key, val, lo, hi, step=1, digits=0):
        cur["box"].pack_start(reg(Gtk.Label(xalign=0), key), False, False, 0)
        spins[key] = Gtk.SpinButton.new_with_range(lo, hi, step)
        spins[key].set_digits(digits)
        spins[key].set_value(val)
        cur["box"].pack_start(spins[key], False, False, 0)

    def add_check(key, active=False, tip_key=None, sensitive=True):
        c = reg(Gtk.CheckButton(active=active, sensitive=sensitive), key, "button")
        if tip_key:
            tip(c, tip_key)
        cur["box"].pack_start(c, False, False, 0)
        return c

    def add_button(key, sensitive=True, tip_key=None):
        b = reg(Gtk.Button(sensitive=sensitive), key, "button")
        if tip_key:
            tip(b, tip_key)
        cur["box"].pack_start(b, False, False, 0)
        return b

    def section(key, expanded=False):
        exp = reg(Gtk.Expander(use_markup=True, expanded=expanded), key, "expander")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                        margin_start=8, margin_top=4, margin_bottom=6)
        exp.add(inner)
        side.pack_start(exp, False, False, 2)
        cur["box"] = inner

    section("sec_printer")
    cur["box"].pack_start(reg(Gtk.Label(xalign=0), "lbl_printer"), False, False, 0)
    printer_cb = Gtk.ComboBoxText()               # las listas se llenan en fill_combos()
    cur["box"].pack_start(printer_cb, False, False, 0)
    add_spin("sp_bed_w", 256, 60, 1000, 1, 1)
    add_spin("sp_bed_d", 256, 60, 1000, 1, 1)
    cur["box"].pack_start(reg(Gtk.Label(xalign=0), "lbl_paper"), False, False, 0)
    paper_cb = Gtk.ComboBoxText()
    cur["box"].pack_start(paper_cb, False, False, 0)
    add_spin("sp_paper_w", 210, 50, 1000, 1, 1)
    add_spin("sp_paper_h", 297, 50, 1000, 1, 1)
    swap_btn = add_button("btn_swap")
    film_info = Gtk.Label(wrap=True, max_width_chars=30, xalign=0)
    cur["box"].pack_start(film_info, False, False, 2)
    section("sec_puzzle", True)

    square = add_button("btn_square", False)
    add_spin("sp_cols", 4, 1, 10)
    add_spin("sp_rows", 4, 1, 10)
    add_spin("sp_side", 30, 18, 90)
    add_spin("sp_thick", 2, 1, 6)
    add_spin("sp_seed", random.randint(1, 999), 1, 999)
    shuffle = add_button("btn_shuffle")
    shuffle.connect("clicked", lambda *_: spins["sp_seed"].set_value(random.randint(1, 999)))
    straight_chk = add_check("chk_straight")
    crop_chk = add_check("chk_crop")
    free_chk = add_check("chk_free", active=True, sensitive=False)

    section("sec_clear")
    add_spin("sp_clear", CLEAR, 0, 0.6, 0.01, 2)
    tip(spins["sp_clear"], "tip_clear")
    test_btn = add_button("btn_test", False, "tip_test")

    section("sec_image")
    add_spin("sp_bright", 100, 20, 250, 5)
    add_spin("sp_contrast", 100, 20, 300, 5)
    add_spin("sp_sat", 100, 0, 300, 5)
    bw_chk = add_check("chk_bw")

    section("sec_output", True)
    num_chk = add_check("chk_num", tip_key="tip_num")
    frame_chk = add_check("chk_frame", active=True)
    tray_chk = add_check("chk_tray", active=True)
    only_chk = add_check("chk_only", tip_key="tip_only")
    cur["box"].pack_start(reg(Gtk.Label(xalign=0), "lbl_sheet"), False, False, 0)
    sheet_spin = Gtk.SpinButton.new_with_range(1, 1, 1)
    sheet_spin.set_sensitive(False)
    cur["box"].pack_start(sheet_spin, False, False, 0)
    button = add_button("btn_export", False)

    section("sec_project")
    save_btn = add_button("btn_save", False)
    open_btn = add_button("btn_open")

    scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
    scroll.set_size_request(270, -1)
    scroll.add(side)
    side_outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    side_outer.pack_start(scroll, True, True, 0)
    side_outer.pack_start(progress, False, False, 0)
    side_outer.pack_start(status, False, False, 0)

    # Los dos paneles ocupan siempre su espacio, haya o no imagen cargada
    src_area = Gtk.DrawingArea(hexpand=True, vexpand=True)
    sheet_area = Gtk.DrawingArea(hexpand=True, vexpand=True)
    src_area.set_size_request(360, 500)
    sheet_area.set_size_request(360, 500)
    src_frame = reg(Gtk.Frame(), "frame_src", "button")
    src_frame.add(src_area)
    sheet_frame = Gtk.Frame(label=t("frame_sheet"))
    sheet_frame.add(sheet_area)
    views = Gtk.Box(spacing=12, homogeneous=True)
    views.pack_start(src_frame, True, True, 0)
    views.pack_start(sheet_frame, True, True, 0)

    def crop_on():
        return crop_chk.get_active()

    def to_pixbuf(im):
        im = im.convert("RGB")
        return GdkPixbuf.Pixbuf.new_from_bytes(
            GLib.Bytes.new(im.tobytes()), GdkPixbuf.Colorspace.RGB, False, 8,
            im.width, im.height, im.width*3)

    # ---- rectángulo de recorte (coordenadas en px de la imagen original)
    def crop_free():
        return free_chk.get_active()

    def fit_aspect(r, asp):
        """Achica el rectángulo r (alrededor de su centro) a la proporción asp."""
        x0, y0, x1, y1 = r
        w, h = x1-x0, y1-y0
        cx, cy = (x0+x1)/2, (y0+y1)/2
        if w/h > asp:
            w = h*asp
        else:
            h = w/asp
        return cx-w/2, cy-h/2, cx+w/2, cy+h/2

    def crop_rect():
        iw, ih = state["img"].size
        r = state.get("crop") or (0, 0, iw, ih)
        if not crop_free():                           # proporción bloqueada: columnas:filas
            r = fit_aspect(r, spins["sp_cols"].get_value() / spins["sp_rows"].get_value())
        state["crop"] = r
        return r

    def placeholder(area, cr, text):
        W, H = area.get_allocated_width(), area.get_allocated_height()
        cr.set_source_rgb(.55, .55, .55)
        cr.set_font_size(15)
        xb, yb, tw, th = cr.text_extents(text)[:4]
        cr.move_to((W-tw)/2 - xb, (H-th)/2 - yb)
        cr.show_text(text)

    def draw_src(area, cr):
        if state.get("img") is None:
            placeholder(area, cr, t("pick_image"))
            return False
        W, H = area.get_allocated_width(), area.get_allocated_height()
        iw, ih = state["img"].size
        k = min(W/iw, H/ih)
        ox, oy = (W-iw*k)/2, (H-ih*k)/2
        state["view"] = (k, ox, oy)
        pix = state["thumb"]
        cr.translate(ox, oy)
        cr.scale(k, k)
        cr.save()
        cr.scale(iw/pix.get_width(), ih/pix.get_height())
        Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0)
        cr.paint()
        cr.restore()
        if crop_on():
            x0, y0, x1, y1 = crop_rect()
            cr.set_source_rgba(0, 0, 0, .55)                  # oscurecer lo que queda afuera
            cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            cr.rectangle(0, 0, iw, ih)
            cr.rectangle(x0, y0, x1-x0, y1-y0)
            cr.fill()
            cr.set_source_rgb(1, 1, 1)
            cr.set_line_width(2/k)
            cr.rectangle(x0, y0, x1-x0, y1-y0)
            cr.stroke()
            cr.set_source_rgb(0, 0, 0)
            cr.set_line_width(1/k)
            cr.set_dash([6/k, 6/k])
            cr.rectangle(x0, y0, x1-x0, y1-y0)
            cr.stroke()
            cr.set_dash([])
            hs = 5/k                                          # asas de las esquinas
            for hx, hy in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
                cr.rectangle(hx-hs, hy-hs, 2*hs, 2*hs)
                cr.set_source_rgb(1, 1, 1)
                cr.fill_preserve()
                cr.set_source_rgb(0, 0, 0)
                cr.set_line_width(1/k)
                cr.stroke()
        return False

    def draw_sheet(area, cr):
        pix = state.get("sheet_pix")
        if pix is None:
            placeholder(area, cr, t("ph_sheet"))
            return False
        W, H = area.get_allocated_width(), area.get_allocated_height()
        pw, ph = pix.get_width(), pix.get_height()
        k = min(W/pw, H/ph)
        cr.translate((W-pw*k)/2, (H-ph*k)/2)
        cr.scale(k, k)
        Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0)
        cr.paint()
        return False

    src_area.connect("draw", draw_src)
    sheet_area.connect("draw", draw_sheet)

    # ---- mouse sobre la imagen: arrastrar mueve el rectángulo, la rueda lo achica/agranda
    src_area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                        | Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.SCROLL_MASK
                        | Gdk.EventMask.SMOOTH_SCROLL_MASK)

    def to_img(ev):
        k, ox, oy = state["view"]
        return (ev.x-ox)/k, (ev.y-oy)/k

    def on_press(w, ev):
        if state.get("busy") or state.get("img") is None or not crop_on() or "view" not in state:
            return False
        iw, ih = state["img"].size
        x, y = to_img(ev)
        x0, y0, x1, y1 = crop_rect()
        tol = 12/state["view"][0]
        for hx, hy, ax, ay in ((x0, y0, x1, y1), (x1, y0, x0, y1),
                               (x0, y1, x1, y0), (x1, y1, x0, y0)):
            if abs(x-hx) <= tol and abs(y-hy) <= tol:     # esquina: redimensionar
                state["drag"] = ("resize", ax, ay)
                return True
        w_, h_ = x1-x0, y1-y0
        if not (x0 <= x <= x1 and y0 <= y <= y1):     # clic afuera: centrar ahí
            x0 = min(max(x - w_/2, 0), iw - w_)
            y0 = min(max(y - h_/2, 0), ih - h_)
            state["crop"] = (x0, y0, x0+w_, y0+h_)
        state["drag"] = ("move", x-x0, y-y0)
        src_area.queue_draw()
        return True

    def on_motion(w, ev):
        if "drag" not in state or "view" not in state:
            return False
        iw, ih = state["img"].size
        x, y = to_img(ev)
        x, y = min(max(x, 0), iw), min(max(y, 0), ih)
        d = state["drag"]
        if d[0] == "move":
            x0, y0, x1, y1 = state["crop"]
            nx = min(max(x - d[1], 0), iw - (x1-x0))
            ny = min(max(y - d[2], 0), ih - (y1-y0))
            state["crop"] = (nx, ny, nx + x1-x0, ny + y1-y0)
        else:                                         # redimensionar con la esquina opuesta fija
            _, ax, ay = d
            sx = 1 if x >= ax else -1
            sy = 1 if y >= ay else -1
            avail_w = (iw-ax) if sx > 0 else ax
            avail_h = (ih-ay) if sy > 0 else ay
            mw, mh = .05*iw, .05*ih
            if crop_free():
                w_ = min(max(abs(x-ax), mw), avail_w)
                h_ = min(max(abs(y-ay), mh), avail_h)
            else:                                     # mantiene columnas:filas
                asp = spins["sp_cols"].get_value() / spins["sp_rows"].get_value()
                w_ = min(max(abs(x-ax), abs(y-ay)*asp, mw, mh*asp), avail_w, avail_h*asp)
                h_ = w_/asp
            state["crop"] = (min(ax, ax+sx*w_), min(ay, ay+sy*h_),
                             max(ax, ax+sx*w_), max(ay, ay+sy*h_))
        src_area.queue_draw()
        return True

    def on_release(w, ev):
        if state.pop("drag", None) is not None:
            recompute()
        return True

    def on_scroll(w, ev):
        if state.get("busy") or state.get("img") is None or not crop_on():
            return False
        iw, ih = state["img"].size
        up = ev.direction == Gdk.ScrollDirection.UP or (
            ev.direction == Gdk.ScrollDirection.SMOOTH and ev.delta_y < 0)
        x0, y0, x1, y1 = crop_rect()
        cx, cy = (x0+x1)/2, (y0+y1)/2
        f = .95 if up else 1.05                       # rueda: achica/agranda manteniendo la forma
        w_, h_ = (x1-x0)*f, (y1-y0)*f
        k = min(1, iw/w_, ih/h_)
        w_, h_ = w_*k, h_*k
        k = max(1, .05*iw/w_, .05*ih/h_)
        w_, h_ = w_*k, h_*k
        cx, cy = min(max(cx, w_/2), iw-w_/2), min(max(cy, h_/2), ih-h_/2)
        state["crop"] = (cx-w_/2, cy-h_/2, cx+w_/2, cy+h_/2)
        recompute()
        return True

    src_area.connect("button-press-event", on_press)
    src_area.connect("motion-notify-event", on_motion)
    src_area.connect("button-release-event", on_release)
    src_area.connect("scroll-event", on_scroll)

    # ---- cálculo y vista previa
    def reset_views():
        for k in ("sheets", "src", "sheet_pix"):
            state.pop(k, None)
        button.set_sensitive(False)
        test_btn.set_sensitive(False)
        sheet_spin.set_sensitive(False)
        sheet_frame.set_label(t("frame_sheet"))
        src_area.queue_draw()
        sheet_area.queue_draw()

    def show_sheet():
        n = len(state["sheets"])
        k = min(int(sheet_spin.get_value()), n)
        im = sheet_preview(state, k, num_chk.get_active())
        state["sheet_pix"] = to_pixbuf(im)
        sheet_frame.set_label(t("frame_sheet_k", k=k, n=n))
        status.set_text(f"{state['info']}\n{t('sheets_many' if n > 1 else 'sheets_one', n=n)}")
        sheet_area.queue_draw()

    DIMS = ((printer_cb, PRINTERS, "sp_bed_w", "sp_bed_d"),
            (paper_cb, PAPERS, "sp_paper_w", "sp_paper_h"))

    def fill_combos():
        """Llena las listas de impresoras y papeles (los papeles con nombre traducido)."""
        state["syncing"] = True
        for cb, presets, a, b in DIMS:
            cb.remove_all()
            for p in presets:
                cb.append_text(pname(p[0]))
            cb.append_text(t("custom"))
        state["syncing"] = False
        sync_combos()

    def apply_lang():
        """Aplica el idioma activo a todos los textos de la interfaz."""
        win.set_title(t("win_title"))
        chooser.set_title(t("chooser_title"))
        for w, key, kind in tr_items:
            txt_ = t(key)
            if kind == "label":
                w.set_text(txt_)
            elif kind == "expander":
                w.set_label(f"<b>{txt_}</b>")
            else:
                w.set_label(txt_)
        for w, key in tr_tips:
            w.set_tooltip_text(t(key))
        fill_combos()
        src_area.queue_draw()
        sheet_area.queue_draw()

    def on_lang(cb):
        code = cb.get_active_id()
        if code and code != core.LANG:
            set_lang(code)
            save_lang(code)
            apply_lang()
            recompute()                               # refresca estado, información y vista

    def sync_combos():
        """Muestra el nombre del preset que coincide con las medidas, o «Personalizada»."""
        state["syncing"] = True
        for cb, presets, a, b in DIMS:
            w, d = spins[a].get_value(), spins[b].get_value()
            cb.set_active(next((k for k, p in enumerate(presets)
                                if abs(p[1]-w) < .05 and abs(p[2]-d) < .05), len(presets)))
        state["syncing"] = False

    def on_preset(cb, presets, a, b):
        k = cb.get_active()
        if state.get("syncing") or k < 0 or k >= len(presets):   # «Personalizada»: no cambia nada
            return
        state["syncing"] = True
        spins[a].set_value(presets[k][1])
        spins[b].set_value(presets[k][2])
        state["syncing"] = False
        recompute()

    def on_swap(_):
        a, b = spins["sp_paper_w"], spins["sp_paper_h"]
        w, h = a.get_value(), b.get_value()
        state["syncing"] = True
        a.set_value(h)
        b.set_value(w)
        state["syncing"] = False
        sync_combos()
        recompute()

    def recompute(*_):
        if state.get("noloop") or state.get("syncing"):
            return
        reset_views()
        has = state.get("img") is not None
        save_btn.set_sensitive(has)
        square.set_sensitive(has and (not crop_on() or crop_free()))
        try:
            cfg = Setup(spins["sp_bed_w"].get_value(), spins["sp_bed_d"].get_value(),
                        spins["sp_paper_w"].get_value(), spins["sp_paper_h"].get_value())
        except ValueError as e:
            film_info.set_text(str(e))
            status.set_text(str(e))
            return
        film_info.set_text(cfg.info())
        if not has:
            status.set_text(t("pick_image"))
            return
        iw, ih = state["img"].size
        params = dict(cols=spins["sp_cols"].get_value(), rows=spins["sp_rows"].get_value(),
                      side=spins["sp_side"].get_value(), clear=spins["sp_clear"].get_value(),
                      seed=spins["sp_seed"].get_value(), straight=straight_chk.get_active(),
                      bright=spins["sp_bright"].get_value(), contrast=spins["sp_contrast"].get_value(),
                      sat=spins["sp_sat"].get_value(), bw=bw_chk.get_active())
        try:
            plan = planner.build(state["img"], crop_rect() if crop_on() else None, params, cfg)
        except Exception as e:
            status.set_text(str(e))
            return
        state.update(plan)
        sheets = plan["sheets"]
        state["lock"] = True
        sheet_spin.set_range(1, len(sheets))
        state["lock"] = False
        sheet_spin.set_sensitive(len(sheets) > 1)
        show_sheet()
        button.set_sensitive(True)
        test_btn.set_sensitive(True)

    def load(*_, crop=None):
        for k in ("img", "thumb", "view", "drag"):
            state.pop(k, None)
        reset_views()
        path = chooser.get_filename()
        if not path:
            status.set_text(t("pick_image"))
            return
        try:
            img = ImageOps.exif_transpose(Image.open(path))
            if img.mode in ("RGBA", "LA", "P"):       # transparencia -> fondo blanco
                img = img.convert("RGBA")
                bg = Image.new("RGB", img.size, "white")
                bg.paste(img, mask=img.getchannel("A"))
                img = bg
            img = img.convert("RGB")
        except Exception as e:
            status.set_text(t("err_open_img", e=e))
            return
        thumb = img.copy()
        thumb.thumbnail((1400, 1400))
        state.update(img=img, thumb=to_pixbuf(thumb), path=path,
                     crop=crop or (0, 0, img.width, img.height))
        recompute()

    def on_square(_):
        if state.get("img") is None or (crop_on() and not crop_free()):
            return
        iw, ih = state["img"].size
        x0, y0, x1, y1 = crop_rect() if crop_on() else (0, 0, iw, ih)
        spins["sp_rows"].set_value(max(1, round(spins["sp_cols"].get_value() * (y1-y0)/(x1-x0))))

    def on_crop_toggle(*_):
        free_chk.set_sensitive(crop_on())
        recompute()

    def ask_folder():
        dlg = Gtk.FileChooserDialog(title=t("dlg_out"), transient_for=win,
                                    action=Gtk.FileChooserAction.SELECT_FOLDER)
        dlg.add_buttons(t("dlg_cancel"), Gtk.ResponseType.CANCEL, t("dlg_save"), Gtk.ResponseType.OK)
        folder = dlg.get_filename() if dlg.run() == Gtk.ResponseType.OK else None
        dlg.destroy()
        return folder

    def set_busy(b):
        state["busy"] = b
        scroll.set_sensitive(not b)
        lang_cb.set_sensitive(not b)
        progress.set_visible(b)

    def start_export(folder, sheets, ids, only, opts, done_msg):
        """Exporta en un hilo aparte; la interfaz sigue viva y muestra el avance."""
        src, m = state["src"], state["m"]
        thick = spins["sp_thick"].get_value()
        set_busy(True)
        progress.set_fraction(0)
        progress.set_text(t("prog_prep"))
        status.set_text(t("st_exporting"))

        def on_prog(frac, text):
            progress.set_fraction(min(frac, 1.0))
            progress.set_text(text)
            return False

        def on_done(err, notes):
            set_busy(False)
            status.set_text(t("err_prefix", e=err) if err else "\n".join([done_msg] + notes))
            return False

        def worker():
            err, notes = None, []
            try:
                notes = export(folder, sheets, ids, src, m, thick, opts,
                               lambda f, t: GLib.idle_add(on_prog, f, t), only)
            except Exception as e:
                err = e
            GLib.idle_add(on_done, err, notes)

        threading.Thread(target=worker, daemon=True).start()

    def export_opts(full):
        cols, rows, cw, ch, clear = state["dims"]
        return dict(number=num_chk.get_active(), map=full, frame=full and frame_chk.get_active(),
                    tray=tray_chk.get_active(), dims=(cols, rows, cw, ch),
                    setup=state["cfg"])

    def on_export(_):
        if "sheets" not in state:
            return
        folder = ask_folder()
        if not folder:
            return
        n = len(state["sheets"])
        only = {min(int(sheet_spin.get_value()), n)} if only_chk.get_active() else None
        what = t("what_sheet", k=min(only)) if only else t("what_sheets", n=n)
        start_export(folder, state["sheets"], state["ids"], only, export_opts(True),
                     t("done_export", what=what))

    def on_test(_):
        if "sheets" not in state:
            return
        folder = ask_folder()
        if not folder:
            return
        sub = os.path.join(folder, "prueba")
        os.makedirs(sub, exist_ok=True)
        cols, rows, cw, ch, clear = state["dims"]
        sheets, ids = test_layout(cols, rows, cw, ch, int(spins["sp_seed"].get_value()),
                                  straight_chk.get_active(), clear, state["cfg"])
        start_export(sub, sheets, ids, None, export_opts(False),
                     t("done_test", n=len(sheets[0]), c=clear))

    def file_dialog(title, action, button_label):
        dlg = Gtk.FileChooserDialog(title=title, transient_for=win, action=action)
        dlg.add_buttons(t("dlg_cancel"), Gtk.ResponseType.CANCEL, button_label, Gtk.ResponseType.OK)
        flt = Gtk.FileFilter()
        flt.set_name(t("flt_proj"))
        flt.add_pattern("*.json")
        dlg.add_filter(flt)
        if action == Gtk.FileChooserAction.SAVE:
            dlg.set_do_overwrite_confirmation(True)
            dlg.set_current_name("puzzle.json")
        path = dlg.get_filename() if dlg.run() == Gtk.ResponseType.OK else None
        dlg.destroy()
        return path

    def on_save_project(_):
        if state.get("img") is None:
            return
        path = file_dialog(t("dlg_save_proj"), Gtk.FileChooserAction.SAVE, t("dlg_save"))
        if not path:
            return
        img = state["path"]
        data = {"version": 1, "imagen": img,
                "imagen_rel": os.path.relpath(img, os.path.dirname(os.path.abspath(path))),
                "recorte": list(state["crop"]) if state.get("crop") else None,
                "recorte_activo": crop_on(), "proporcion_libre": crop_free(),
                "bordes_rectos": straight_chk.get_active(), "blanco_negro": bw_chk.get_active(),
                "numerar_pelicula": num_chk.get_active(), "marco": frame_chk.get_active(),
                "marco_con_fondo": tray_chk.get_active(),
                "impresora": printer_cb.get_active_text(), "papel": paper_cb.get_active_text()}
        data.update({key: spins[name].get_value() for name, key in PROJECT_SPINS.items()})
        try:
            project_save(path, data)
            status.set_text(t("msg_saved", name=os.path.basename(path)))
        except Exception as e:
            status.set_text(t("err_save", e=e))

    def on_open_project(_):
        path = file_dialog(t("dlg_open_proj"), Gtk.FileChooserAction.OPEN, t("dlg_open"))
        if not path:
            return
        try:
            d = project_load(path)
            base = os.path.dirname(os.path.abspath(path))
            cands = [d.get("imagen", ""), os.path.join(base, d.get("imagen_rel", ""))]
            img = next((c for c in cands if c and os.path.isfile(c)), None)
            if img is None:
                raise FileNotFoundError(t("err_no_img", name=os.path.basename(cands[0])))
        except Exception as e:
            status.set_text(t("err_open_proj", e=e))
            return
        state["noloop"] = True                        # no recalcular mientras se cargan los valores
        for name, key in PROJECT_SPINS.items():
            if key in d:
                spins[name].set_value(d[key])
        for chk, key in ((straight_chk, "bordes_rectos"), (bw_chk, "blanco_negro"),
                         (num_chk, "numerar_pelicula"), (frame_chk, "marco"),
                         (tray_chk, "marco_con_fondo"), (crop_chk, "recorte_activo"),
                         (free_chk, "proporcion_libre")):
            if key in d:
                chk.set_active(bool(d[key]))
        free_chk.set_sensitive(crop_on())
        sync_combos()
        state["noloop"] = False
        chooser.set_filename(img)
        load(crop=tuple(d["recorte"]) if d.get("recorte") else None)

    chooser.connect("file-set", load)
    for s in spins.values():
        s.connect("value-changed", recompute)
    sheet_spin.connect("value-changed",
                       lambda *_: None if state.get("lock") or "sheets" not in state else show_sheet())
    square.connect("clicked", on_square)
    crop_chk.connect("toggled", on_crop_toggle)
    straight_chk.connect("toggled", recompute)
    free_chk.connect("toggled", recompute)
    for cb, presets, a, b in DIMS:
        cb.connect("changed", on_preset, presets, a, b)
        for name in (a, b):
            spins[name].connect("value-changed", lambda *_: None if state.get("syncing") else sync_combos())
    swap_btn.connect("clicked", on_swap)
    apply_lang()
    lang_cb.connect("changed", on_lang)
    recompute()                                   # muestra el área útil desde el arranque
    button.connect("clicked", on_export)
    test_btn.connect("clicked", on_test)
    save_btn.connect("clicked", on_save_project)
    open_btn.connect("clicked", on_open_project)
    bw_chk.connect("toggled", recompute)
    num_chk.connect("toggled", recompute)
    root.pack_start(side_outer, False, False, 0)
    root.pack_start(views, True, True, 0)
    win.add(root)
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()

if __name__ == "__main__":
    gui()
