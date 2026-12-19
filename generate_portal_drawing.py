#!/usr/bin/env python3
"""Сборочный чертёж портала с осями X и Z и чертежи его деталей (DXF + PDF, 3 листа А1).

Геометрия сборки берётся из generate_drawing.build(fasteners=True) — та же модель,
что и у компоновочного чертежа, со всеми проверками столкновений. Оформление и
примитивы — общие с generate_table_drawing. Все надписи — латиницей.

Запуск: python3 generate_portal_drawing.py
"""
import math
from copy import copy
from pathlib import Path

import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

import generate_drawing as g
import generate_table_drawing as t
from generate_table_drawing import (Det, TH, TS, W, H, text, line, dimh, dimv, leader, balloon,
                                    hatch_poly, table, notes, frame, CORE)

OUT = Path(__file__).resolve().parent / "чертёж-портала"
SHEETS = (0.0, 900.0, 1800.0)
K_ASM = 2.5
FC = g.TABLE_Y0 + g.WORK_Y / 2 + g.TOOL_OFFSET       # центр опорной плиты 8 по Y (инструмент в центре поля)
SF = -g.BF - g.SADDLE_FRONT                           # лицо суппорта, y относительно FC
CS = 47.14 / 2                                       # полуквадрат крепления NEMA 23
Z_MOTOR_MOUNT = g.SADDLE_T / 2


# ---------------------- общие примитивы ----------------------
def cbore(d, u, v, dh, dc, layer="Rama", mark=True):
    """Отверстие dh с цековкой/зенковкой dc (вид со стороны цековки)."""
    d.hole(u, v, dh, layer=layer, mark=mark)
    d.msp.add_circle(d.P(u, v), dc / 2 / d.k, dxfattribs={"layer": layer})


def poly(d, pts, layer="Rama"):
    for a, b in zip(pts, pts[1:] + pts[:1]):
        d.line(*a, *b, layer)


def vbore(d, u, v0, v1, dia):
    """Скрытое отверстие вдоль v."""
    for uu in (u - dia / 2, u + dia / 2):
        d.line(uu, v0, uu, v1, "Nevidimye")
    d.line(u, v0 - 2, u, v1 + 2, "Osevye")


def hbore(d, u0, u1, v, dia):
    d.hidden_bore(u0, u1, v, dia)


def dsg_profile(y0, y1, z0, z1):
    chamfer = g.DSG_CHAMFER
    return [(y0, z0), (y1 - chamfer, z0), (y1, z0 + chamfer),
            (y1, z1 - chamfer), (y1 - chamfer, z1), (y0, z1)]


def hole_table(msp, x0, ytop, rows, title=None):
    if title:
        text(msp, title, x0, ytop + 2, TS)
    return table(msp, x0, ytop, [0, 12, 64, 72, 100, 142], ["Obozn.", "Otverstie", "Kol.", "X", "Y"], rows, rh=5.0)


# ---------------------- лист 1: сборка ----------------------
def shifted(parts):
    out = []
    for p in parts:
        q = copy(p)
        q.y = (p.y[0] - FC, p.y[1] - FC)
        out.append(q)
    return out


def views(fx, fy, sx, sy, tx, ty, bx, by, k=K_ASM, kb=2.0):
    return {
        "front": (lambda p: (p.x, p.z), lambda p: p.y[0], lambda u, v: (fx + u / k, fy + v / k), "y"),
        "top": (lambda p: (p.x, p.y), lambda p: -p.z[1], lambda u, v: (tx + u / k, ty + v / k), "z"),
        "side": (lambda p: (tuple(sorted((-p.y[0], -p.y[1]))), p.z), lambda p: p.x[0],
                 lambda u, v: (sx + u / k, sy + v / k), "x"),
        "secx": (lambda p: (tuple(sorted((-p.y[0], -p.y[1]))), p.z), lambda p: p.x[0],
                 lambda u, v: (bx + u / kb, by + v / kb), "x"),
    }


def draw_assembly(msp):
    k = K_ASM
    FX, FY = 150.0, 312.0          # вид спереди: x=0, z=0
    SX, SY = 345.0, 312.0          # вид слева: y'=0, z=0 (u = -y')
    TX, TY = 150.0, 208.0          # вид сверху: x=0, y'=0
    BX, BY = 372.0, -2.0           # разрез B-B 1:2
    vw = views(FX, FY, SX, SY, TX, TY, BX, BY)
    allp = shifted(g.build(fasteners=True, sleeves=True))
    parts = [p for p in allp if p.group != "base"]
    rails_y = [p for p in allp if p.name in ("рельс Y", "полоса") and p.y[1] > -90 and p.y[0] < 90]
    for v in ("front", "top", "side"):
        g.draw_view(msp, parts + rails_y, v, vw)

    # --- разрез B-B по оси инструмента (x = 0), смотреть слева ---
    sec, cut = [], []
    for p in parts:
        if p.x[1] <= 0 or p.x[0] >= 140 or p.layer == "Krepezh":
            continue
        q = copy(p)
        q.hidden = False
        if p.x[0] < 0:
            q.x = (0, p.x[1])
            cut.append(q)
            if p.name == "держатель DSG1605":
                q.skip = True  # в разрезе рисуем точный контур с фасками
        sec.append(q)
    g.draw_view(msp, sec, "secx", vw)
    S = lambda y, z: (BX - y / 2, BY + z / 2)            # y' -> лист (u = -y')
    for p in cut:
        y0, y1, z0, z1 = p.y[0], p.y[1], p.z[0], p.z[1]
        rect = lambda a, b, c, d_: [S(a, c), S(b, c), S(b, d_), S(a, d_)]
        if p.pos == 17:                                  # труба: стенки BEAM_WALL
            w_ = g.BEAM_WALL
            inner = rect(y0 + w_, y1 - w_, z0 + w_, z1 - w_)
            for a, b in zip(inner, inner[1:] + inner[:1]):
                line(msp, a, b)
            hatch_poly(msp, rect(y0, y1, z0, z1), angle=45, scale=0.4)
            msp.query("HATCH").last.paths.add_polyline_path(inner, is_closed=True,
                                                             flags=ezdxf.const.BOUNDARY_PATH_OUTERMOST)
        elif p.name == "держатель YD80":                 # стенки по обе стороны Ø80
            ya = y1 - g.YD80_AXIS
            for a, b in ((y0, ya - g.SPINDLE_D / 2), (ya + g.SPINDLE_D / 2, y1)):
                hatch_poly(msp, rect(a, b, z0, z1), angle=135, scale=0.4)
        elif p.pos in (22, 26, 19.4):
            hatch_poly(msp, rect(y0, y1, z0, z1), angle=135 if p.pos == 26 else 45,
                       scale=0.4 if p.pos != 19.4 else 0.3)
        elif p.name == "держатель DSG1605":
            outline = [S(y, z) for y, z in dsg_profile(y0, y1, z0, z1)]
            for a, b in zip(outline, outline[1:] + outline[:1]):
                line(msp, a, b)
            c = S(y0 + g.DSG_AXIS_H, g.X_NUT_Z)
            msp.add_circle(c, g.NUT_R / 2, dxfattribs={"layer": "Uzly"})
            hatch_poly(msp, outline, [(c, g.NUT_R / 2)], angle=135, scale=0.4)
        elif p.name == "проставка DSG":
            hatch_poly(msp, rect(y0, y1, z0, z1), angle=45, scale=0.4)
        elif p.pos == 16 and p.name == "кронштейн гайки Z":
            yn = SF - g.BKF_CH + g.NUT_R
            hatch_poly(msp, rect(yn, y1, z0, z1), angle=135, scale=0.4)
        elif p.pos == 5:
            hatch_poly(msp, rect(y0, y1, z0, z1), angle=45, scale=0.25)
    text(msp, "B-B (1:2)", BX - 30, BY + 290, TH * 1.2, align="CENTER")
    text(msp, "stojki, plity 8 ne pokazany", BX - 30, BY + 284, TS, align="CENTER")

    # --- оси и обозначения ---
    line(msp, (FX, FY + 100 / k), (FX, FY + 625 / k), "Osevye")
    line(msp, (TX, TY - 290 / k), (TX, TY + 95 / k), "Osevye")
    ya = g.BF + g.SADDLE_FRONT + g.TOOL_FROM_SADDLE          # ось шпинделя: y' = -ya
    line(msp, (SX + ya / k, SY + 120 / k), (SX + ya / k, SY + 625 / k), "Osevye")
    line(msp, (BX + ya / 2, BY + 120 / 2), (BX + ya / 2, BY + 625 / 2), "Osevye")
    # след разреза B-B на виде сверху
    for yy, sgn in ((-300, -1), (100, 1)):
        y0 = TY + yy / k
        line(msp, (TX, y0), (TX, y0 + sgn * 8), "Rama")
        line(msp, (TX, y0 + sgn * 4), (TX - 7, y0 + sgn * 4), "Rama")
        msp.add_solid([(TX - 7, y0 + sgn * 4 - 1.2), (TX - 7, y0 + sgn * 4 + 1.2), (TX - 10, y0 + sgn * 4)],
                      dxfattribs={"layer": "Rama"})
        text(msp, "B", TX - 14, y0 + sgn * 4 - 1.5, TH)
    text(msp, "VID SPEREDI", FX + 30, 584, TH * 1.2, align="CENTER")
    text(msp, "VID SVERHU", TX - 60, TY + 80 / k + 18, TH * 1.2, align="CENTER")
    text(msp, "VID SLEVA", SX + 90 / k, SY + 640 / k, TH * 1.2, align="CENTER")

    F = lambda x, z: (FX + x / k, FY + z / k)
    T = lambda x, y: (TX + x / k, TY + y / k)
    L = lambda y, z: (SX - y / k, SY + z / k)
    # --- размеры: вид спереди ---
    motor_end = F(g.X_MOTOR_FACE + g.MOTOR_L, 0)[0]
    dimh(msp, F(-246, 0)[0], motor_end, F(0, 129)[1], FY - 14, k, "612 (bez krepezha)")
    dimh(msp, F(-220, 0)[0], F(220, 0)[0], F(0, 116)[1], FY - 7, k, "440 (osi relsov Y)")
    dimh(msp, F(-g.BEAM_LEN / 2, 0)[0], F(g.BEAM_TOP_LEN - g.BEAM_LEN / 2, 0)[0],
         F(0, g.BEAM_Z0 + g.BEAM_H)[1], 577, k, f"{g.BEAM_TOP_LEN} (verh balki)")
    dimh(msp, F(-g.BEAM_LEN / 2, 0)[0], F(g.BEAM_LEN / 2, 0)[0],
         F(0, g.BEAM_Z0)[1], 569, k, f"{g.BEAM_LEN} (niz balki)")
    dimv(msp, F(0, 0)[1], F(0, 129)[1], F(-246, 0)[0], F(-246, 0)[0] - 8, k)
    dimv(msp, F(0, 0)[1], F(0, 270)[1], F(-246, 0)[0], F(-246, 0)[0] - 16, k)
    dimv(msp, F(0, 0)[1], F(0, 370)[1], F(-246, 0)[0], F(-246, 0)[0] - 24, k)
    zx = g.BEAM_Z0 + g.BEAM_H + 10 + g.BKF_CH
    dimv(msp, F(0, 370)[1], F(0, zx)[1], motor_end, motor_end + 8, k)
    dimv(msp, F(0, 0)[1], F(0, g.MACHINE_HEIGHT)[1], F(-246, 0)[0], F(-246, 0)[0] - 32, k)
    dimh(msp, F(-g.Z_RAIL_DX, 0)[0], F(g.Z_RAIL_DX, 0)[0], F(0, 200)[1], FY + 105 / k - 2, k, "150 (osi relsov Z)")
    # --- размеры: вид сверху ---
    dimh(msp, T(-200, 0)[0], T(200, 0)[0], T(0, 80)[1], TY + 80 / k + 8, k, "400 (mezhdu stojkami)")
    dimv(msp, T(0, -80)[1], T(0, 80)[1], T(246, 0)[0], T(246, 0)[0] + 10, k)
    dimv(msp, T(0, -10)[1], T(0, 70)[1], T(246, 0)[0], T(246, 0)[0] + 18, k)
    dimv(msp, T(0, -ya)[1], T(0, 0)[1], T(-246, 0)[0], T(-246, 0)[0] - 10, k,
         f"{ya:g}".replace(".", ",") + " (vylet)")
    # --- размеры: вид слева ---
    dimh(msp, L(-60, 0)[0], L(-10, 0)[0], L(0, 370)[1], SY + 640 / k - 12, k)
    dimh(msp, L(-10, 0)[0], L(70, 0)[0], L(0, 370)[1], SY + 640 / k - 12, k)
    dimh(msp, L(-ya, 0)[0], L(0, 0)[0], L(0, 129)[1], SY + 105 / k - 10, k)
    dimh(msp, L(0, 0)[0], L(80, 0)[0], L(0, 129)[1], SY + 105 / k - 10, k)
    # --- размеры: разрез B-B (пакет кареток) ---
    bf = -g.BF
    B = lambda y, z: S(y, z)
    saddle_rear = bf - g.SADDLE_REAR
    z_plate_rear = SF - g.CAR_H
    z_plate_front = z_plate_rear - g.ZPLATE_T
    dimh(msp, B(bf, 0)[0], B(saddle_rear, 0)[0], B(0, 300)[1], BY + 250 / 2 - 8, 2.0)
    dimh(msp, B(saddle_rear, 0)[0], B(SF, 0)[0], B(0, 240)[1], BY + 250 / 2 - 8, 2.0)
    dimh(msp, B(SF, 0)[0], B(z_plate_rear, 0)[0], B(0, 240)[1], BY + 250 / 2 - 8, 2.0)
    dimh(msp, B(z_plate_rear, 0)[0], B(z_plate_front, 0)[0], B(0, 175)[1], BY + 250 / 2 - 8, 2.0)
    dimh(msp, B(z_plate_front, 0)[0], B(-ya, 0)[0], B(0, 175)[1], BY + 250 / 2 - 8, 2.0)
    dimh(msp, B(bf, 0)[0], B(-ya, 0)[0], B(0, 175)[1], BY + 250 / 2 - 16, 2.0)
    dimv(msp, B(0, g.SADDLE_Z0)[1], B(0, g.SADDLE_Z1)[1], B(SF, 0)[0], B(bf + 10, 0)[0] + 12, 2.0)
    dimv(msp, B(0, g.TABLE_TOP)[1], B(0, g.TABLE_TOP + g.STICKOUT)[1], B(-ya, 0)[0], B(-ya, 0)[0] - 30, 2.0,
         f"{g.STICKOUT} (uslovno)")
    text(msp, "kontsy instrumenta - na urovne stola (Z niz)", B(-ya, 0)[0] - 2, B(0, g.TABLE_TOP)[1] - 6, TS,
         align="CENTER")

    # --- позиции ---
    pos_front = [(14, -220, 300, -290, 330), (15, 243, 200, 300, 230), (8, 200, 136, 300, 150),
                 (17, -120, 360, -150, 410), ("5.2", -180, 273, -300, 268), (18, -170, 288, -300, 295),
                 (22, 70, 500, 150, 560), ("19.1", 230, 375, 260, 470), ("19.3", 281, 430, 330, 470),
                 ("19.2", -220, 375, -240, 440), (10, 228, 395, 245, 520), (11, -230, 395, -275, 470),
                 (20, -150, 405, -200, 450), (13, 330, 405, 340, 520), (29, 0, 330, 120, 345),
                 (28, -60, 270, -150, 230), (7, -220, 115, -290, 100), (21, -60, 285, -150, 250),
                 (12, 265, 405, 310, 335), (12, 0, 516, -110, 560)]
    for n, x, z, bx, bz in pos_front:
        balloon(msp, n, *F(x, z), *F(bx, bz))
    pos_side = [("16.2", -40, 410, 40, 470), (26, SF - 38, 200, SF - 100, 160), (27, SF - 20, 215, SF - 90, 250),
                (25, SF - 12, 360, SF - 90, 380), ("16.3", SF - 28, 395.5, SF - 100, 430),
                ("19.4", SF - 30, 535, SF - 100, 560), (23, SF - 25, 480, SF - 100, 500),
                ("16.1", -30, 60, 40, 30), (9, 0, 47, 60, 70), ("K1", 75, 295, 120, 330),
                ("K2", 30, 189, 110, 220)]
    for n, y, z, by, bz in pos_side:
        balloon(msp, n, *L(y, z), *L(by, bz), r=5 if len(str(n)) < 3 else 5.5)
    # 25: вторая линия к нижней каретке Z (кареток две)
    (bx, by), (tx, ty) = L(SF - 90, 380), L(SF - 12, 280)
    dd = math.hypot(tx - bx, ty - by)
    line(msp, (bx + (tx - bx) * 5 / dd, by + (ty - by) * 5 / dd), (tx, ty), "Tekst")
    msp.add_circle((tx, ty), 0.6, dxfattribs={"layer": "Tekst"})


ASM_BOM = [
    ("5.2", "Polosa X, stal 45", "480x30x5,5", 2, "list 2"),
    ("7", "Karetka HGH15CA (os Y)", "", 4, "pokup."),
    ("8", "Plita opornaya, stal (svar. s 15)", f"{g.GANTRY_PLATE_W}x160x{g.GANTRY_PLATE_T}", 2, "1 + 1 zerk."),
    ("9", "Gajka SHVP Y DFU1605-4 (vint - chert. bazy)", "L=100", 2, "pokup."),
    ("10", "Opora BK12 (X, Z)", "", 2, "pokup."),
    ("11", "Opora BF12 (X)", "", 1, "pokup."),
    ("12", "Mufta 8x10 (X, Z)", "D25x30", 2, "pokup."),
    ("13", "Motor NEMA 23, 76 mm (X, Z)", "", 2, "pokup."),
    ("14", "Stojka, profil 40x80 paz 8", "L=232,5", 2, "list 2"),
    ("15", "Scheka, stal", "160x100x6", 4, "list 3"),
    ("16.1", "DSG1605/1610, stojka i nakladka D16T", "", 2, "1 + 1 zerk."),
    ("16.2", "DSG1605/1610 + 2 prostavki D16T", "40x52x78,5", 1, "list 3"),
    ("16.3", "Kronshtejn gajki Z, Al", "100x26x30", 1, "list 3"),
    ("17", "Balka X, truba stal 100x50x4", f"{g.BEAM_LEN}/{g.BEAM_TOP_LEN}", 1, "niz/verh; list 2"),
    ("18", "Rels HGR15 (os X)", "L=480", 2, "pokup., E=30"),
    ("19.1", "Plita BK12 X, D16T", "85x60x10", 1, "list 3"),
    ("19.2", "Plita BF12 X, D16T", "40x60x10", 1, "list 3"),
    ("19.3", "Plita motora X, D16T", "60x85x10", 1, "list 3"),
    ("19.4", "Plita motora Z, D16T", f"70x80x{g.Z_MOTOR_PLATE_T}", 1, "list 3"),
    ("20", "SHVP DFU1605-4 C7 (os X)", f"L={g.SCREW_X_L:g}", 1, "pokup."),
    ("21", "Karetka HGH15CA (os X)", "", 4, "pokup."),
    ("22", f"Support X, {g.PLATE_ALLOY}", f"200x{g.SADDLE_Z1 - g.SADDLE_Z0:g}x{g.SADDLE_T}", 1, "list 2"),
    ("23", "SHVP DFU1605 C7 (os Z)", f"L={g.SCREW_Z_L:g}", 1, "pokup."),
    ("25", "Karetka HGH15CA (os Z)", "", 4, "pokup."),
    ("26", f"Plita Z, {g.PLATE_ALLOY}", f"180x240x{g.ZPLATE_T}", 1, "list 2"),
    ("27", "Rels HGR15 (os Z)", "L=220", 2, "pokup., E=20"),
    ("28", "Derzhatel shpindelya Darxton YD80", "136x105x120", 1, "pokup., list 3"),
    ("29", "Shpindel GDF80-24Z/1.5, ER11, D80", "L=238", 1, "pokup."),
    ("K1", "Vint M8x100 DIN 912 + gajka DIN 985 + shajba DIN 9021", "", 4, "stojka - balka"),
    ("K2", "Vint M8x65 DIN 912 + gajka DIN 985", "", 8, "scheki - stojka"),
    ("K3", "Vint M8x20 DIN 7984 (nizk. golovka)", "", 2, "plita 8 - stojka"),
    ("K4", "Vint M4x10 DIN 912", "", 16, "karetki Y"),
    ("K5", "Vint M4x16 DIN 912", "", 32, "karetki X, Z"),
    ("K6", "Vint M4x16 DIN 912", "", 24, "relsy X, Z"),
    ("K7", "Vint M5x12 DIN 7991", "", 18, "polosy 5.2"),
    ("K8", "Vint M5x16 / M5x20 DIN 7991", "", "10/3", "19.1-19.3 / 19.4"),
    ("K9", "Vint M5 DIN 912, dlina po mestu", "", 6, "BK12/BF12"),
    ("K10", "Vint M5x16 / M5x12 DIN 912", "", "4/4", "motory X / Z"),
    ("K11", "Vint M5x16 DIN 912", "", 21, "flantsy gaek"),
    ("K12", "Vint M5x20 DIN 912", "", 4, "16.1 k plitam 8"),
    ("K13", "Vint M6 DIN 912, dlina po mestu", "", 8, "YD80"),
    ("K15", "Vint M6x25 DIN 912", "", 4, "16.3, ukorotit do 22"),
    ("K16", "Vint M5x60 DIN 912", "", 4, "DSG cherez 22"),
    ("K17", "Vint M5x18 DIN 912", "", 8, "nakladki 16.1"),
    ("K18", "Vint M5x12 DIN 912", "", 8, "DSG osi Y"),
]

ASM_NOTES = [
    "TEHNICHESKIE TREBOVANIYA",
    "1. Razmery v mm. Polozhenie: instrument v tsentre polya,",
    f"   Z vnizu. Spec. {g.REVISION}. Baza so stolom - otd. chertezh.",
    "2. Poryadok sborki:",
    "  a) scheki 15 privarit k plite 8: snaruzhi sploshnoj shov,",
    "     katet 6, kromka s razdelkoj 30x4; vnutri paza - tolko",
    "     pered stojkoj (0...65 ot pereda), pod stojkoj NE varit;",
    "     zatem frezerovat niz plity (ploskostnost 0,02) i paz",
    "     40 +0,1...+0,3 mezhdu schekami;",
    "  b) plity 8 na karetki Y (K4) - DO ustanovki stoek:",
    "     4 vinta iz 8 okazhutsya pod stojkoj;",
    "     16.1: DSG k stojke (K18), potom nakladka (K17);",
    "     oba tortsa k plite 8; K12 sverhu, mimo scheki.",
    "  c) stojki 14 v paz, K3 snizu; otv. D9 v stojke sverlit",
    "     po schekam, K2 - 25 N*m;",
    "  d) balka 17 na stojki (K1): gajki s shajbami DIN 9021 -",
    "     vnutri truby, cherez torets (klyuch 13); perpendikulyarnost",
    "     relsam Y <= 0,05 na 300 (diagonali portala), K1 - 25 N*m;",
    "  e) polosy 5.2 (K7): obschaya ploskost <= 0,02; bazovyj",
    "     rels 18 - po linejke <= 0,01/100, vtoroj parallelno",
    "     <= 0,02 po indikatoru s karetki; M4 - 4 N*m;",
    "  f) support 22: SNACHALA karetki Z (K5 s tyla),",
    "     POTOM karetki X (K5 speredi) - inache ne dostat;",
    "     DSG i prostavki zakrepit K16 s litsa supporta.",
    "  g) plita Z 26: relsy 27, derzhatel YD80 28, kronshtejn 16.3;",
    "     rels Z zavesti v karetki Z sverhu;",
    "  h) 2 vinta K8 na vylete 19.1 zatyagivat do ustanovki",
    "     mufty X i plity motora 19.3. BK/BF na plity 19;",
    "     vint X vyverit: parallelnost",
    "     relsam <= 0,05 v dvuh ploskostyah (folga pod plity);",
    "     kronshtejny gaek 16 zatyagivat POSLEDNIMI, progonyaya",
    "     karetku iz kraya v kraj; to zhe dlya Y i Z;",
    "  i) shpindel: perpendikulyarnost stolu <= 0,05/100",
    "     v dvuh ploskostyah (folga pod YD80).",
    "3. Rezba v Al: fiksator srednej prochnosti.",
    "4. Razmery kupnyh (BK/BF, flanets DFU1605, motor,",
    "   shpindel) sverit do sverlovki.",
    "5. U motora Z proverit zahvat vala muftoj po ee pasportu;",
    f"   ot flantsa motora do mufty po modeli {g.Z_MOTOR_Z0 - g.Z_COUPLING[1]} mm.",
    "6. BK12 X/Z ot ustupa vala: opora 30, stopornaya gajka 12.",
    "   Naruzhnyj torets gajki sovpadaet s kraem mufty.",
    "   Zazory X s golovkami K11: %g do BF12, %g do korpusa BK12." % g.xy_clearances()[0],
    f"   Pri hode Z={g.WORK_Z}: {g.Z_BK_GAP:g} do golovok K11, {g.Z_WINDOW_GAP:g} do dna okna.",
    f"   Z vnizu: torets vinta vystupaet za gajku na {g.Z_SCREW_OVERHANG:g} mm.",
]


# ---------------------- лист 2: крупные детали ----------------------
STRIP_X = [10, 60, 120, 180, 240, 300, 360, 420, 470]
RAIL_X = [30 + 60 * i for i in range(8)]


def sheet2(msp, ox):
    # ---- поз. 17: балка X ----
    lb, lt, h, depth = g.BEAM_LEN, g.BEAM_TOP_LEN, g.BEAM_H, g.BEAM_D
    extension_x = g.X_EXTENSION_MOUNT + lb / 2
    d = Det(msp, ox + 45, 470, 2)
    d.title("Poz. 17  Balka X, truba stal 100x50x4 (GOST 30245, St3sp)   1 sht.   M 1:2", dv=88)
    poly(d, [(0, 0), (lb, 0), (lt, h), (0, h)])
    for v in (18, 82):
        for u in STRIP_X:
            d.hole(u, v, 5, thread=True, mark=False)
        for u in RAIL_X:
            d.hole(u, v, 5, mark=False)
        d.line(-4, v, 484, v, "Osevye")
    for u in (20, 460):
        for v in (25, 75):
            d.hole(u, v, 9, layer="Nevidimye", mark=False)
    d.hdim(0, lt, h, 28)
    d.hdim(0, lb, 0, -26)
    d.hdim(0, 10, 100, 9)
    d.hdim(10, 60, 100, 9)
    d.hdim(60, 420, 100, 9, "6x60=360")
    d.hdim(420, 470, 100, 9)
    d.hdim(0, 30, 0, -9)
    d.hdim(30, 450, 0, -9, "7x60=420")
    d.hdim(0, 20, 0, -17)
    d.hdim(460, lb, 0, -17)
    d.vdim(0, 18, 0, -8)
    d.vdim(18, 82, 0, -8)
    d.vdim(0, 25, 0, -17)
    d.vdim(25, 75, 0, -17)
    # Высота трубы указана на сечении справа.
    for v in (25, 75):
        d.line(460, v, lb + (lt - lb) * v / h + 4, v, "Osevye")
    d.leader(470, 82, 6, 22, "18 otv. M5 skvoz (polosy, K7)")
    d.leader(390, 18, 8, -30, "16 otv. D5 skvoz (pod kontsy vintov relsa)")
    d.leader(460, 25, -150, -43, "4 otv. D9 v ZADNEJ stenke (skryto)")
    text(msp, "vid speredi", d.X(0), d.Y(-63), TS)
    # сечение трубы
    s = Det(msp, ox + 310, 470, 2)
    s.rect(0, 0, 50, 100)
    w_ = g.BEAM_WALL
    s.rect(w_, w_, 50 - w_, 100 - w_)
    hatch_poly(msp, [s.P(0, 0), s.P(50, 0), s.P(50, 100), s.P(0, 100)], scale=0.35)
    hatch = msp.query("HATCH").last
    hatch.paths.add_polyline_path([s.P(w_, w_), s.P(50 - w_, w_), s.P(50 - w_, 100 - w_), s.P(w_, 100 - w_)],
                                  is_closed=True, flags=ezdxf.const.BOUNDARY_PATH_OUTERMOST)
    s.hdim(0, 50, 100, 8)
    s.vdim(0, 100, 50, 8)
    s.hdim(0, w_, 0, -7)
    text(msp, "sechenie", s.X(30), s.Y(-14), TS, align="CENTER")
    text(msp, "pered - sleva", s.X(0), s.Y(-24), TS)
    # вид сверху
    d = Det(msp, ox + 45, 388, 2)
    d.rect(0, 0, lt, depth)
    d.line(lb, 0, lb, depth, "Nevidimye")
    for v in (g.BEAM_WALL, depth - g.BEAM_WALL):
        d.line(0, v, lt - (lt - lb) * g.BEAM_WALL / h, v, "Nevidimye")
    top = [(10, 25), (30, 10), (30, 40), (445, 10), (445, 40), (467.5, 25)]
    for u, v in top:
        d.hole(u, v, 5, thread=True, mark=False)
    for dy in (-g.X_EXTENSION_MOUNT_DY, g.X_EXTENSION_MOUNT_DY):
        d.hole(extension_x, depth / 2 + dy, 5, thread=True, mark=False)
    d.hdim(0, 10, 50, 8)
    d.hdim(0, 30, 50, 15)
    d.hdim(445, lb, depth, 15)
    d.hdim(467.5, lb, depth, 8)
    d.vdim(0, 10, 0, -8)
    d.vdim(10, 40, 0, -8)
    d.vdim(0, 25, lt, 8)
    d.leader(445, 40, -45, 12, "8 otv. M5 skvoz v verhnej stenke (K8)")
    d.leader(extension_x, 10, -70, -12, f"2 otv. na vylete: X={extension_x:g}; Y=10, 40")
    text(msp, "vid sverhu (pered - vnizu)", d.X(0), d.Y(-10), TS)

    # ---- поз. 5.2: полоса X ----
    d = Det(msp, ox + 45, 312, 2)
    d.title("Poz. 5.2  Polosa X 30x6, stal 45   2 sht.   M 1:2", dv=48)
    d.rect(0, 0, 480, 30)
    for u in RAIL_X:
        d.hole(u, 15, 4, thread=True, mark=False)
    for u in STRIP_X:
        cbore(d, u, 15, 5.5, 10.4, mark=False)
    d.line(-4, 15, 484, 15, "Osevye")
    d.hdim(0, 480, 30, 22)
    d.hdim(0, 30, 30, 10)
    d.hdim(30, 450, 30, 10, "7x60=420")
    d.hdim(0, 10, 0, -10)
    d.hdim(10, 60, 0, -10)
    d.hdim(60, 420, 0, -10, "6x60=360")
    d.hdim(420, 470, 0, -10)
    d.vdim(0, 30, 480, 8)
    d.leader(450, 15, 14, 24, "8 otv. M4 skvoz (rels HGR15)")
    d.leader(470, 15, 10, -24, "9 otv. D5,5, zenk. D10,4x90 (K7)")
    e = Det(msp, ox + 45, 282, 2)
    e.rect(0, 0, 480, 6)
    e.vdim(0, 6, 480, 8, "5,5 +-0,1")
    text(msp, "Polosa 30x6, shlifovat v 5,5: ploskostnost 0,01, raznotolschinnost 0,01; obe polosy - v pare", e.X(0), e.Y(-12), TS)

    # ---- поз. 14: стойка ----
    d = Det(msp, ox + 360, 470, 2)
    d.title("Poz. 14  Stojka, profil 40x80 paz 8   2 sht.   M 1:2", dv=72)
    L14 = 232.5
    d.rect(0, 0, L14, 80)
    for v in (16, 24, 56, 64):
        d.line(0, v, L14, v, "Tonkie")
    for u in (30, 75):
        for v in CORE:
            d.hole(u, v, 9)
    for u in (L14 - 75, L14 - 25):
        vbore(d, u, 0, 80, 9)
    hbore(d, 0, 18, 20, 6.8)
    d.hdim(0, L14, 80, 24)
    d.hdim(0, 30, 80, 10)
    d.hdim(30, 75, 80, 10)
    d.hdim(L14 - 75, L14 - 25, 80, 17)
    d.hdim(L14 - 25, L14, 80, 17)
    d.vdim(0, 20, 0, -8)
    d.vdim(20, 60, 0, -8)
    d.vdim(0, 80, L14, 8)
    d.leader(75, 20, 20, -18, "4 otv. D9 skvoz po X - sverlit po schekam 15")
    text(msp, "vid sboku (gran k scheke); niz - sleva, pered - vnizu", d.X(0), d.Y(-44), TS)
    e = Det(msp, ox + 360, 400, 2)
    e.rect(0, 0, L14, 40)
    e.line(0, 16, L14, 16, "Tonkie")
    e.line(0, 24, L14, 24, "Tonkie")
    for u in (L14 - 75, L14 - 25):
        e.hole(u, 20, 9)
    for u in (30, 75):
        vbore(e, u, 0, 40, 9)
    e.vdim(0, 20, L14, 8)
    e.vdim(0, 40, L14, 16)
    e.leader(L14 - 25, 20, 14, -24, "2 otv. D9 skvoz po Y (K1)")
    e.leader(4, 20, 18, 24, "M8 gl. 18 v perednem serdechnike (K3)")
    text(msp, "vid speredi (gran k balke)", e.X(0), e.Y(-28), TS)

    # ---- поз. 22: суппорт ----
    d = Det(msp, ox + 400, 32, 2)
    d.title(f"Poz. 22  Support X, {g.PLATE_ALLOY}   1 sht.   M 1:2", dv=168)
    H22 = g.SADDLE_Z1 - g.SADDLE_Z0
    d.rect(0, 0, 200, H22)
    A = [(100 + sx * dx, v) for sx in (-1, 1) for dx in (27, 53) for v in (35, 61, 99, 125)]
    B_ = [(100 + sx * dx, v) for sx in (-1, 1) for dx in (62, 88) for v in (27, 53, 107, 133)]
    bracket_center = g.X_NUT_FACE - g.DSG_L / 2
    bracket_offsets = (bracket_center - g.DSG_MOUNT_X / 2, bracket_center + g.DSG_MOUNT_X / 2)
    dsg_center_z = g.X_NUT_Z - g.SADDLE_Z0
    C = [(100 + dx, dsg_center_z + sz * g.DSG_MOUNT_Z / 2)
         for dx in bracket_offsets for sz in (-1, 1)]
    D = [(100 + sx * 23, g.Z_BK_MOUNT) for sx in (-1, 1)]
    for u, v in A:
        cbore(d, u, v, 4.5, 8, mark=False)
    for u, v in B_:
        d.hole(u, v, 4.5, mark=False)
        d.msp.add_circle(d.P(u, v), 4 / 2, dxfattribs={"layer": "Nevidimye"})
    for u, v in C:
        cbore(d, u, v, 5.5, g.DSG_SADDLE_CBORE, mark=False)
    for u, v in D:
        d.hole(u, v, 5, thread=True, mark=False)
    d.line(100, -5, 100, H22 + 5, "Osevye")
    for n, (u, v) in (("A", A[3]), ("B", B_[7]), ("C", C[3]), ("D", D[1])):
        text(msp, n, d.X(u) + 2.5, d.Y(v) + 1.5, TS)
    d.hdim(0, 200, H22, 8)
    d.vdim(0, H22, 200, 8)
    for u in (75, 100, 125):
        d.line(u, H22, u, H22 - 12, "Nevidimye")
    text(msp, "vid speredi (so storony plity Z)", d.X(0), d.Y(-8), TS)
    hole_table(msp, ox + 515, 160, [
        ("A", "D4,5, tsek. D8 gl. 6 speredi", 16, "+-27; +-53", "35; 61; 99; 125"),
        ("B", "D4,5, tsek. D8 gl. 6 SZADI", 16, "+-62; +-88", "27; 53; 107; 133"),
        ("C", f"D5,5 tsek. D{g.DSG_SADDLE_CBORE:g} gl. 5,5 speredi", 4,
         "; ".join(f"{dx:+g}" for dx in bracket_offsets), "145; 185"),
        ("D", "M5 gl. 12 speredi (BK12 Z)", 2, "+-23", f"{g.Z_BK_MOUNT:g}".replace(".", ",")),
        ("E", "M5 gl. 12 v verhnem tortse", 3, "0; +-25", f"po t. {Z_MOTOR_MOUNT:g}"),
    ], "Poz. 22: otverstiya. X - ot osi, Y - ot niza")
    text(msp, "A - karetki X (K5), B - karetki Z (K5), C - kronshtejn 16.2 (K16)", ox + 515, 124, TS)

    # ---- поз. 26: плита Z ----
    d = Det(msp, ox + 630, 280, 2)
    d.title(f"Poz. 26  Plita Z, {g.PLATE_ALLOY}   1 sht.   M 1:2", dv=146)
    poly(d, [(0, 0), (180, 0), (180, 240), (116, 240), (116, 75), (64, 75), (64, 240), (0, 240)])
    E = [(90 + sx * 75, v) for sx in (-1, 1) for v in (30, 90, 150, 210)]
    Fh = [(90 + sx * g.YD80_HOLE_X, v) for sx in (-1, 1) for v in g.YD80_HOLE_ROWS]
    G = [(90 + sx * 40, v) for sx in (-1, 1) for v in (207, 223)]
    for u, v in E:
        d.hole(u, v, 4, thread=True, mark=False)
    for u, v in Fh:
        d.hole(u, v, 6, thread=True, mark=False)
    for u, v in G:
        cbore(d, u, v, 6.6, 11, mark=False)
    d.line(90, -5, 90, 245, "Osevye")
    for n, (u, v) in (("E", E[3]), ("F", Fh[-1]), ("G", G[3])):
        text(msp, n, d.X(u) + 2.5, d.Y(v) + 1.5, TS)
    d.hdim(0, 180, 240, 8)
    d.hdim(64, 116, 240, 15)
    d.vdim(0, 75, 180, 8)
    d.vdim(0, 240, 180, 16)
    text(msp, "vid speredi (so storony YD80)", d.X(0), d.Y(-8), TS)
    text(msp, "okno: R3 v uglah", d.X(0), d.Y(-13), TS)
    hole_table(msp, ox + 630, 255, [
        ("E", "M4 skvoz (relsy Z, K6)", 8, "+-75", "30; 90; 150; 210"),
        ("F", "M6 skvoz (YD80, K13)", 8, "+-59", "47,5; 82,5; 117,5; 152,5"),
        ("G", "D6,6, tsek. D11 gl. 6,5 speredi", 4, "+-40", "207; 223"),
    ], "Poz. 26: otverstiya. X - ot osi, Y - ot niza")
    text(msp, "G - kronshtejn 16.3 (K15), s tylnoj storony", ox + 630, 231, TS)
    text(msp, "F: pered sverleniem sverit razmetku po YD80", ox + 630, 226, TS)

    notes(msp, ox + 45, 232, [
        "TEHNICHESKIE TREBOVANIYA K DETALYAM (LISTY 2, 3)",
        "1. Razmery v mm, D - diametr. Neukazannye predelnye",
        "   otkloneniya +-0,2; koordinaty otverstij +-0,1.",
        f"2. Plity 22, 26: prokat {g.PLATE_ALLOY}, t = 20;",
        "   frezerovat obe ploskosti v 18 +-0,1,",
        "   ploskostnost kazhdoj storony <= 0,05 na detali.",
        "3. Truba 17: stal 100x50x4, shov truby - na nizhnej",
        "   stenke; levyj torets podrezat, perpendikulyarnost 0,1;",
        "   pravyj skos ostavit otkrytym, bez zaglushki.",
        "   Dostup k gajkam K1 cherez skos (klyuch 13):",
        "   30 / 50 ot sreza do osi nizhnej / verhnej gajki.",
        "   grani pod polosy 5.2 i plity 19 - neploskostnost",
        "   <= 0,1, inache frezerovat ili podlivka epoksidnoj;",
        "   otv. v perednej stenke sverlit po polose 5.2 kak",
        "   po konduktoru; grunt/kraska.",
        "4. Profil 14 - kak list 2 bazy: 6060/6063-T6, rezba M8",
        "   metchikom v serdechnike bez rassverlivaniya.",
        "5. Plita 8 + scheki 15 - St3 / S235;",
        "   svarnye uzly obrabatyvat posle svarki (list 1, 2a).",
        "6. Kromki pritupit. Pazy profilya - uslovno.",
    ], step=4.4)


# ---------------------- лист 3: мелкие детали 1:1 ----------------------
def sheet3(msp, ox):
    # ---- поз. 8: опорная плита ----
    d = Det(msp, ox + 50, 360, 1)
    d.title("Poz. 8  Plita opornaya, stal 10   1 + 1 zerk.   M 1:1", dv=198)
    inner = g.GANTRY_PLATE_X0
    width = g.GANTRY_PLATE_W
    post_x = g.RAIL_X - inner
    bracket_x = g.Y_BR_MOUNT_X - inner
    d.rect(0, 0, width, 160)
    for u, w in ((194 - inner, 200 - inner), (240 - inner, width)):
        d.rect(u, 0, w, 160, "Tonkie")
    d.rect(200 - inner, 70, 240 - inner, 150, "Nevidimye")  # стойка 14
    for u in (202 - inner, 238 - inner):                   # внутренние швы только перед стойкой
        d.line(u, 0, u, 65, "Tonkie")
    d.leader(202 - inner, 40, -10, -75, "vnutri paza shov - tolko 0...65")
    text(msp, "stojka", d.X(post_x), d.Y(110), TS, align="CENTER")
    for u in (post_x - 13, post_x + 13):
        for v in (17, 43, 117, 143):
            cbore(d, u, v, 4.5, 8, mark=False)
    d.hole(post_x, 90, 9)
    d.msp.add_circle(d.P(post_x, 90), 7, dxfattribs={"layer": "Nevidimye"})
    for v in g.Y_BR_MOUNT_ROWS:
        d.hole(bracket_x, v, 5.5)
    d.hdim(0, width, 160, 30)
    d.hdim(0, post_x - 13, 160, 9)
    d.hdim(post_x - 13, post_x + 13, 160, 9)
    d.hdim(0, post_x, 160, 18)
    d.hdim(0, bracket_x, 0, -9)
    d.hdim(200 - inner, 240 - inner, 0, -9, "40 +0,1/+0,3")
    d.vdim(0, 17, 0, -8)
    d.vdim(17, 43, 0, -8)
    d.vdim(43, 117, 0, -8)
    d.vdim(117, 143, 0, -8)
    d.vdim(0, 90, 0, -17)
    row1, row2 = g.Y_BR_MOUNT_ROWS
    d.vdim(0, row1, width, 8)
    d.vdim(row1, row2, width, 8)
    d.vdim(0, 160, width, 17)
    d.leader(post_x + 13, 143, 22, 12, "8 otv. D4,5, tsek. D8 gl. 4,5 sverhu (K4)")
    d.leader(post_x, 90, 40, 6, "D9, tsek. D14 gl. 5 SNIZU (K3, DIN 7984)")
    d.leader(bracket_x, row2, 30, -10, "2 otv. D5,5 (16.1, K12)")
    text(msp, "vid sverhu, pravaya; pered - vnizu,", d.X(0), d.Y(-18), TS)
    text(msp, "vnutr. kromka - sleva; scheki 15 - tonko", d.X(0), d.Y(-23), TS)
    e = Det(msp, ox + 175, 360, 1)
    e.rect(0, 0, 9, 160)
    e.hdim(0, 9, 160, 9, "9 +-0,1")
    text(msp, "list 10; posle svarki", e.X(0), e.Y(-8), TS)
    text(msp, "frezerovat niz v t = 9", e.X(0), e.Y(-13), TS)

    # ---- поз. 15: щека ----
    d = Det(msp, ox + 225, 430, 1)
    d.title("Poz. 15  Scheka, stal 6   4 sht.   M 1:1", dv=128)
    d.rect(0, 0, 160, 100)
    for u in (90, 130):
        for v in (30, 75):
            d.hole(u, v, 9)
    d.hdim(0, 160, 100, 20)
    d.hdim(0, 90, 100, 10)
    d.hdim(90, 130, 100, 10)
    d.vdim(0, 30, 160, 8)
    d.vdim(30, 75, 160, 8)
    d.vdim(0, 100, 160, 16)
    d.leader(130, 30, 12, -40, "4 otv. D9")
    text(msp, "niz - k plite 8: razdelka snaruzhi 30x4, shov katet 6;", d.X(0), d.Y(-10), TS)
    text(msp, "pered - sleva; t = 6", d.X(0), d.Y(-15), TS)

    # ---- поз. 16.1: DSG на двух пластинах с полным нахлёстом ----
    top = g.BASE_TOP + g.STRIP + g.CAR_H
    stand_h = top - g.Y_BR_STAND_Z0
    lap_z0 = top - g.Y_BR_LAP_H
    dq0, dq1 = (g.Y_AXIS_Z + side * g.DSG_MOUNT_Z / 2 - g.Y_BR_STAND_Z0 for side in (-1, 1))
    lv0, lv1 = (z - lap_z0 for z in g.Y_BR_LAP_ROWS)
    u0, u1 = g.Y_BR_HOLES
    d = Det(msp, ox + 440, 422, 1)
    d.title("Poz. 16.1  DSG1605/1610, stojka i nakladka D16T   2 komplekta   M 1:1", dv=140)
    d.rect(0, 0, g.DSG_L, stand_h)
    for u in g.Y_BR_HOLES:
        for z in g.Y_BR_LAP_ROWS:
            d.hole(u, z - g.Y_BR_STAND_Z0, 5, thread=True)
        for v in (dq0, dq1):
            cbore(d, u, v, 5.5, g.DSG_SADDLE_CBORE)
    d.hdim(0, g.DSG_L, stand_h, 16)
    d.hdim(0, u0, stand_h, 8)
    d.hdim(u0, u1, stand_h, 8)
    d.vdim(0, stand_h, 0, -15)
    d.vdim(0, dq0, 0, -7)
    d.vdim(dq0, dq1, 0, -7)
    d.vdim(g.Y_BR_LAP_ROWS[0] - g.Y_BR_STAND_Z0, g.Y_BR_LAP_ROWS[1] - g.Y_BR_STAND_Z0, g.DSG_L, 7)
    d.vdim(g.Y_BR_LAP_ROWS[1] - g.Y_BR_STAND_Z0, stand_h, g.DSG_L, 7)
    text(msp, "Stojka t=9, vid snaruzhi", d.X(0), d.Y(-8), TS)
    text(msp, "verh: 4 M5 skvoz (K17)", d.X(0), d.Y(-14), TS)
    text(msp, "niz: 4 D5,5, tsek. D9 gl. 5,5 (K18)", d.X(0), d.Y(-20), TS)

    e = Det(msp, ox + 516, 487, 1)
    e.rect(0, 0, g.DSG_L, g.Y_BR_LAP_H)
    for u in g.Y_BR_HOLES:
        for v in (lv0, lv1):
            e.hole(u, v, 5.5)
        vbore(e, u, g.Y_BR_LAP_H - g.Y_BR_TOP_TAP, g.Y_BR_LAP_H, 4.2)
    e.hdim(0, g.DSG_L, g.Y_BR_LAP_H, 16)
    e.hdim(0, u0, g.Y_BR_LAP_H, 8)
    e.hdim(u0, u1, g.Y_BR_LAP_H, 8)
    e.vdim(0, lv0, 0, -7)
    e.vdim(lv0, lv1, 0, -7)
    e.vdim(0, g.Y_BR_LAP_H, g.DSG_L, 7)
    text(msp, "Nakladka t=10; 4 D5,5 skvoz (K17)", e.X(0), e.Y(-7), TS)
    text(msp, "Sverhu: 2 M5 gl. 13, sverlit max 16;", e.X(0), e.Y(-13), TS)
    text(msp, "4 ot vnutrennej plasti, K12.", e.X(0), e.Y(-19), TS)

    f = Det(msp, ox + 572, 422, 1)
    holder_lo = g.Y_AXIS_Z - g.DSG_W / 2 - g.Y_BR_STAND_Z0
    holder_hi = holder_lo + g.DSG_W
    stand = g.DSG_H
    stand_outer = stand + g.Y_BR_STAND_T
    lap_inner = stand - g.Y_BR_LAP_T
    f.rect(stand, 0, stand_outer, stand_h)
    f.rect(lap_inner, stand_h - g.Y_BR_LAP_H, stand, stand_h)
    f.line(lap_inner - 8, stand_h, stand_outer + 8, stand_h)
    poly(f, [(stand - u, v) for u, v in dsg_profile(0, stand, holder_lo, holder_hi)])
    f.hole(stand - g.DSG_AXIS_H, g.Y_AXIS_Z - g.Y_BR_STAND_Z0, 2 * g.NUT_R)
    for du, dv in g.DSG_FACE_HOLES:
        f.hole(stand - g.DSG_AXIS_H + du, g.Y_AXIS_Z - g.Y_BR_STAND_Z0 + dv, 5, thread=True, mark=False)
    f.hdim(lap_inner, stand, stand_h, 8)
    f.hdim(stand, stand_outer, stand_h, 8)
    text(msp, "Sborka, pravaya, ot BF12", f.X(0), f.Y(-8), TS)
    text(msp, "vtoroj uzel - zerkalno", f.X(0), f.Y(-14), TS)
    text(msp, "k tsentru - sleva", f.X(0), f.Y(-20), TS)
    notes(msp, d.X(0), d.Y(-31), [
        "Po 2 detali iz D16T t=10. Stojku obrabotat do t=9.",
        "DSG k stojke: 4 M5x12 s naruzhnoj storony (K18).",
        "Nahlyost 40x46: 4 M5x18 iznutri (K17), potom oba verhnih",
        "tortsa obrabotat vmeste, prileganie k plite 8 bez zazora.",
        "K plite 8: 2 M5x20 sverhu (K12), stojka upiraetsya tortsom.",
        "Flanets k BF12, lyski vertikalno: 6 M5x16 (K11).",
    ])

    # ---- поз. 16.2: DSG с двумя проставками ----
    d = Det(msp, ox + 640, 430, 1)
    d.title("Poz. 16.2  DSG1605/1610 + 2 prostavki D16T   M 1:1", dv=77)
    stack = 2 * g.DSG_SPACER_T
    w = g.DSG_W
    axis = stack + g.DSG_AXIS_H
    d.rect(0, 0, g.DSG_SPACER_T, w)
    d.rect(g.DSG_SPACER_T, 0, stack, w)
    poly(d, dsg_profile(stack, stack + g.DSG_H, 0, w))
    d.hole(axis, w / 2, 2 * g.NUT_R)
    r = g.DSG_BOLT_CIRCLE / 2
    for du, dv in g.DSG_FACE_HOLES:
        d.hole(axis + du, w / 2 + dv, 5, thread=True, mark=False)
    d.hdim(0, axis, w, 17)
    d.hdim(0, stack, 0, -8, "38,5 nom.")
    d.hdim(stack, stack + g.DSG_H, 0, -8)
    d.leader(axis, w / 2 + r, 22, 18, "6 M5 po D38 (K11)")
    d.leader(axis + g.NUT_R, w / 2, 14, 0, "D28 skvoz")
    text(msp, "vid ot BK12; sleva - k supportu 22", d.X(0), d.Y(-17), TS)

    e = Det(msp, ox + 650, 335, 1)
    e.title("Prostavka D16T   2 sht.", dv=73)
    e.rect(0, 0, g.DSG_L, w)
    for sx in (-1, 1):
        for sz in (-1, 1):
            e.hole((g.DSG_L + sx * g.DSG_MOUNT_X) / 2, (w + sz * g.DSG_MOUNT_Z) / 2, 5.5)
    e.hdim(0, g.DSG_L, w, 15)
    e.hdim(8, 32, w, 7)
    e.hdim(0, 8, 0, -7)
    e.vdim(0, 6, 0, -8)
    e.vdim(6, 46, 0, -8)
    e.vdim(0, w, g.DSG_L, 8)
    e.leader(32, 6, 9, -13, "4 otv. D5,5 skvoz (K16)")
    notes(msp, ox + 710, 386, [
        "Dve zagotovki iz plity 20; tolshchina",
        "kazhdoj 19,25 nom. Paket obrabotat po osi:",
        "t = 58,5 minus fakt. vysota osi DSG (20 +-0,2).",
        "Parallelnost ploskostej <= 0,05.",
        "4 vinta M5x60 speredi cherez support i paket;",
        "zahod v DSG 9 nom., glubina rezby 12.",
        f"Privalochnaya ploskost flantsa: X {g.X_NUT_FACE:+g} ot osi",
        "supporta, k BK12. Lyski flantsa - speredi i szadi.",
    ])

    # ---- поз. 16.3: кронштейн гайки Z ----
    d = Det(msp, ox + 50, 150, 1)
    d.title("Poz. 16.3  Kronshtejn gajki Z, Al   1 sht.   M 1:1", dv=50)
    a0 = math.degrees(math.asin(3 / 14.25))
    w = math.sqrt(14.25 ** 2 - 9)
    d.line(0, 0, 50 - w, 0)
    d.line(50 + w, 0, 100, 0)
    d.line(100, 0, 100, 26)
    d.line(100, 26, 0, 26)
    d.line(0, 26, 0, 0)
    msp.add_arc(d.P(50, 3), 14.25, -a0, 180 + a0, dxfattribs={"layer": "Rama"})
    d.line(50, -3, 50, 20, "Osevye")
    for u in (10, 90):
        vbore(d, u, 0, 12, 5)
    d.hdim(0, 100, 26, 16)
    d.hdim(0, 50, 26, 8)
    d.hdim(10, 90, 0, -9)
    d.vdim(0, 3, 100, 8)
    d.vdim(0, 26, 100, 16)
    d.leader(50, 8, 30, -26, "D28,5 H8, os v 3 ot perednej grani")
    text(msp, "vid sverhu; pered (k plite Z) - vnizu", d.X(0), d.Y(-24), TS)
    e = Det(msp, ox + 50, 60, 1)
    e.rect(0, 0, 100, 30)
    for u in (10, 90):
        for v in (7, 23):
            e.hole(u, v, 6, thread=True)
    for u in (50 - w, 50 + w):
        e.line(u, 0, u, 30)
    e.hdim(50 - w, 50 + w, 30, 8, "27,9")
    e.vdim(0, 7, 100, 8)
    e.vdim(7, 23, 100, 8)
    e.vdim(0, 30, 100, 16)
    e.leader(90, 23, 16, 14, "4 otv. M6 gl. 12 (K15, L=22)")
    text(msp, "vid speredi; 3 otv. M5 sverhu - po flantsu (K11)", e.X(0), e.Y(-10), TS)

    # ---- поз. 19.1 ----
    d = Det(msp, ox + 215, 205, 1)
    extension_u = g.X_EXTENSION_MOUNT - g.X_BK_PLATE_START
    d.title("Poz. 19.1  Plita BK12 X, D16T 10   1 sht.   M 1:1", dv=97)
    d.rect(0, 0, 85, 60)
    for v in (7, 53):
        d.hole(g.X_BK_MOUNT, v, 5, thread=True)
    for u, v in ((10, 15), (10, 45), (32.5, 30),
                 (extension_u, 30 - g.X_EXTENSION_MOUNT_DY), (extension_u, 30 + g.X_EXTENSION_MOUNT_DY)):
        cbore(d, u, v, 5.5, 10.4, mark=False)
    for v in (22, 38):
        hbore(d, 73, 85, v, 4.2)
    d.hdim(0, 85, 60, 18)
    d.hdim(0, 10, 60, 9)
    d.hdim(0, 32.5, 0, -9)
    d.hdim(0, extension_u, 0, -16)
    d.hdim(0, g.X_BK_MOUNT, 60, 27)
    d.vdim(0, 7, 0, -8)
    d.vdim(7, 53, 0, -8)
    d.vdim(15, 45, 85, 8)
    d.vdim(0, 15, 85, 8)
    d.vdim(22, 38, 85, 16)
    d.vdim(0, 60, 85, 24)
    d.leader(g.X_BK_MOUNT, 53, 30, 18, "2 otv. M5 skvoz (BK12)")
    d.leader(extension_u, 15, 8, -36, "5 otv. D5,5 zenk. D10,4x90 sverhu (K8)")
    d.leader(79, 22, 10, -26, "2 otv. M5 gl. 12 v tortse (19.3)")
    text(msp, f"Krepezh BK12: u = {g.X_BK_MOUNT:g}; levyj kraj - k tsentru", d.X(0), d.Y(-32), TS)

    # ---- поз. 19.2 ----
    d = Det(msp, ox + 360, 205, 1)
    d.title("Poz. 19.2  Plita BF12 X, D16T 10   1 sht.", dv=88)
    d.rect(0, 0, 40, 60)
    for v in (7, 53):
        d.hole(10, v, 5, thread=True)
    for u, v in ((30, 15), (30, 45), (10, 30)):
        cbore(d, u, v, 5.5, 10.4, mark=False)
    d.hdim(0, 40, 60, 18)
    d.hdim(0, 10, 60, 9)
    d.hdim(10, 30, 60, 9)
    d.vdim(0, 7, 0, -8)
    d.vdim(7, 53, 0, -8)
    d.vdim(15, 45, 40, 8)
    d.vdim(0, 60, 40, 16)
    d.leader(10, 53, 22, 18, "2 otv. M5 (BF12)")
    d.leader(30, 15, 8, -22, "3 otv. D5,5 zenk. D10,4")
    text(msp, "levyj kraj - torets balki", d.X(0), d.Y(-32), TS)

    # ---- поз. 19.3 ----
    d = Det(msp, ox + 470, 175, 1)
    d.title("Poz. 19.3  Plita motora X, D16T 10   1 sht.", dv=112)
    d.rect(0, 0, 60, 85)
    d.hole(30, 50, 39)
    for du in (-CS, CS):
        for dv in (-CS, CS):
            d.hole(30 + du, 50 + dv, 5, thread=True, mark=False)
    for u in (22, 38):
        cbore(d, u, 20, 5.5, 10.4, mark=False)
    d.hdim(0, 60, 85, 18)
    d.hdim(30 - CS, 30 + CS, 85, 9, "47,14")
    d.hdim(22, 38, 0, -9)
    d.vdim(0, 20, 60, 8)
    d.vdim(0, 50, 60, 16)
    d.vdim(50 - CS, 50 + CS, 0, -8, "47,14")
    d.vdim(0, 85, 60, 24)
    d.leader(30 + CS, 50 - CS, 30, -20, "4 otv. M5 skvoz (motor)")
    d.leader(38, 20, 30, -26, "2 otv. D5,5, zenk. so st. motora (K8)")
    text(msp, "D39 H11 - poyasok motora D38,1", d.X(0), d.Y(-24), TS)

    # ---- поз. 19.4 ----
    d = Det(msp, ox + 610, 175, 1)
    d.title(f"Poz. 19.4  Plita motora Z, D16T {g.Z_MOTOR_PLATE_T}   1 sht.", dv=107)
    d.rect(0, 0, 70, 80)
    d.hole(35, 35, 39)
    for du in (-CS, CS):
        for dv in (-CS, CS):
            d.hole(35 + du, 35 + dv, 5, thread=True, mark=False)
    mount_y = 60 + Z_MOTOR_MOUNT
    for u in (10, 35, 60):
        cbore(d, u, mount_y, 5.5, 10.4, mark=False)
    d.line(0, 60, 70, 60, "Tonkie")
    d.hdim(0, 70, 80, 18)
    d.hdim(10, 60, 80, 9)
    d.hdim(35 - CS, 35 + CS, 0, -9, "47,14")
    d.vdim(0, 35, 70, 8)
    d.vdim(60, 80, 70, 16)
    d.vdim(0, 80, 70, 24)
    d.leader(60, mount_y, 18, -48, f"3 otv. D5,5 zenk. K8 M5x20, Y = {mount_y:g}")
    text(msp, "D39 H11; 4 otv. M5 (motor)", d.X(0), d.Y(-22), TS)
    text(msp, "tonkaya - gran supporta 22", d.X(0), d.Y(-27), TS)

    # ---- поз. 28: монтажный вид покупного держателя ----
    d = Det(msp, ox + 330, 20, 1)
    d.title("Poz. 28  Darxton YD80 (pokupnoj), montazhnyj vid   M 1:1", dv=143)
    d.rect(0, 0, g.YD80_W, g.YD80_L)
    d.line(g.YD80_W / 2, -4, g.YD80_W / 2, g.YD80_L + 4, "Osevye")
    hole_left, hole_right = (g.YD80_W / 2 - g.YD80_HOLE_X, g.YD80_W / 2 + g.YD80_HOLE_X)
    rows = [v - g.YD80_Z0 for v in g.YD80_HOLE_ROWS]
    for u in (hole_left, hole_right):
        for v in rows:
            cbore(d, u, v, 6.8, 12, mark=False)
    d.hdim(hole_left, hole_right, g.YD80_L, 9)
    d.hdim(0, g.YD80_W, g.YD80_L, 17)
    d.vdim(0, g.YD80_L, g.YD80_W, 17)
    d.vdim(rows[0], rows[-1], g.YD80_W, 8, "3x35=105")
    notes(msp, d.X(159), d.Y(26), [
        "D80; os shpindelya v 53 ot plity Z.",
        "8 otv. D6,8, tsek. D12 (K13).",
        "Otstup krajnego ryada (7,5) sverit po detali.",
    ])


# ---------------------- вывод ----------------------
def main():
    g.check_collisions()
    doc = g.setup_doc()
    ds = doc.dimstyles.new("T1")
    for k, v in dict(dimtxsty="CHERT", dimdec=2, dimzin=8, dimdsep=ord(","), dimlfac=1).items():
        ds.dxf.set(k, v)
    g.apply_dim_defaults(doc, dimtxt=t.DIM_TXT, dimasz=2.5, dimexo=1, dimexe=1.5, dimgap=0.8)
    doc.header["$LTSCALE"] = 0.4
    msp = doc.modelspace()

    draw_assembly(msp)
    y = table(msp, 625, 585, [0, 12, 120, 152, 162, 211], ["Poz.", "Naimenovanie", "Razmer", "Kol.", "Primech."],
              ASM_BOM, rh=5.0)
    notes(msp, 625, y - 6, ASM_NOTES, step=4.1)
    frame(msp, SHEETS[0], "Portal s osyami X i Z. Sborka", f"Spec. {g.REVISION}. Detali - listy 2, 3", "1:2,5; 1:2", "1 / 3")
    sheet2(msp, SHEETS[1])
    frame(msp, SHEETS[1], "Portal. Detali", f"Spec. {g.REVISION}. Sborka - list 1", "1:2", "2 / 3")
    sheet3(msp, SHEETS[2])
    frame(msp, SHEETS[2], "Portal. Detali", f"Spec. {g.REVISION}. Sborka - list 1", "1:1", "3 / 3")

    auditor = doc.audit()
    if auditor.has_errors:
        raise SystemExit(f"Ошибки DXF: {auditor.errors}")
    doc.saveas(OUT.with_suffix(".dxf"), encoding="utf-8")

    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.COLOR,
                        min_lineweight=0.15, lineweight_scaling=1.0)
    with PdfPages(OUT.with_suffix(".pdf")) as pdf:
        for ox in SHEETS:
            fig = plt.figure(figsize=(W / 25.4, H / 25.4))
            ax = fig.add_axes([0, 0, 1, 1])
            Frontend(RenderContext(doc), MatplotlibBackend(ax, adjust_figure=False), config=cfg).draw_layout(msp)
            ax.set_xlim(ox, ox + W)
            ax.set_ylim(0, H)
            pdf.savefig(fig)
            plt.close(fig)
    print("OK:", OUT.with_suffix(".dxf").name, OUT.with_suffix(".pdf").name)


if __name__ == "__main__":
    main()
