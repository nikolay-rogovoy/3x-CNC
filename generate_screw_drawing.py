#!/usr/bin/env python3
"""Чертёж валов ШВП 1605 C7 под опоры BK12/BF12 (DXF для LibreCAD, A1, M 1:1).

Три исполнения:
  Y (поз. 9)  L1* = 406 мм, 2 шт.;
  X (поз. 20) L1* = 506 мм, 1 шт.;
  Z (поз. 23) L1* = 215 мм, 1 шт.

Обработка концов принята по стандартному чертежу BK12-BF12 для ШВП 1605:
  BK12 (привод/муфта): D10h9(0/-0.036) x15; M12x1 x13;
                       D12h8(0/-0.027) x29 для X/Y, x42 для Z.
  BF12 (свободный):    D10h8(0/-0.022) x8; D9.5(-0.058), канавка b=1.2(+0.06);
                       общая длина конца 12, включая канавку.

Запуск: ~/.venvs/cad/bin/python generate_screw_drawing.py
"""
from pathlib import Path
import ezdxf
from ezdxf.enums import TextEntityAlignment
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from generate_drawing import (
    BF_BEARING_W, BK_SEAT, BK_STUB, BK_THREAD, SCREW_X, SCREW_X_L,
    SCREW_Y, SCREW_Y_L, X_BF_SHOULDER, Y_BF_SHOULDER, Z_BK_SEAT,
)

OUT = Path(__file__).resolve().parent / "чертёж-швп"

W, H = 841.0, 594.0          # лист A1, мм
TH = 3.5                     # основной текст
TS = 2.5                     # мелкий текст
DIMTXT = 2.8

SHAFTS = [
    # (имя, позиция, L1*, кол-во, длина конца BF12, длина шейки BK12)
    ("Y", "9", SCREW_Y_L, 2, Y_BF_SHOULDER - SCREW_Y[0], BK_SEAT),
    ("X", "20", SCREW_X_L, 1, X_BF_SHOULDER - SCREW_X[0], BK_SEAT),
    ("Z", "23", 215.0, 1, 0, Z_BK_SEAT),
]

TRANSLIT = dict(zip("абвгдезиклмнопрстуфхцыэ",
                    "abvgdeziklmnoprstufhcye"))
TRANSLIT.update({
    "ё": "e", "ж": "zh", "й": "j", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ь": "", "ю": "yu", "я": "ya",
})
SYMBOLS = {
    "×": "x", "≈": "~", "≤": "<=", "≥": ">=", "±": "+-", "·": "*",
    "–": "-", "—": "-", "Ø": "D", "⌀": "D", "°": "deg", "№": "No",
}


def lat(s):
    """Все надписи — латиницей и только в ASCII (как в остальных чертежах)."""
    out = []
    for i, ch in enumerate(str(s)):
        low = ch.lower()
        if low in TRANSLIT:
            t = TRANSLIT[low]
            if ch != low:
                nxt = i + 1 < len(s) and s[i + 1].islower()
                t = t.capitalize() if nxt else t.upper()
            out.append(t)
        else:
            out.append(SYMBOLS.get(ch, ch))
    return "".join(out)


def setup_doc():
    doc = ezdxf.new("R2013", setup=True)
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LTSCALE"] = 2.5
    doc.styles.add("CHERT", font="arial.ttf")
    for name, color, lt in [
        ("Kontur", 7, "CONTINUOUS"),
        ("Tonkie", 8, "CONTINUOUS"),
        ("Osevye", 8, "CENTER"),
        ("Razmery", 8, "CONTINUOUS"),
        ("Tekst", 7, "CONTINUOUS"),
        ("Ramka", 7, "CONTINUOUS"),
    ]:
        doc.layers.add(name, color=color, linetype=lt)

    ds = doc.dimstyles.new("T1")
    ds.dxf.dimtxt = DIMTXT
    ds.dxf.dimasz = 2.0
    ds.dxf.dimexo = 1.0
    ds.dxf.dimexe = 1.8
    ds.dxf.dimgap = 1.0
    ds.dxf.dimtad = 1
    ds.dxf.dimtxsty = "CHERT"
    ds.dxf.dimdec = 0
    ds.dxf.dimlfac = 1.0
    ds.dxf.dimtzin = 0
    # LibreCAD берёт часть размерных переменных из заголовка чертежа.
    for k, v in dict(dimtxt=DIMTXT, dimasz=2.0, dimexo=1.0, dimexe=1.8,
                     dimgap=1.0, dimtad=1).items():
        doc.header["$" + k.upper()] = v
        for dstyle in doc.dimstyles:
            dstyle.dxf.set(k, v)
    return doc


def text(msp, s, x, y, h=TS, layer="Tekst", align="LEFT"):
    t = msp.add_text(lat(s), dxfattribs={"layer": layer, "height": h, "style": "CHERT"})
    t.set_placement((x, y), align=TextEntityAlignment[align])
    return t


def line(msp, p0, p1, layer="Kontur"):
    return msp.add_line(p0, p1, dxfattribs={"layer": layer})


def polyline(msp, pts, layer="Kontur"):
    return msp.add_lwpolyline(pts, dxfattribs={"layer": layer})


def dimh(msp, xa, xb, ya, yb, base_y, label=None):
    d = msp.add_linear_dim(
        base=(xa, base_y), p1=(xa, ya), p2=(xb, yb),
        dimstyle="T1", text=lat(label) if label else "<>",
        dxfattribs={"layer": "Razmery"},
    )
    d.render()


def callout(msp, x, y, tx, ty, s, h=2.9):
    msp.add_line((x, y), (tx, ty), dxfattribs={"layer": "Razmery"})
    text(msp, s, tx, ty + 0.8, h, layer="Tekst")


def draw_shaft(msp, x0, cy, L1, name, pos, qty, bf_end, bk_seat):
    """Один вал ШВП 1605, вид сбоку, ось вдоль X."""
    thread_end = BK_STUB + BK_THREAD
    body_start = thread_end + bk_seat
    lbody = L1 - body_start - bf_end
    shoulder = L1 - bf_end

    def X(u):
        return x0 + u

    # Наружный контур сверху и снизу.
    r_top = [
        (0.0, 4.0), (1.0, 5.0),                 # фаска и хвостовик D10
        (BK_STUB, 5.0), (BK_STUB, 6.0),         # уступ под M12
        (body_start, 6.0), (body_start, 8.0),   # шейка D12 -> тело D16
    ]
    if bf_end:
        groove = shoulder + BF_BEARING_W
        r_top += [
            (shoulder, 8.0), (shoulder, 5.0),     # плечо перед BF12, D10
            (groove, 5.0), (groove, 4.75),        # канавка D9,5
            (groove + 1.2, 4.75), (groove + 1.2, 5.0),
            (L1 - 1.0, 5.0), (L1, 4.0),
        ]
        end_r = 4.0
    else:
        # Z: свободный конец без опоры BF12 — только фаска 1x45.
        r_top += [(L1 - 1.0, 8.0), (L1, 7.0)]
        end_r = 7.0
    top = [(X(u), cy + r) for u, r in r_top]
    bot = [(X(u), cy - r) for u, r in r_top]
    polyline(msp, top, "Kontur")
    polyline(msp, bot, "Kontur")
    line(msp, (X(0), cy + 4), (X(0), cy - 4), "Kontur")
    line(msp, (X(L1), cy + end_r), (X(L1), cy - end_r), "Kontur")

    # Резьба M12x1 (упрощённо: тонкие линии впадин + линия сбега).
    for s in (-1, 1):
        line(msp, (X(15.2), cy + s * 5.32), (X(27.8), cy + s * 5.32), "Tonkie")
    line(msp, (X(28), cy - 6), (X(28), cy + 6), "Tonkie")

    # Винтовая дорожка D16, шаг 5: условный зигзаг в теле винта.
    body_end = shoulder if bf_end else L1 - 1.0
    for sign in (1, -1):
        pts = []
        u = body_start
        even = True
        while u < body_end - 0.01:
            r = 7.0 if even else 8.0
            pts.append((X(u), cy + sign * r))
            even = not even
            u += 2.5
        pts.append((X(body_end), cy + sign * 7.0))
        polyline(msp, pts, "Tonkie")

    # Осевая.
    msp.add_line((X(-8), cy), (X(L1 + 8), cy),
                 dxfattribs={"layer": "Osevye", "linetype": "CENTER"})

    # Заголовок строки.
    text(msp, f"Вал {name} (поз. {pos}): L1*={L1:g}; L={lbody:g}; {qty} шт.",
         x0, cy + 39, h=4.0)

    # Выноски диаметров и резьбы: одинаковые для всех валов.
    callout(msp, X(7), cy + 5, X(2), cy + 11.5, "D10h9(0/-0,036) x15")
    callout(msp, X(21), cy + 6, X(18), cy + 20.5, "M12x1-6g x13")
    callout(msp, X(thread_end + bk_seat / 2), cy + 6, X(45), cy + 11.5,
            f"D12h8(0/-0,027) x{bk_seat:g}")
    callout(msp, X(104), cy + 8, X(100), cy + 20.5, "D16*, P=5")
    if bf_end:
        callout(msp, X(groove), cy + 4.75, X(L1 + 4), cy + 10.5,
                "BF12: D10h8; do kanavki 8 ot ustupa", h=2.7)
        text(msp, "Kanavka D9,5(-0,058), b=1,2(+0,06)",
             X(L1 + 4), cy + 5.0, h=2.7)
    else:
        callout(msp, X(L1 - 0.5), cy + 8, X(L1 + 4), cy + 10.5,
                "свободный конец: торец, фаска 1x45;", h=2.7)
        text(msp, "обработка под BF12 не требуется",
             X(L1 + 4), cy + 5.0, h=2.7)

    # Цепочка размеров по длине.
    chain_y = cy - 25.0
    dimh(msp, X(0), X(15), cy - 5, cy - 5, chain_y, "15")
    dimh(msp, X(15), X(28), cy - 6, cy - 6, chain_y, "13")
    dimh(msp, X(thread_end), X(body_start), cy - 6, cy - 6, chain_y, f"{bk_seat:g}")
    dimh(msp, X(body_start), X(body_end), cy - 8, cy - 8, chain_y, f"L={lbody:g}")
    if bf_end:
        dimh(msp, X(body_end), X(L1), cy - 5, cy - 4, chain_y, f"{bf_end:g}")
        # Сборочная привязка: от края муфты до уступа Ø16, поверх цепочки 13 + 29.
        dimh(msp, X(BK_STUB), X(body_start), cy - 6, cy - 8, cy - 33,
             f"({body_start - BK_STUB:g})")
    dimh(msp, X(0), X(L1), cy - 4, cy - 4, cy - 41.0, f"L1*={L1:g}")


def draw_frame(msp):
    x0, y0, x1, y1 = 20.0, 5.0, W - 5.0, H - 5.0
    for a, b in [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
                 ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]:
        line(msp, a, b, "Ramka")

    # Основная надпись (упрощённая), правый нижний угол.
    w, h = 185.0, 40.0
    bx, by = x1 - w, y0
    for a, b in [
        ((bx, by), (bx, by + h)), ((bx, by + h), (x1, by + h)),
        ((bx, by + h / 2), (x1, by + h / 2)),
        ((x1 - 60, by), (x1 - 60, by + h / 2)),
        ((x1 - 30, by), (x1 - 30, by + h / 2)),
    ]:
        line(msp, a, b, "Ramka")
    text(msp, "Валы ШВП 1605 C7 (BK12/BF12)", bx + 5, by + h * 0.67, h=4.0)
    text(msp, f"L1* {SCREW_Y_L:g} (2), {SCREW_X_L:g} (1), 215 (1); ШВП 1605 C7",
         bx + 5, by + h * 0.2, h=2.8)
    text(msp, "Масштаб", x1 - 57, by + h * 0.31, h=2.5)
    text(msp, "1:1", x1 - 57, by + h * 0.09, h=3.2)
    text(msp, "Лист", x1 - 27, by + h * 0.31, h=2.5)
    text(msp, "1 из 1", x1 - 27, by + h * 0.09, h=3.2)


def draw_table(msp, x0, ytop, title):
    cols = [0.0, 50.0, 88.0, 120.0, 160.0]
    rows = [("Вал", "L1*, мм", "L, мм", "Кол-во")]
    rows.extend(
        (f"{axis} (поз. {pos})", f"{length:g}", f"{length - BK_STUB - BK_THREAD - bk_seat - bf_end:g}",
         f"{qty}{'' if bf_end else '*'}")
        for axis, pos, length, qty, bf_end, bk_seat in SHAFTS
    )
    rh = 9.0
    text(msp, title, x0, ytop + 13.0, h=3.5)
    n = len(rows) + 1
    y0 = ytop - n * rh
    for i in range(n + 1):
        y = ytop - i * rh
        line(msp, (x0, y), (x0 + cols[-1], y), "Ramka")
    for c in cols:
        line(msp, (x0 + c, ytop), (x0 + c, y0), "Ramka")
    for r, row in enumerate(rows):
        for c, s in zip(cols, row):
            text(msp, s, x0 + c + 1.5, ytop - (r + 1) * rh + 2.8, h=2.8)
    return y0


def draw_notes(msp):
    lines = [
        "ТЕХНИЧЕСКИЕ ТРЕБОВАНИЯ:",
        "1. Размеры в мм. Материал: прокат ШВП 1605, C7, D16, шаг 5. Изготовить 4 винта по данному чертежу.",
        "2. Валы Y и X: концы BK12 + BF12. Вал Z*: только BK12, второй конец свободный (без BF12).",
        "3. Конец BK12: D10h9 x15; M12x1 x13; D12h8 x29 для X/Y (42 вместе с резьбой), x42 для Z.",
        "4. Конец BF12: D10h8(0/-0,022); от уступа до канавки 8 по подшипнику 6000. Канавку сверить со стопорным кольцом.",
        "5. Длина приводного конца: 57 для X/Y, 70 для Z. Свободный конец X/Y: 12 вместе с канавкой. L1* ±0,5 мм.",
        "   Размер (42) на валах X/Y справочный: от уступа D16 до края муфты; в сборке опора 30 + гайка 12.",
        "6. Фаски 1x45° на концах; острые кромки притупить; центровые отверстия по торцам. У вала Z ход ограничить, чтобы гайка не сходила с винта.",
        "7. Биение посадочных шеек и хвостовика D10 относительно оси винта — не более 0,02 мм.",
        "8. При токарной обработке не зажимать за рабочую резьбу; защищать дорожки качения от повреждений.",
        "9. X и Y: DFU1605-4 C7, L=100, фланец t=10, D=28 — 3 шт.; для Z: DFU1605 C7, L=100, D=28 — 1 шт.",
        "10. Размеры концов и гайки сверить с паспортами опор BK12/BF12 и гайки DFU1605 до запуска в производство.",
    ]
    x = 32.0
    y = 186.0
    for i, s in enumerate(lines):
        text(msp, s, x, y, h=3.4 if i == 0 else 2.55)
        y -= 6.6 if i == 0 else 6.0


def main():
    doc = setup_doc()
    msp = doc.modelspace()
    draw_frame(msp)

    # Три вала; шаг строк 120 мм.
    ys = [515.0, 395.0, 275.0]
    x0 = 160.0
    for cy, (name, pos, L1, qty, bf_end, bk_seat) in zip(ys, SHAFTS):
        draw_shaft(msp, x0, cy, L1, name, pos, qty, bf_end, bk_seat)

    draw_table(msp, 665.0, 555.0, "СПЕЦИФИКАЦИЯ ВАЛОВ")
    draw_notes(msp)

    auditor = doc.audit()
    if auditor.has_errors:
        raise SystemExit(f"Ошибки DXF: {auditor.errors}")
    doc.saveas(OUT.with_suffix(".dxf"), encoding="utf-8")

    cfg = Configuration(background_policy=BackgroundPolicy.WHITE,
                        color_policy=ColorPolicy.COLOR,
                        min_lineweight=0.15, lineweight_scaling=1.0)
    with PdfPages(OUT.with_suffix(".pdf")) as pdf:
        fig = plt.figure(figsize=(W / 25.4, H / 25.4))
        ax = fig.add_axes([0, 0, 1, 1])
        Frontend(RenderContext(doc), MatplotlibBackend(ax, adjust_figure=False),
                 config=cfg).draw_layout(msp)
        ax.set_xlim(0, W)
        ax.set_ylim(0, H)
        pdf.savefig(fig)
        plt.close(fig)
    print("OK:", OUT.with_suffix(".dxf").name, OUT.with_suffix(".pdf").name)


if __name__ == "__main__":
    main()
