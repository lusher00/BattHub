#!/usr/bin/env python3
"""Symbols, sheet model, connection checks and KiCad 7 file writer used by gen_schematic.py.

Taken from the generator of BusBar, a related board. gen_schematic.py rewrites the names of the files and symbols.
"""
import sys, uuid, os, itertools

NS = uuid.UUID("6c1b0c1e-0000-4000-8000-0000b05ba400")
def U(*k): return str(uuid.uuid5(NS, "/".join(str(x) for x in k)))
def n(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s
def q(s): return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
FONT = "(font (size 1.27 1.27))"
STROKE = "(stroke (width 0.254) (type default)) (fill (type none))"
def poly(*pts, fill="none"):
    return "(polyline (pts %s) (stroke (width 0.254) (type default)) (fill (type %s)))" % (
        " ".join("(xy %s %s)" % (n(x), n(y)) for x, y in pts), fill)
def rect(x1, y1, x2, y2, fill="none"):
    return "(rectangle (start %s %s) (end %s %s) (stroke (width 0.254) (type default)) (fill (type %s)))" % (n(x1), n(y1), n(x2), n(y2), fill)
def circ(x, y, r):
    return "(circle (center %s %s) (radius %s) %s)" % (n(x), n(y), n(r), STROKE)

class Sym:
    def __init__(s, name, prefix, gfx, pins, bbox, power=False, show_names=False, show_nums=False, units=None, name_off=0.508):
        s.name, s.prefix, s.gfx, s.pins, s.bbox = name, prefix, gfx, pins, bbox
        s.power, s.show_names, s.show_nums, s.units, s.name_off = power, show_names, show_nums, units, name_off
    def pin_sexpr(s, p):
        num, name, x, y, ang, ln, et = p[:7]
        hide = " hide" if (len(p) > 7 and p[7]) else ""
        return "(pin %s line (at %s %s %s) (length %s)%s (name %s (effects %s)) (number %s (effects %s)))" % (
            et, n(x), n(y), ang, n(ln), hide, q(name), FONT, q(num), FONT)
    def lib(s, prefix):
        nm = (prefix + ":" if prefix else "") + s.name
        o = ["(symbol %s%s%s (pin_names (offset %s)%s) (in_bom %s) (on_board %s)" % (
            q(nm), " (power)" if s.power else "", "" if s.show_nums else " (pin_numbers hide)", n(s.name_off),
            "" if s.show_names else " hide", "no" if s.power else "yes", "no" if s.power else "yes")]
        o.append("(property \"Reference\" %s (at 0 0 0) (effects %s%s))" % (q(s.prefix), FONT, " hide" if s.power else ""))
        o.append("(property \"Value\" %s (at 0 0 0) (effects %s))" % (q(s.name), FONT))
        o.append("(property \"Footprint\" \"\" (at 0 0 0) (effects %s hide))" % FONT)
        o.append("(property \"Datasheet\" \"\" (at 0 0 0) (effects %s hide))" % FONT)
        if s.units:
            for u, (g, pins) in enumerate(s.units, 1):
                o.append("(symbol %s %s %s)" % (q("%s_%d_1" % (s.name, u)), " ".join(g), " ".join(s.pin_sexpr(p) for p in pins)))
        else:
            o.append("(symbol %s %s)" % (q(s.name + "_0_1"), " ".join(s.gfx)))
            o.append("(symbol %s %s)" % (q(s.name + "_1_1"), " ".join(s.pin_sexpr(p) for p in s.pins)))
        o.append(")")
        return "\n".join(o)
    def unit_pins(s, unit): return s.units[unit - 1][1] if s.units else s.pins

SY = {}
def add(sym): SY[sym.name] = sym
P = "passive"
add(Sym("R_H", "R", [rect(-2.54, -1.016, 2.54, 1.016)],
        [("1", "~", -3.81, 0, 0, 1.27, P), ("2", "~", 3.81, 0, 180, 1.27, P)], (-2.54, -1.016, 2.54, 1.016)))
add(Sym("R_V", "R", [rect(-1.016, -2.54, 1.016, 2.54)],
        [("1", "~", 0, 3.81, 270, 1.27, P), ("2", "~", 0, -3.81, 90, 1.27, P)], (-1.016, -2.54, 1.016, 2.54)))
add(Sym("FUSE_H", "F", [rect(-2.54, -1.016, 2.54, 1.016), poly((-2.54, 0), (2.54, 0))],
        [("1", "~", -3.81, 0, 0, 1.27, P), ("2", "~", 3.81, 0, 180, 1.27, P)], (-2.54, -1.016, 2.54, 1.016)))
add(Sym("C_V", "C", [poly((-2.032, 0.762), (2.032, 0.762)), poly((-2.032, -0.762), (2.032, -0.762))],
        [("1", "~", 0, 3.81, 270, 3.048, P), ("2", "~", 0, -3.81, 90, 3.048, P)], (-2.032, -0.762, 2.032, 0.762)))
add(Sym("C_H", "C", [poly((-0.762, -2.032), (-0.762, 2.032)), poly((0.762, -2.032), (0.762, 2.032))],
        [("1", "~", -3.81, 0, 0, 3.048, P), ("2", "~", 3.81, 0, 180, 3.048, P)], (-0.762, -2.032, 0.762, 2.032)))
for _n in ("R_V", "C_V"):                                    # the same with pin 2 on top
    _b = SY[_n]; _s = Sym(_n + "F", _b.prefix, _b.gfx, [({"1": "2", "2": "1"}[p[0]],) + tuple(p[1:]) for p in _b.pins], _b.bbox); _s.base = _n; add(_s)
# diodes: pin 1 = K, pin 2 = A
add(Sym("D_V_KT", "D", [poly((-1.27, -1.27), (1.27, -1.27), (0, 1.27), (-1.27, -1.27)), poly((-1.27, 1.27), (1.27, 1.27))],
        [("1", "K", 0, 3.81, 270, 2.54, P), ("2", "A", 0, -3.81, 90, 2.54, P)], (-1.27, -1.27, 1.27, 1.27)))
add(Sym("DZ_V_KT", "D", [poly((-1.27, -1.27), (1.27, -1.27), (0, 1.27), (-1.27, -1.27)),
                          poly((-1.778, 0.762), (-1.27, 1.27), (1.27, 1.27), (1.778, 1.778))],
        [("1", "K", 0, 3.81, 270, 2.54, P), ("2", "A", 0, -3.81, 90, 2.54, P)], (-1.778, -1.27, 1.778, 1.778)))
add(Sym("D_V_AT", "D", [poly((-1.27, 1.27), (1.27, 1.27), (0, -1.27), (-1.27, 1.27)), poly((-1.27, -1.27), (1.27, -1.27))],
        [("2", "A", 0, 3.81, 270, 2.54, P), ("1", "K", 0, -3.81, 90, 2.54, P)], (-1.27, -1.27, 1.27, 1.27)))
add(Sym("D_H_AK", "D", [poly((-1.27, 1.27), (-1.27, -1.27), (1.27, 0), (-1.27, 1.27)), poly((1.27, 1.27), (1.27, -1.27))],
        [("2", "A", -3.81, 0, 0, 2.54, P), ("1", "K", 3.81, 0, 180, 2.54, P)], (-1.27, -1.27, 1.27, 1.27)))
add(Sym("DZ_V_AT", "D", [poly((-1.27, 1.27), (1.27, 1.27), (0, -1.27), (-1.27, 1.27)), poly((-1.778, -1.778), (-1.27, -1.27), (1.27, -1.27), (1.778, -0.762))],
        [("2", "A", 0, 3.81, 270, 2.54, P), ("1", "K", 0, -3.81, 90, 2.54, P)], (-1.778, -1.778, 1.778, 1.27)))
# FETs: pin 1 = G, 2 = S, 3 = D
add(Sym("NFET_V_GR", "Q", [circ(0.635, 0, 2.794), poly((1.905, -1.905), (1.905, 1.905)), poly((1.27, -2.286), (1.27, 2.286)),
                            poly((0, 2.54), (0, 1.778), (1.27, 1.778)), poly((0, -2.54), (0, -1.778), (1.27, -1.778)),
                            poly((1.27, 0), (0, 0), (0, -1.778)), poly((1.143, 0), (0.381, 0.381), (0.381, -0.381), (1.143, 0), fill="outline")],
        [("1", "G", 5.08, 0, 180, 3.175, P), ("2", "S", 0, -5.08, 90, 2.54, P), ("3", "D", 0, 5.08, 270, 2.54, P)], (-2.159, -2.794, 3.429, 2.794)))
def hfet(src_left, ptype=False, gate_top=False):
    k = 1 if gate_top else -1
    sx = -1 if src_left else 1
    g = [circ(0, k * 0.635, 2.794), poly((-1.905, k * 1.905), (1.905, k * 1.905)), poly((-2.286, k * 1.27), (2.286, k * 1.27)),
         poly((-2.54, 0), (-1.778, 0), (-1.778, k * 1.27)), poly((2.54, 0), (1.778, 0), (1.778, k * 1.27)),
         poly((0, k * 1.27), (0, 0), (sx * 1.778, 0))]
    if ptype: g.append(poly((0, k * 0.127), (0.381, k * 0.889), (-0.381, k * 0.889), (0, k * 0.127), fill="outline"))
    else: g.append(poly((0, k * 1.143), (0.381, k * 0.381), (-0.381, k * 0.381), (0, k * 1.143), fill="outline"))
    pins = [("1", "G", 0, k * 5.08, 270 if gate_top else 90, 3.175, P),
            ("2", "S", sx * 5.08, 0, 0 if src_left else 180, 2.54, P),
            ("3", "D", -sx * 5.08, 0, 180 if src_left else 0, 2.54, P)]
    bb = (-2.794, min(k * 0.635 - 2.794, k * 0.635 + 2.794), 2.794, max(k * 0.635 - 2.794, k * 0.635 + 2.794))
    return g, pins, bb
g, p, b = hfet(True);  add(Sym("NFET_H_SD", "Q", g, p, b))
g, p, b = hfet(False); add(Sym("NFET_H_DS", "Q", g, p, b))
g, p, b = hfet(True, ptype=True, gate_top=True); add(Sym("PFET_H_SD_GT", "Q", g, p, b))
g, p, b = hfet(False, ptype=True, gate_top=True); add(Sym("PFET_H_DS_GT", "Q", g, p, b))
# PNP transistor, emitter left, base on top: pin 1 = B, 2 = E, 3 = C
_s = Sym("PNP_H_EC_BT", "Q", [circ(0, 0.635, 2.794), poly((-1.905, 1.905), (1.905, 1.905)), poly((-0.762, 1.905), (-2.54, 0)), poly((0.762, 1.905), (2.54, 0)),
                              poly((-0.95, 1.7), (-1.9, 1.25), (-1.45, 0.8), (-0.95, 1.7), fill="outline")],
         [("1", "B", 0, 5.08, 270, 3.175, P), ("2", "E", -5.08, 0, 0, 2.54, P), ("3", "C", 5.08, 0, 180, 2.54, P)], (-2.794, -2.159, 2.794, 3.429)); _s.base = "PFET_H_SD_GT"; add(_s)
add(Sym("TP_UP", "TP", [circ(0, 3.302, 0.762)], [("1", "~", 0, 0, 90, 2.54, P)], (-0.762, 2.54, 0.762, 4.064)))
add(Sym("CONN1L", "J", [rect(-2.54, -1.27, 2.54, 1.27, fill="background")],
        [("1", "1", -5.08, 0, 0, 2.54, P)], (-2.54, -1.27, 2.54, 1.27)))
add(Sym("CONN1", "J", [rect(-2.54, -1.27, 2.54, 1.27, fill="background")],
        [("1", "1", 5.08, 0, 180, 2.54, P)], (-2.54, -1.27, 2.54, 1.27)))
add(Sym("CONN2", "J", [rect(-2.54, -3.81, 2.54, 1.27, fill="background")],
        [("1", "1", -5.08, 0, 0, 2.54, P), ("2", "2", -5.08, -2.54, 0, 2.54, P)], (-2.54, -3.81, 2.54, 1.27), show_nums=True))
add(Sym("CONN9U", "J", None, None, (-2.54, -1.27, 2.54, 1.27), show_nums=True,
        units=[([rect(-2.54, -1.27, 2.54, 1.27, fill="background")], [(str(i), str(i), 5.08, 0, 180, 2.54, P)]) for i in range(1, 10)]))
add(Sym("VSS", "#PWR", [poly((0, 0), (0, -1.27)), poly((-1.27, -1.27), (1.27, -1.27))],
        [("1", "VSS", 0, 0, 270, 0, "power_in", True)], (-1.27, -1.27, 1.27, 0), power=True))
add(Sym("GND", "#PWR", [poly((0, 0), (0, -1.27)), poly((-1.27, -1.27), (1.27, -1.27), (0, -2.54), (-1.27, -1.27))],
        [("1", "GND", 0, 0, 270, 0, "power_in", True)], (-1.27, -2.54, 1.27, 0), power=True))
add(Sym("PWR_FLAG", "#FLG", [poly((0, 0), (0, 1.27), (-1.016, 1.905), (0, 2.54), (1.016, 1.905), (0, 1.27))],
        [("1", "pwr", 0, 0, 90, 0, "power_out")], (-1.016, 0, 1.016, 2.54), power=True))
# BQ76942, TQFP-48
L = [("39", "PDSG", 34.29), ("48", "VC10", 31.75), ("2", "VC9", 29.21), ("4", "VC8", 26.67), ("6", "VC7", 24.13),
     ("8", "VC6", 21.59), ("10", "VC5", 19.05), ("12", "VC4", 16.51), ("13", "VC3", 13.97), ("14", "VC2", 11.43),
     ("15", "VC1", 8.89), ("16", "VC0", 6.35), ("17", "VSS", -3.81)]
NCP = ["1", "3", "5", "7", "9", "11", "19", "44"]
R = ["46 CP1", "47 BAT", "45 CHG", "43 DSG", "42 PACK", "41 LD", "40 PCHG", "38 FUSE", "37 BREG", "36 REGIN", "35 REG1",
     "34 REG2", "24 REG18", "21 TS1", "22 TS2", "23 TS3", "25 ALERT", "26 SCL", "27 SDA", "28 HDQ", "29 CFETOFF",
     "30 DFETOFF", "31 DCHG", "32 DDSG", "33 RST_SHUT", None, "20 SRN", "18 SRP"]
pins = [(num, nm, -17.78, y, 0, 2.54, P) for num, nm, y in L]
pins += [(num, "NC", -17.78, -13.97 - 2.54 * i, 0, 2.54, "no_connect") for i, num in enumerate(NCP)]
pins += [(r.split()[0], r.split()[1], 17.78, 31.75 - 2.54 * i, 180, 2.54, P) for i, r in enumerate(R) if r]
add(Sym("BQ76942", "U", [rect(-15.24, -39.37, 15.24, 36.83, fill="background")], pins, (-15.24, -39.37, 15.24, 36.83),
        show_names=True, show_nums=True))

# ---------------------------------------------------------------- more symbols
add(Sym("L_H", "L", [poly((-5.08, 0), (-3.81, 0)), poly((3.81, 0), (5.08, 0)),
                     "(arc (start -3.81 0) (mid -2.54 1.27) (end -1.27 0) %s)" % STROKE, "(arc (start -1.27 0) (mid 0 1.27) (end 1.27 0) %s)" % STROKE,
                     "(arc (start 1.27 0) (mid 2.54 1.27) (end 3.81 0) %s)" % STROKE],
        [("1", "~", -5.08, 0, 0, 0, P), ("2", "~", 5.08, 0, 180, 0, P)], (-3.81, -0.3, 3.81, 1.4)))
add(Sym("D_H_KA", "D", [poly((1.27, 1.27), (1.27, -1.27), (-1.27, 0), (1.27, 1.27)), poly((-1.27, 1.27), (-1.27, -1.27))],
        [("1", "K", -3.81, 0, 0, 2.54, P), ("2", "A", 3.81, 0, 180, 2.54, P)], (-1.27, -1.27, 1.27, 1.27)))
add(Sym("TVS_H", "D", [poly((-1.27, 1.27), (-1.27, -1.27), (0, 0), (-1.27, 1.27)), poly((1.27, 1.27), (1.27, -1.27), (0, 0), (1.27, 1.27)), poly((0, 1.27), (0, -1.27))],
        [("1", "~", -3.81, 0, 0, 2.54, P), ("2", "~", 3.81, 0, 180, 2.54, P)], (-1.27, -1.27, 1.27, 1.27)))
add(Sym("SW_H", "SW", [circ(-1.905, 0, 0.381), circ(1.905, 0, 0.381), poly((-1.905, 1.27), (1.905, 1.27)), poly((0, 1.27), (0, 2.286))],
        [("1", "~", -3.81, 0, 0, 1.524, P), ("2", "~", 3.81, 0, 180, 1.524, P)], (-2.286, -0.4, 2.286, 2.286)))
add(Sym("NFET_V_GL", "Q", [circ(-0.635, 0, 2.794), poly((-1.905, -1.905), (-1.905, 1.905)), poly((-1.27, -2.286), (-1.27, 2.286)),
                            poly((0, 2.54), (0, 1.778), (-1.27, 1.778)), poly((0, -2.54), (0, -1.778), (-1.27, -1.778)),
                            poly((-1.27, 0), (0, 0), (0, -1.778)), poly((-1.143, 0), (-0.381, 0.381), (-0.381, -0.381), (-1.143, 0), fill="outline")],
        [("1", "G", -5.08, 0, 0, 3.175, P), ("2", "S", 0, -5.08, 90, 2.54, P), ("3", "D", 0, 5.08, 270, 2.54, P)], (-3.429, -2.794, 2.159, 2.794)))
for nm in ("+3V3A", "+5V", "+3V3", "+3V3D"):
    add(Sym(nm, "#PWR", [poly((0, 0), (0, 1.27)), poly((-1.27, 1.27), (1.27, 1.27))],
            [("1", nm, 0, 0, 90, 0, "power_in", True)], (-1.27, 0, 1.27, 1.27), power=True))
UPSYM = ("+3V3A", "+5V", "+3V3", "+3V3D")
add(Sym("CONN2R", "J", [rect(-2.54, -6.35, 2.54, 1.27, fill="background")],
        [("1", "1", 5.08, 0, 180, 2.54, P), ("2", "2", 5.08, -5.08, 180, 2.54, P)], (-2.54, -6.35, 2.54, 1.27), show_nums=True))
add(Sym("CONN5UL", "J", None, None, (-2.54, -1.27, 2.54, 1.27), show_nums=True,
        units=[([rect(-2.54, -1.27, 2.54, 1.27, fill="background")], [(str(i), str(i), -5.08, 0, 0, 2.54, P)]) for i in range(1, 6)]))

import copy, math
def mkic(name, prefix="U", left=(), right=(), top=(), bottom=(), lp=10.16, tp=7.62, minhw=0.0):
    """Box symbol. Entries: None (gap) or (num, name[, 'nc']); num may be a list for stacked pins."""
    rows = max(len(left), len(right), 1)
    hh0 = (rows - 1) * lp / 2
    def nlen(lst): return max([len(e[1]) for e in lst if e] + [0])
    up = lambda v, g=2.54: math.ceil(v / g - 1e-9) * g
    topm = 5.08 + (up(nlen(top) * 1.1 + 1.5) if top else 0)
    botm = 5.08 + (up(nlen(bottom) * 1.1 + 1.5) if bottom else 0)
    ht, hb = hh0 + topm, hh0 + botm
    hw = max(minhw, up(((nlen(left) + nlen(right)) * 1.1 + 12) / 2), up((max(len(top), len(bottom), 1) - 1) * tp / 2 + 3.81))
    pins, pp = [], {}
    def put(e, x, y, ang):
        nums = e[0] if isinstance(e[0], (list, tuple)) else [e[0]]
        et = "no_connect" if len(e) > 2 and e[2] == "nc" else P
        for nm_ in nums: pins.append((str(nm_), e[1], x, y, ang, 2.54, et))
        assert e[1] not in pp, (name, e[1]); pp[e[1]] = (x, y)
    for i, e in enumerate(left):
        if e: put(e, -hw - 2.54, hh0 - i * lp, 0)
    for i, e in enumerate(right):
        if e: put(e, hw + 2.54, hh0 - i * lp, 180)
    for i, e in enumerate(top):
        if e: put(e, (i - (len(top) - 1) / 2) * tp, ht + 2.54, 270)
    for i, e in enumerate(bottom):
        if e: put(e, (i - (len(bottom) - 1) / 2) * tp, -hb - 2.54, 90)
    sy = Sym(name, prefix, [rect(-hw, -hb, hw, ht, fill="background")], pins, (-hw, -hb, hw, ht), show_names=True, show_nums=True)
    sy.pp, sy.hw, sy.ht, sy.hb, sy.hh0, sy.isic = pp, hw, ht, hb, hh0, True
    add(sy); return sy

mkic("BQ25756", top=[("34", "ACUV"), (["32", "33"], "VAC"), None, ("30", "ACP"), None, ("29", "ACN"), ("27", "HIDRV1"), ("26", "BTST1"), ("28", "SW1"), None,
                     ("25", "LODRV1"), None, ("21", "LODRV2"), None, ("18", "SW2"), ("20", "BTST2"), ("19", "HIDRV2"), None, None, ("14", "SRP"), None, ("13", "SRN")],
     left=[("1", "SCL"), ("2", "SDA"), ("3", "INT"), ("6", "PG"), ("4", "STAT1"), ("5", "STAT2"), ("9", "ICHG"), ("10", "ILIM_HIZ"), ("7", "CE"), ("15", "NC15", "nc"), ("16", "NC16", "nc")],
     right=[("24", "REGN"), ("23", "DRV_SUP"), ("8", "TS"), ("36", "FSW_SYNC"), ("35", "ACOV"), None, ("12", "FB"), None, ("11", "FBG"),
            ("31", "NC31", "nc")],
     bottom=[("17", "PGND"), ("22", "PGND2"), ("37", "PAD")], lp=7.62)
mkic("LM51772", top=[("36", "VIN"), None, ("22", "CSA"), None, ("21", "CSB"), ("24", "HO1"), ("25", "HB1"), ("23", "SW1"), None, ("27", "LO1"), None, ("30", "LO2"), None,
                     ("33", "SW2"), ("31", "HB2"), ("32", "HO2"), None, None, ("20", "ISNSP"), None, ("19", "ISNSN"), ("18", "VOUT")],
     left=[("37", "EN/UVLO"), None, ("38", "nRST"), ("5", "SDA"), ("6", "SCL"), ("11", "nFLT"), ("7", "MODE"), ("3", "SYNC"), ("4", "DTRK"), ("8", "CFG2"),
           ("35", "DRV1"), ("26", "NC26", "nc"), ("34", "NC34", "nc"), ("39", "NC39", "nc")],
     right=[("29", "VCC2"), ("9", "ADDR"), ("14", "FB"), ("1", "VCC1"), ("40", "BIAS"), ("12", "RT"), ("13", "COMP"), None, ("2", "SS"), ("16", "ILIMCOMP"), None,
            ("15", "VIN-FB"), ("10", "CDC")],
     bottom=[("17", "AGND"), ("28", "PGND"), ("41", "PAD")])
mkic("LM5060", top=[("2", "VIN"), ("1", "SENSE"), None, ("10", "GATE"), None, ("9", "OUT")], left=[("5", "EN"), None, ("4", "UVLO"), ("3", "OVP")],
     right=[("7", "TIMER"), ("8", "nPGD")], bottom=[("6", "GND")])
mkic("TPS54560B", left=[("2", "VIN"), ("3", "EN"), None, ("4", "RT/CLK"), ("6", "COMP"), None], right=[("1", "BOOT"), ("8", "SW"), None, ("5", "FB")],
     bottom=[(["7", "9"], "GND")])
mkic("TPS563201", left=[("3", "VIN"), ("5", "EN"), None, None], right=[("6", "BOOT"), ("2", "SW"), None, ("4", "FB")], bottom=[("1", "GND")])
mkic("BQ77216", top=[("11", "V8"), ("10", "V9"), ("9", "V10"), ("8", "V11"), ("7", "V12"), ("6", "V13"), ("5", "V14"), ("4", "V15"), ("3", "V16"), None, ("2", "VDD")],
     left=[("12", "V7"), ("13", "V6"), ("14", "V5"), ("17", "V4"), ("18", "V3"), ("19", "V2"), ("20", "V1")],
     right=[("22", "COUT"), ("23", "DOUT"), ("24", "TS"), ("1", "NC1", "nc"), ("15", "NC15", "nc"), ("16", "NC16", "nc")], bottom=[("21", "VSS")])
mkic("LM5165Y", left=[("2", "VIN"), None, ("7", "EN"), None, ("4", "SS"), ("5", "RT"), ("3", "ILIM")], right=[("1", "SW"), ("8", "VOUT"), ("6", "PGOOD"), ("9", "HYS")],
     bottom=[(["10", "11"], "GND")])
mkic("TCAN1044AV", left=[("1", "TXD"), ("4", "RXD"), ("8", "STB"), None, ("5", "VIO"), None, ("3", "VCC")], right=[None, ("7", "CANH"), ("6", "CANL"), None], bottom=[("2", "GND")])
mkic("USBLC6-2SC6", left=[("1", "IO1"), ("3", "IO2")], right=[("6", "IO1_"), ("4", "IO2_")], top=[("5", "VBUS")], bottom=[("2", "GND")])
mkic("USB_C_16P", prefix="J", right=[(["A4", "B4", "A9", "B9"], "VBUS"), None, (["A6", "B6"], "D+"), (["A7", "B7"], "D-"), None, None, ("A5", "CC1"), ("B5", "CC2"), ("A8", "SBU1", "nc"), ("B8", "SBU2", "nc")],
     bottom=[(["A1", "B1", "A12", "B12"], "GND"), ("S1", "SHIELD")])
mkic("ESP32_S3_SUPERMINI", prefix="A", left=[("1", "TX"), ("2", "RX")] + [(str(i + 2), "GP%d" % i) for i in range(1, 8)],
     right=[("10", "5V"), ("11", "GND"), ("12", "3V3")] + [(str(26 - g), "GP%d" % g) for g in range(13, 7, -1)])
mkic("HUSB238A", left=[("3", "CC1"), ("4", "CC2"), None, ("12", "EN_N"), ("6", "DEBUG_N"), ("7", "EN_HVDCP"), ("8", "ADDR")],
     right=[("15", "GATE"), None, ("9", "SDA"), ("10", "SCL"), ("11", "INT_N"), ("14", "FLGIN"), ("13", "FAULT"), ("1", "D+"), ("2", "D-")],
     top=[("16", "VBUS"), ("5", "VDD")], bottom=[("17", "GND")])
mkic("TPS2553", left=[("6", "OUT"), None, ("4", "FAULT")], right=[("1", "IN"), None, ("3", "EN"), None, ("5", "ILIM")], bottom=[("2", "GND")])
mkic("CONN3W", prefix="J", left=[("1", "1"), ("2", "2"), ("3", "3")], minhw=5.08)
mkic("CONN4_DISP", prefix="J", left=[("1", "3V3"), ("2", "GND"), ("3", "SCL"), ("4", "SDA")])
mkic("CONN6_SPI", prefix="J", left=[("1", "3V3"), ("2", "GND"), ("3", "SCK"), ("4", "MOSI"), ("5", "MISO"), ("6", "CS")])
mkic("CONN10_GPIO", prefix="J", left=[("1", "GND"), ("2", "SCL"), ("3", "SDA")])
mkic("CONN5_SWD", prefix="J", left=[("1", "3V3"), ("2", "SWDIO"), ("3", "SWCLK"), ("4", "NRST"), ("5", "GND")], lp=5.08)
mkic("74HC4051", lp=20.32, left=[("13", "Y0"), ("14", "Y1"), ("15", "Y2"), ("12", "Y3"), ("1", "Y4"), ("5", "Y5"), ("2", "Y6"), ("4", "Y7")],
     right=[("3", "Z"), ("11", "S0"), ("10", "S1"), ("9", "S2"), ("6", "E")], top=[("16", "VCC")], bottom=[("8", "GND"), ("7", "VEE")])
mkic("CSA", left=[("4", "IN-"), ("3", "IN+")], right=[("1", "OUT"), None], top=[("5", "V+")], bottom=[("2", "GND")], minhw=10.16)
mkic("CSA_REF", left=[("5", "IN-"), ("4", "IN+"), ("1", "REF")], right=[("6", "OUT"), None, None], top=[("3", "V+")], bottom=[("2", "GND")], minhw=10.16)
mkic("TPS25947", lp=7.62, left=[("5", "IN"), None, ("1", "EN/UVLO"), ("2", "OVLO"), ("10", "ITIMER"), ("7", "DVDT")],
     right=[("6", "OUT"), None, None, ("9", "ILM"), ("3", "AUXOFF", "nc"), ("4", "FLT")], bottom=[("8", "GND")], minhw=12.7)
mkic("TPS16630", lp=7.62, left=[(["1", "2"], "IN"), ("6", "P_IN"), ("7", "UVLO"), ("8", "OVP"), ("12", "MODE"), ("13", "SHDN")],
     right=[(["18", "19"], "OUT"), None, ("14", "IMON"), ("11", "ILIM"), ("10", "DVDT"), ("15", "FLT")], bottom=[(["9", "21"], "GND")], minhw=12.7)
mkic("ROTARY16", prefix="SW", left=[("8", "8"), ("4", "4"), ("2", "2"), ("1", "1")], right=[("C", "C"), None, None, None], minhw=12.7)
mkic("DIP5", prefix="SW", left=[(str(i), str(i)) for i in range(1, 6)], right=[(str(11 - i), str(11 - i)) for i in range(1, 6)], minhw=17.78)

# ---------------------------------------------------------------- footprints
FP56 = "Package_SON:VSONP-8-1EP_5x6_P1.27mm"          # 5x6 mm power FET: 1-3 source, 4 gate, 5-8 and tab drain
MAP56 = {"1": ["2"], "2": ["1"], "3": ["3"]}                    # KiCad VSONP-8 5x6 pads: 1 = source (x3), 2 = gate, 3 = drain (tab and leads)
for _nm in ("NFET_H_SD", "NFET_H_DS", "NFET_V_GR", "NFET_V_GL"):
    _b = SY[_nm]
    _s = Sym(_nm + "_P56", "Q", _b.gfx, [(k,) + tuple(p[1:]) for p in _b.pins for k in MAP56[p[0]]], _b.bbox); _s.base = _nm; add(_s)
FPDPAK = "Package_TO_SOT_SMD:TO-252-2"                 # DPAK: 1 gate, 2 and tab drain, 3 source
for _n in ("PFET_H_SD_GT", "PFET_H_DS_GT"):
    _b = SY[_n]
    _s = Sym(_n + "_DPAK", "Q", _b.gfx, [({"1": "1", "2": "3", "3": "2"}[p[0]],) + tuple(p[1:]) for p in _b.pins], _b.bbox); _s.base = _n; add(_s)
AUTOFP = {"LM51772": "Package_DFN_QFN:QFN-40-1EP_6x6mm_P0.5mm_EP4.6x4.6mm", "BQ25756": "Package_DFN_QFN:QFN-36-1EP_5x6mm_P0.5mm_EP3.6x4.1mm",
          "HUSB238A": "Package_DFN_QFN:QFN-16-1EP_3x3mm_P0.5mm_EP1.45x1.45mm", "LM5165Y": "Package_SON:Texas_DRC0010J",
          "CSA_REF": "Package_TO_SOT_SMD:SOT-363_SC-70-6", "TPS16630": "Package_SO:HTSSOP-20-1EP_4.4x6.5mm_P0.65mm_EP3.4x6.5mm",
          "CONN3W": "Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical", "CONN10_GPIO": "Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical",
          "CONN4_DISP": "Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", "CONN6_SPI": "Connector_JST:JST_XH_B6B-XH-A_1x06_P2.50mm_Vertical",
          "CONN5UL": "Connector_JST:JST_XH_B5B-XH-A_1x05_P2.50mm_Vertical", "CONN5_SWD": "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical",
          "USB_C_16P": "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", "SW_H": "Button_Switch_SMD:SW_SPST_B3U-1000P",
          "ROTARY16": "Button_Switch_SMD:Nidec_Copal_SH-7010A", "DIP5": "Button_Switch_SMD:SW_DIP_SPSTx05_Slide_Omron_A6S-510x_W8.9mm_P2.54mm"}
LFP = {"6u8 17A": "Inductor_SMD:L_Bourns_SRP1245A", "10u 15A": "Inductor_SMD:L_Coilcraft_XAL1010-XXX", "150u": "Inductor_SMD:L_Bourns_SRN8040TA", "2u2": "Inductor_SMD:L_Coilcraft_XAL4020-XXX"}
def autofp(sym, value):
    if sym.startswith("NFET_"): return "Package_TO_SOT_SMD:SOT-23" if "LVT" in value else FP56
    if sym in ("PFET_H_SD_GT", "PFET_H_DS_GT") and value == "AOD409": return FPDPAK
    if sym == "L_H": return LFP.get(value, "")
    if sym == "FUSE_H": return "Fuse:Fuse_1812_4532Metric" if value.startswith("10A") else "BusBar:Fuse_1245_12.5x4.5mm"
    if sym == "TPS25947": return "BusBar:Texas_RPW0010A_VQFN-HR-10_2x2mm"
    if sym == "ESP32_S3_SUPERMINI": return "BusBar:ESP32-S3_SuperMini_Socket"
    return AUTOFP.get(sym, "")
# ---------------------------------------------------------------- sheet model
class Sheet:
    def __init__(s, name, title, base=0, paper=("A3", 420, 297)):
        s.name, s.title, s.base, s.paper = name, title, base, paper
        s.comps, s.wires, s.labels, s.ncs, s.texts, s.pwr, s.cnt, s.xpins, s.sheetboxes, s.hooks = [], [], [], [], [], 0, {}, [], [], []
    def ref(s, pfx):
        s.cnt[pfx] = s.cnt.get(pfx, 0) + 1
        return "%s%d" % (pfx, s.base + s.cnt[pfx])
    def C(s, sym, ref, value, x, y, nets, fp="", unit=1, txt="auto", hide_value=False, hide_ref=False):
        if not fp and not ref.startswith("#"): fp = autofp(sym, value)
        if ref[0] == "J" and ref[:2] != "JP": hide_value = True            # a connector is named by the title of its frame
        if fp == FP56 and sym.startswith("NFET_"):
            nets = {k: nets[o] for o, ks in MAP56.items() for k in ks}; sym += "_P56"
        if fp == FPDPAK and sym in ("PFET_H_SD_GT", "PFET_H_DS_GT"):
            nets = {"1": nets["1"], "3": nets["2"], "2": nets["3"]}; sym += "_DPAK"
        s.comps.append(dict(sym=SY[sym], ref=ref, value=value, x=r4(x), y=r4(y), nets=nets, fp=fp, unit=unit, txt=txt,
                            hide_value=hide_value, hide_ref=hide_ref))
        return s.comps[-1]
    def IC(s, sym, ref, value, x, y, nets, fp=""):
        sy = SY[sym]; bynum = {}
        for p in sy.pins:
            if p[6] == "no_connect": continue
            v = nets.get(p[1])
            if v is None: raise ValueError("%s: no net for pin %s" % (ref, p[1]))
            if v == "NC":
                v = "NC_%s_%s" % (ref, p[0]); s.NC(x + p[2], y - p[3])
            bynum[p[0]] = v
        return s.C(sym, ref, value, x, y, bynum, fp)
    def P(s, ref, pin):
        c = [c for c in s.comps if c["ref"] == ref][0]
        px, py = c["sym"].pp[pin]
        return (r4(c["x"] + px), r4(c["y"] - py))
    def PW(s, sym, x, y, hide=None):
        s.pwr += 1
        ref = ("#FLG%d%02d" if sym == "PWR_FLAG" else "#PWR%d%02d") % (s.base // 100, s.pwr)
        if hide is None: hide = sym in ("PWR_FLAG", "GND")
        s.comps.append(dict(sym=SY[sym], ref=ref, value=sym, x=r4(x), y=r4(y), nets={"1": None}, fp="", unit=1, txt="pwr",
                            hide_value=hide, hide_ref=True))
    def TP(s, pt, net, value="5015"):
        s.C("TP_UP", s.ref("TP"), value, pt[0], pt[1], {"1": net}, "TestPoint:TestPoint_Keystone_5015_Micro-Minature", hide_value=(value == "5015"))
    def W(s, *pts):
        for a, b in zip(pts, pts[1:]):
            a, b = (r4(a[0]), r4(a[1])), (r4(b[0]), r4(b[1]))
            assert a[0] == b[0] or a[1] == b[1], ("diagonal wire", a, b)
            if a != b: s.wires.append((a, b))
    def HL(s, name, shape, x, y, ang, net=None): s.labels.append(dict(name=name, shape=shape, x=r4(x), y=r4(y), ang=ang, net=net or name))
    def NC(s, x, y): s.ncs.append((r4(x), r4(y)))
    def T(s, text, x, y): s.texts.append((text, x, y))

    SER = {"R": ("R_H", 3.81), "C": ("C_H", 3.81), "L": ("L_H", 5.08), "F": ("FUSE_H", 3.81), "TVS": ("TVS_H", 3.81), "SW": ("SW_H", 3.81)}
    def lane(s, pt, d, net, items):
        """Horizontal chain starting at pt, travelling right (d=+1) or left (d=-1)."""
        x, y = pt; marks = {}
        for it in items:
            k = it[0]
            if k == "w":
                nx = x + d * it[1]; s.W((x, y), (nx, y)); x = nx
            elif k == "s":
                kind, ref, val, fp, net2 = it[1:6]
                opt = it[6] if len(it) > 6 else None
                if kind in ("D", "DR"):          # D: anode first along travel. DR: cathode first.
                    anode_left = (kind == "D") == (d > 0)
                    sym, half = ("D_H_AK" if anode_left else "D_H_KA"), 3.81
                    a_net, k_net = (net, net2) if kind == "D" else (net2, net)
                    nets = {"2": a_net, "1": k_net}
                else:
                    sym, half = s.SER[kind]
                    l_net, r_net = (net, net2) if d > 0 else (net2, net)
                    nets = {"1": l_net, "2": r_net}
                cx = x + d * half
                txt = (cx - 0.3, y - 2.54, "r", cx + 0.3, y - 2.54, "l") if opt == "A" else "auto"
                s.C(sym, ref, val, cx, y, nets, fp, txt=txt)
                x += d * 2 * half; net = net2
            elif k == "g": s.W((x, y), (x, y + 1.27)); s.PW(it[1], x, y + 1.27)
            elif k == "u": s.W((x, y), (x, y - 1.27)); s.PW(it[1], x, y - 1.27)
            elif k == "hl": s.HL(it[1], it[2], x, y, 0 if d > 0 else 180, net)
            elif k == "m": marks[it[1]] = (r4(x), r4(y))
            else: raise ValueError(k)
        return (r4(x), r4(y)), marks
    def hang(s, pt, net, items, up=False, side="R"):
        """Vertical chain starting at pt, travelling down (or up)."""
        x, y = pt; d = -1 if up else 1; c0, w0 = len(s.comps), len(s.wires)
        for it in items:
            k = it[0]
            if k == "w":
                ny = y + d * it[1]; s.W((x, y), (x, ny)); y = ny
            elif k == "s":
                kind, ref, val, fp, net2 = it[1:6]
                t_net, b_net = (net, net2) if not up else (net2, net)
                if kind == "R": sym, nets = "R_V", {"1": t_net, "2": b_net}
                elif kind == "C": sym, nets = "C_V", {"1": t_net, "2": b_net}
                else:                             # D: anode first along travel; DR: cathode first; Z: zener, cathode first
                    anode_top = (kind == "D") == (not up)
                    sym = "D_V_AT" if anode_top else ("DZ_V_KT" if kind == "Z" else "D_V_KT")
                    a_net, k_net = (net, net2) if kind == "D" else (net2, net)
                    nets = {"2": a_net, "1": k_net}
                s.C(sym, ref, val, x, y + d * 3.81, nets, fp, txt=("L" if side == "L" else "auto"))
                y += d * 7.62; net = net2
            elif k == "g":
                if up: s.W((x, y), (x, y - 5.08), (x - 2.54, y - 5.08), (x - 2.54, y - 3.81)); s.PW(it[1], x - 2.54, y - 3.81)     # ground always points down
                else: s.PW(it[1], x, y)
            elif k == "u": s.PW(it[1], x, y)
            else: raise ValueError(k)
        if up and items[-1][0] == "g": s.hooks.append(dict(pt=(r4(pt[0]), r4(pt[1])), refs=[c["ref"] for c in s.comps[c0:]], kinds=["s"] * (len(s.comps) - c0), wires=s.wires[w0:]))      # unhook.py turns these over
        return (r4(x), r4(y))

def r4(v): return round(v, 4)
def pin_pos(c, p): return (r4(c["x"] + p[2]), r4(c["y"] - p[3]))

def in_box(c, text, dy, off=0.0):
    """Does a text in the middle of a part's box, dy below its center, clear the sides and the pin names? Returns what it touches, or None."""
    b = c["sym"].bbox; w = len(text) * 1.22 / 2
    if w > b[2] - 0.4 or -w < b[0] + 0.4: return "side"
    if not -b[3] + 0.9 < dy < -b[1] - 0.9: return "edge"
    for p in c["sym"].unit_pins(c["unit"]):
        px, py = p[2], -p[3]; n = len(p[1]) * 1.22 + 1
        if px < b[0] + 0.1 and abs(py - dy) < 1.8 and b[0] + n > -w or px > b[2] - 0.1 and abs(py - dy) < 1.8 and b[2] - n < w: return p[1]
        if py < -b[3] + 0.1 and abs(px) < w + 0.9 and -b[3] + n > dy - 0.9 or py > -b[1] - 0.1 and abs(px) < w + 0.9 and -b[1] - n < dy + 0.9: return p[1]
    return None

def box_text(c):
    """Places for the reference and the value of a part drawn as a box: in the middle, or the nearest rows that are free, or beside the box if they are too wide."""
    x, y = c["x"], c["y"]; one = c["hide_value"]; L = [(c["ref"], 0 if one else -1.27)] + ([] if one else [(c["value"], 1.27)]); b = c["sym"].bbox
    for i in range(0, 24):
        for d in (i * 0.635, -i * 0.635):
            if not any(in_box(c, t, o + d) for t, o in L): return [(x, y + L[0][1] + d, "c"), (x, y + L[-1][1] + d, "c")]
    return [(x + b[2] + 1.27, y - 1.27, "l"), (x + b[2] + 1.27, y + 1.27, "l")]

def text_items(c):
    """(text, x, y, justify, hidden) for Reference and Value, sheet coords."""
    sy, x, y, t = c["sym"], c["x"], c["y"], c["txt"]
    nm = getattr(sy, "base", sy.name)
    if t == "pwr":
        dy = -3.175 if nm in UPSYM else {"VSS": 3.175, "GND": 4.445, "PWR_FLAG": -3.81}[nm]
        return [(c["ref"], x, y, "c", True), (c["value"], x, y + dy, "c", c["hide_value"])]
    if isinstance(t, tuple): return [(c["ref"], t[0], t[1], t[2], c["hide_ref"]), (c["value"], t[3], t[4], t[5], c["hide_value"])]
    if getattr(sy, "isic", False): r = box_text(c)
    elif nm in ("R_H", "C_H", "D_H_AK", "D_H_KA", "FUSE_H", "L_H", "TVS_H", "SW_H"):
        o = 3.81 if nm in ("C_H", "SW_H") else 2.54
        r = [(x, y - o, "c"), (x, y + (2.54 if nm == "SW_H" else o), "c")]
    elif nm in ("R_V", "C_V", "D_V_KT", "D_V_AT", "DZ_V_KT", "DZ_V_AT"):
        o = 3.048 if nm == "C_V" else 2.54
        r = [(x - o, y - 1.27, "r"), (x - o, y + 1.27, "r")] if t == "L" else [(x + o, y - 1.27, "l"), (x + o, y + 1.27, "l")]
    elif nm == "NFET_V_GR": r = [(x - 3.81, y - 1.27, "r"), (x - 3.81, y + 1.27, "r")]
    elif nm == "NFET_V_GL": r = [(x + 3.81, y - 1.27, "l"), (x + 3.81, y + 1.27, "l")]
    elif nm in ("NFET_H_SD", "NFET_H_DS"): r = [(x, y - 6.35, "c"), (x, y - 3.81, "c")]
    elif nm in ("PFET_H_SD_GT", "PFET_H_DS_GT"): r = [(x, y + 3.81, "c"), (x, y + 6.35, "c")]
    elif nm == "TP_UP": r = [(x, y - 5.715, "c"), (x, y - 8.255, "c")]
    elif nm in ("CONN1", "CONN1L"): r = [(x, y - 3.175, "c"), (x, y + 3.175, "c")]
    elif nm == "CONN9U": r = [(x - 3.81, y, "r"), (x, y + 3.175, "c")]
    elif nm == "CONN5UL": r = [(x + 3.81, y, "l"), (x, y + 3.175, "c")]
    elif nm == "CONN2": r = [(x + 3.81, y, "l"), (x + 3.81, y + 2.54, "l")]
    elif nm == "CONN2R": r = [(x - 3.81, y, "r"), (x - 3.81, y + 2.54, "r")]
    elif nm == "BQ76942": r = [(x - 15.24, y - 38.735, "l"), (x + 15.24, y - 38.735, "r")]
    else: raise ValueError(nm)
    return [(c["ref"], r[0][0], r[0][1], r[0][2], c["hide_ref"]), (c["value"], r[1][0], r[1][1], r[1][2], c["hide_value"])]

CW = 1.1
def note_box(text, x, y, size=1.27):
    lines = text.split("\n"); return (x, y, x + max(len(k) for k in lines) * CW / 1.27 * size, y + len(lines) * 1.65 * size)
def lbox(l):
    n = len(l["name"]) * CW + l.get("extra", 3.0); x, y = l["x"], l["y"]
    return {0: (x, y - 0.9, x + n, y + 0.9), 180: (x - n, y - 0.9, x, y + 0.9), 90: (x - 0.9, y - n, x + 0.9, y), 270: (x - 0.9, y, x + 0.9, y + n)}[l["ang"]]
def tbox(text, x, y, j, ang=0, extra=0.0):
    w = len(text) * 1.22 + extra
    if ang == 90: return (x - 0.9, y - w, x + 0.9, y)
    if j == "l": return (x, y - 0.9, x + w, y + 0.9)
    if j == "r": return (x - w, y - 0.9, x, y + 0.9)
    return (x - w / 2, y - 0.9, x + w / 2, y + 0.9)

def on_seg(p, a, b):
    if a[0] == b[0] == p[0]: return min(a[1], b[1]) < p[1] < max(a[1], b[1])
    if a[1] == b[1] == p[1]: return min(a[0], b[0]) < p[0] < max(a[0], b[0])
    return False

STUB = 1.27
INWARD = {0: (1, 0), 180: (-1, 0), 90: (0, 1), 270: (0, -1)}     # from a pin's tip towards its body, symbol axes (y up)
def _short(sy):
    """Copy of a symbol whose pins end STUB closer to the body, so that a wire can leave every pin straight."""
    if hasattr(sy, "short"): return sy.short
    def conv(gfx, pins, bbox):
        if sy.name in ("R_H", "R_V", "R_VF", "FUSE_H"):
            a, b = (1.651, 0.889) if sy.name not in ("R_V", "R_VF") else (0.889, 1.651)
            gfx = [rect(-a, -b, a, b)] + ([poly((-a, 0), (a, 0))] if sy.name == "FUSE_H" else [])
        elif sy.name == "L_H": gfx = gfx[2:]
        box = len(gfx) == 1 and gfx[0].startswith("(rectangle") and not sy.name.startswith("R_")
        if box:                                              # box symbols: pull the box in, keep the pin length
            x1, y1, x2, y2 = bbox; a = set(p[4] for p in pins)
            bbox = (x1 + STUB * (0 in a), y1 + STUB * (90 in a), x2 - STUB * (180 in a), y2 - STUB * (270 in a))
            gfx = [rect(*bbox, fill="background")]
        out, groups = [], {}
        for p in pins: groups.setdefault((p[2], p[3]), []).append(p)
        for (x, y), ps in groups.items():
            ix, iy = INWARD[ps[0][4]]; tx, ty = abs(iy), abs(ix)      # t: along the edge of the body
            used = [((q_[2] - x) * tx + (q_[3] - y) * ty) for q_ in pins if q_[4] == ps[0][4]] + [o for g, o in ex.get((ps[0][4], x if ix else y), [])]
            lo, hi = (bbox[0] - x, bbox[2] - x) if tx else (bbox[1] - y, bbox[3] - y)
            mine = []
            for i, p in enumerate(ps):
                off = 0
                if i:                                        # several pads on one net: a pin of its own for each
                    order = [d * k * 2.54 for k in range(1, 7) for d in ((1, -1) if tx else (-1, 1))]
                    off = next((o for o in order if lo + 1.2 <= o <= hi - 1.2 and all(abs(o - u) > 2.5 and not (u and 0 < u / o < 1 and u not in mine) for u in used)), None)
                    assert off is not None, ("no room for a separate pin", sy.name, p[0], p[1])
                    used.append(off); mine.append(off)
                ln = p[5] if box or not p[5] or sy.name == "L_H" else (0.889 if p[5] == 1.27 else p[5] - STUB)
                out.append(((x + tx * off + ix * STUB, y + ty * off + iy * STUB), (x + tx * off, y + ty * off), p, ln))
        return gfx, out, bbox
    ex = {}
    new = copy.copy(sy); new.tips = {}
    def pack(out, u):
        new.tips[u] = [(p[0], a, b, (p[2], p[3]), p[6]) for a, b, p, _ in out]
        return [(p[0], p[1], a[0], a[1], p[4], ln) + tuple(p[6:]) for a, b, p, ln in out]
    if sy.units:
        new.units = []
        for u, (g, ps) in enumerate(sy.units, 1):
            g, out, bx = conv(g, ps, sy.bbox); new.units.append((g, pack(out, u)))
        new.bbox = bx
    else:
        g, out, bx = conv(sy.gfx, sy.pins, sy.bbox); new.gfx, new.pins, new.bbox = g, pack(out, 1), bx
    sy.short = new; new.short = new
    return new

def add_stubs(s):
    """Drawing rule: a wire leaves every pin in the pin's own direction, and no two pins touch."""
    ncs, flags = [], set(s.ncs); moved = set()
    for c in s.comps:
        if c["sym"].power:                                   # power symbols move away from the net by one stub
            p = c["sym"].pins[0]; ix, iy = INWARD[p[4]]; old = (c["x"], c["y"])
            c["x"], c["y"] = r4(c["x"] + ix * STUB), r4(c["y"] - iy * STUB); s.W((c["x"], c["y"]), old); continue
        c["sym"] = _short(c["sym"]); ties = {}
        for num, tip, foot, joint, et in c["sym"].tips[c["unit"]]:
            at = lambda q_: (r4(c["x"] + q_[0]), r4(c["y"] - q_[1]))
            if at(joint) in flags: ncs.append(at(tip)); moved.add(at(joint)); continue
            if et == "no_connect": continue
            s.W(at(tip), at(foot)); ties.setdefault(at(joint), set()).add(at(foot))
        for j, feet in ties.items():
            for k in (0, 1):
                line = sorted(f for f in feet | {j} if f[k] == j[k])
                if len(line) > 1: s.W(*line)
    s.ncs = [f for f in s.ncs if (r4(f[0]), r4(f[1])) not in moved] + ncs

def pin_rule(s, segs):
    """Every connected pin: one wire, leaving straight out of the pin, and nothing else at its tip."""
    errs, at, tips = [], {}, {}
    for a, b in segs: at.setdefault(a, []).append(b); at.setdefault(b, []).append(a)
    labels = {(l["x"], l["y"]) for l in s.labels}
    for c in s.comps:
        for p in c["sym"].unit_pins(c["unit"]):
            if p[6] == "no_connect": continue
            t = pin_pos(c, p); nm = "%s.%s" % (c["ref"], p[0])
            if t in tips: errs.append("PIN TO PIN: %s and %s" % (tips[t], nm))
            tips[t] = nm
            if t in s.ncs: continue
            ix, iy = INWARD[p[4]]; w = at.get(t, [])
            if len(w) != 1: errs.append("PIN %s has %d wires at its tip" % (nm, len(w))); continue
            dx, dy = w[0][0] - t[0], w[0][1] - t[1]
            if dx * ix - dy * iy >= 0 or (dx * iy or dy * ix): errs.append("PIN %s is entered from the side" % nm)
            if t in labels: errs.append("label directly on pin " + nm)
    return errs

def finalize(s):
    errs = []
    if not getattr(s, "stubbed", False): add_stubs(s); s.stubbed = True
    wires = list(s.wires)
    pins = []                                   # (pos, intended net, name, etype)
    for c in s.comps:
        for p in c["sym"].unit_pins(c["unit"]):
            net = c["nets"].get(p[0])
            if c["txt"] == "pwr": net = "*" if c["value"] == "PWR_FLAG" else "@" + c["value"]
            elif p[6] == "no_connect": net = None
            elif p[0] not in c["nets"]: errs.append("no net given for %s.%s" % (c["ref"], p[0]))
            pins.append((pin_pos(c, p), net, "%s.%s" % (c["ref"], p[0]), p[6]))
    for pos, net, name in s.xpins: pins.append(((r4(pos[0]), r4(pos[1])), net, name, "sheet"))
    lab = [((l["x"], l["y"]), l["net"], "label " + l["name"]) for l in s.labels]
    vert = {}; horz = {}
    for a, b in wires:
        if a[0] == b[0]: vert.setdefault(a[0], []).append(tuple(sorted((a[1], b[1]))))
        else: horz.setdefault(a[1], []).append(tuple(sorted((a[0], b[0]))))
    for d_, nm in ((vert, "x"), (horz, "y")):
        for k, lst in d_.items():
            lst.sort()
            for (a1, a2), (b1, b2) in zip(lst, lst[1:]):
                if b1 < a2: errs.append("overlapping wires at %s=%s: %s..%s and %s..%s" % (nm, k, a1, a2, b1, b2))
    # split wires at connection points
    pts = set(p for w in wires for p in w) | set(p[0] for p in pins) | set(l[0] for l in lab)
    byx, byy = {}, {}
    for p in pts: byx.setdefault(p[0], []).append(p); byy.setdefault(p[1], []).append(p)
    segs = []
    for a, b in wires:
        cand = byx.get(a[0], []) if a[0] == b[0] else byy.get(a[1], [])
        cut = sorted(set([p for p in cand if on_seg(p, a, b)] + [a, b]))
        segs += list(zip(cut, cut[1:]))
    deg = {}
    for a, b in segs:
        deg[a] = deg.get(a, 0) + 1; deg[b] = deg.get(b, 0) + 1
    for p in pins: deg[p[0]] = deg.get(p[0], 0) + 1
    wend = set(p for sg in segs for p in sg)
    juncs = sorted(p for p, d in deg.items() if d >= 3 and p in wend)
    vs = [sg for sg in segs if sg[0][0] == sg[1][0]]; hs = [sg for sg in segs if sg[0][1] == sg[1][1]]
    crossings = 0
    for v in vs:
        for h in hs:
            if h[0][0] < v[0][0] < h[1][0] and v[0][1] < h[0][1] < v[1][1]: crossings += 1
    par = {}
    def find(x):
        par.setdefault(x, x)
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    for a, b in segs: par[find(a)] = find(b)
    first = {}                                   # hierarchical labels with the same name join, as in KiCad
    for pos, net, name in lab:
        if name in first: par[find(pos)] = find(first[name])
        else: first[name] = pos
    groups = {}
    for pos, net, name, et in pins: groups.setdefault(find(pos), []).append((net, name, et))
    for pos, net, name in lab: groups.setdefault(find(pos), []).append((net, name, "label"))
    seen = {}
    ncset = set(s.ncs)
    for root, items in groups.items():
        items = [i for i in items if i[0] != "*"]
        if not items: errs.append("PWR_FLAG on nothing"); continue
        nets = set(i[0].lstrip("@") if i[0] else None for i in items)
        names = [i[1] for i in items]
        if None in nets:
            if len(items) > 1 or root in wend: errs.append("NC pin connected: %s" % names)
            continue
        if len(nets) > 1: errs.append("SHORT between nets %s: %s" % (sorted(nets), names[:8])); continue
        net = nets.pop()
        has_pwr = any(i[0] and i[0].startswith("@") for i in items)
        if net in seen and not (has_pwr and seen[net][1]):
            errs.append("OPEN: net %s is in separate pieces: %s | %s" % (net, seen[net][0][:6], names[:6]))
        seen[net] = (names, has_pwr)
        if len(items) == 1 and root not in ncset and not has_pwr: errs.append("single pin on net %s: %s" % (net, names))
    for x, y in ncset:
        if not any(p[0] == (x, y) for p in pins): errs.append("no-connect flag not on a pin: %s,%s" % (x, y))
    for p, d in deg.items():
        if d == 1 and p in wend and not any(l[0] == p for l in lab): errs.append("dangling wire end at %s" % (p,))
    boxes = []
    for c in s.comps:
        b = c["sym"].bbox
        boxes.append(("body " + c["ref"] + ("/%d" % c["unit"] if c["sym"].units else ""), (c["x"] + b[0], c["y"] - b[3], c["x"] + b[2], c["y"] - b[1]), "body", c["ref"]))
        for text, x, y, j, hid in text_items(c):
            if not hid: boxes.append(("text %s of %s" % (text, c["ref"]), tbox(text, x, y, j), "text", c["ref"] if getattr(c["sym"], "isic", False) else None))
    for l in s.labels:
        boxes.append(("label " + l["name"], lbox(l), "text", None))
    for t in s.texts: boxes.append(("note", note_box(*t), "text", None))
    for nm, bx in s.sheetboxes: boxes.append(("sheet " + nm, bx, "body", None))
    def inter(a, b, m=0.15): return a[0] + m < b[2] and b[0] + m < a[2] and a[1] + m < b[3] and b[1] + m < a[3]
    boxes.sort(key=lambda b: b[1][0])
    for i, (n1, b1, k1, o1) in enumerate(boxes):
        for n2, b2, k2, o2 in boxes[i + 1:]:
            if b2[0] >= b1[2] + 0.6: break
            if n1[:5] == n2[:5] == "text " and n1.split(" of ")[-1] != n2.split(" of ")[-1] and inter((b1[0] - 0.6, b1[1], b1[2] + 0.6, b1[3]), b2): errs.append("TIGHT %s <-> %s" % (n1, n2)); continue
            if inter(b1, b2) and not (o1 and o1 == o2 and "body" in (k1, k2) and max(b1[0], b2[0]) == (b1 if k1 == "text" else b2)[0] and min(b1[2], b2[2]) == (b1 if k1 == "text" else b2)[2]): errs.append("OVERLAP %s <-> %s" % (n1, n2))
    for nme, b, k, o in boxes:
        m = 0.2
        for a, c_ in segs:
            if a[0] < b[2] - m and c_[0] > b[0] + m and a[1] < b[3] - m and c_[1] > b[1] + m:
                errs.append("WIRE through %s: %s-%s" % (nme, a, c_))
    mg = getattr(s, "margin", 12)
    for nme, b, k, o in boxes:
        if b[0] < mg or b[1] < mg or b[2] > s.paper[1] - mg or b[3] > s.paper[2] - mg: errs.append("off sheet: %s %s" % (nme, tuple(round(v, 1) for v in b)))
    for a, b in segs:
        if min(a[0], b[0]) < mg or min(a[1], b[1]) < mg or max(a[0], b[0]) > s.paper[1] - mg or max(a[1], b[1]) > s.paper[2] - mg: errs.append("wire off sheet %s" % (a,))
    errs += pin_rule(s, segs)
    s.segs, s.juncs, s.crossings, s.boxes, s.netcount = segs, juncs, crossings, boxes, len(seen)
    return errs

def write_sheet(s, path, project, sheet_path, root=False, sheets=()):
    o = ['(kicad_sch (version 20230121) (generator eeschema)', '(uuid %s)' % q(U("file", s.name)),
         '(paper %s)' % q(s.paper[0]), '(title_block (title %s) (date "2026-12-27") (rev "A0") (company "BattHub") (comment 1 %s))' % (q(s.title), q(getattr(s, "board", "")))]
    used = []
    for c in s.comps:
        if c["sym"] not in used: used.append(c["sym"])
    o.append("(lib_symbols\n" + "\n".join(sy.lib("BusBar") for sy in used) + "\n)")
    for p in s.juncs: o.append('(junction (at %s %s) (diameter 0) (color 0 0 0 0) (uuid %s))' % (n(p[0]), n(p[1]), q(U(s.name, "j", p))))
    for x, y in s.ncs: o.append('(no_connect (at %s %s) (uuid %s))' % (n(x), n(y), q(U(s.name, "nc", x, y))))
    for a, b in s.segs:
        o.append('(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid %s))' % (n(a[0]), n(a[1]), n(b[0]), n(b[1]), q(U(s.name, "w", a, b))))
    for i, (text, x, y, *size) in enumerate(s.texts):
        z = n((size or [1.27])[0]); o.append('(text %s (at %s %s 0) (effects (font (size %s %s)) (justify left top)) (uuid %s))' % (q(text), n(x), n(y), z, z, q(U(s.name, "t", i))))
    for i, b in enumerate(getattr(s, "frames", ())): o.append('(rectangle (start %s %s) (end %s %s) (stroke (width 0.15) (type default)) (fill (type none)) (uuid %s))' % (*map(n, b), q(U(s.name, "frame", i))))
    for l in s.labels:
        j = {0: "left", 180: "right", 90: "left", 270: "right"}[l["ang"]]
        uid = q(U(s.name, "hl", l["name"], l["x"], l["y"]))
        if l.get("kind") == "local": o.append('(label %s (at %s %s %d) (effects %s (justify %s bottom)) (uuid %s))' % (q(l["name"]), n(l["x"]), n(l["y"]), l["ang"], FONT, j, uid)); continue
        d = len(l["name"]) * CW + 3.2; ix, iy = {0: (d, 0), 180: (-d, 0), 90: (0, -d), 270: (0, d)}[l["ang"]]
        o.append('(global_label %s (shape %s) (at %s %s %d) (effects %s (justify %s)) (uuid %s) (property "Intersheetrefs" "${INTERSHEET_REFS}" (at %s %s %d) (effects %s (justify %s))))' % (
            q(l["name"]), l["shape"], n(l["x"]), n(l["y"]), l["ang"], FONT, j, uid, n(l["x"] + ix), n(l["y"] + iy), l["ang"] % 180, FONT, j))
    for c in s.comps:
        sy = c["sym"]; key = (s.name, c["ref"], c["unit"])
        o.append('(symbol (lib_id %s) (at %s %s 0) (unit %d) (in_bom %s) (on_board %s) (dnp no) (uuid %s)' % (
            q("BusBar:" + sy.name), n(c["x"]), n(c["y"]), c["unit"], "no" if sy.power else "yes", "no" if sy.power else "yes", q(U(*key))))
        for (text, x, y, j, hid), pname in zip(text_items(c), ("Reference", "Value")):
            jj = {"l": " (justify left)", "r": " (justify right)", "c": ""}[j]
            o.append('(property %s %s (at %s %s 0) (effects %s%s%s))' % (q(pname), q(text), n(x), n(y), FONT, jj, " hide" if hid else ""))
        o.append('(property "Footprint" %s (at %s %s 0) (effects %s hide))' % (q(c["fp"]), n(c["x"]), n(c["y"]), FONT))
        o.append('(property "Datasheet" "" (at %s %s 0) (effects %s hide))' % (n(c["x"]), n(c["y"]), FONT))
        seenp = set()
        for p in sy.unit_pins(c["unit"]):
            if p[0] in seenp: continue
            seenp.add(p[0]); o.append('(pin %s (uuid %s))' % (q(p[0]), q(U(*key, "pin", p[0]))))
        o.append('(instances (project %s (path %s (reference %s) (unit %d)))))' % (q(project), q(sheet_path), q(c["ref"]), c["unit"]))
    for sh in sheets:
        o.append('(sheet (at %s %s) (size %s %s) (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000)) (uuid %s)' % (
            n(sh["x"]), n(sh["y"]), n(sh["w"]), n(sh["h"]), q(sh["uuid"])))
        o.append('(property "Sheetname" %s (at %s %s 0) (effects %s (justify left bottom)))' % (q(sh["name"]), n(sh["x"]), n(sh["y"] - 0.7), "(font (size 1.8 1.8))"))
        o.append('(property "Sheetfile" %s (at %s %s 0) (effects %s (justify left top) hide))' % (q(sh["file"]), n(sh["x"]), n(sh["y"] + sh["h"] + 0.7), FONT))
        for nm, shape, (px, py), side in sh["pins"]:
            o.append('(pin %s %s (at %s %s %d) (effects %s (justify %s)) (uuid %s))' % (
                q(nm), shape, n(px), n(py), 0 if side == "R" else 180, FONT, "right" if side == "R" else "left", q(U("sheetpin", sh["name"], nm))))
        o.append('(instances (project %s (path %s (page %s)))))' % (q(project), q(sheet_path), q(sh["page"])))
    if root: o.append('(sheet_instances (path "/" (page "1")))')
    o.append(")")
    open(path, "w").write("\n".join(o) + "\n")

FP = dict(c1210="Capacitor_SMD:C_1210_3225Metric", cp10="Capacitor_SMD:CP_Elec_10x10", r0603="Resistor_SMD:R_0603_1608Metric", r2512="Resistor_SMD:R_2512_6332Metric", c0603="Capacitor_SMD:C_0603_1608Metric",
          c0805="Capacitor_SMD:C_0805_2012Metric", sod123="Diode_SMD:D_SOD-123", sma="Diode_SMD:D_SMA", smc="Diode_SMD:D_SMC",
          tqfp48="Package_QFP:TQFP-48_7x7mm_P0.5mm", xh9="Connector_JST:JST_XH_B9B-XH-A_1x09_P2.50mm_Vertical",
          xh2="Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical")

# ---------------------------------------------------------------- shared blocks
FP.update(sot23="Package_TO_SOT_SMD:SOT-23", l_tbd="", c1206="Capacitor_SMD:C_1206_3216Metric", smb="Diode_SMD:D_SMB", led="LED_SMD:LED_0603_1608Metric",
          qfn36="", qfn40="", tssop24="Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", vssop10="Package_SO:VSSOP-10_3x3mm_P0.5mm", hsop8="Package_SO:HSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.1mm",
          sot236="Package_TO_SOT_SMD:SOT-23-6", lqfp64="Package_QFP:LQFP-64_10x10mm_P0.5mm", soic8="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", vson10="")

def stage(s, ic, n, yt, PY, v):
    """4-switch buck-boost power row above an IC whose top pins are in the standard slot order.
    n: role -> IC pin name. v: values. Nets are local names."""
    X = lambda role: s.P(ic, n[role])[0]
    xV, xA, xB, xQ1, xS1, xL1p, xL2p, xS2, xQ4, xP, xN = X("VIN"), X("CSA"), X("CSB"), X("HO1"), X("SW1"), X("LO1"), X("LO2"), X("SW2"), X("HO2"), X("ISP"), X("ISN")
    xQ2, xQ3 = xS1 + 7.62, xS2 - 7.62
    assert abs(xL1p - (xQ2 + 7.62)) < 1e-6 and abs(xL2p - (xQ3 - 7.62)) < 1e-6
    cin, cmid, cout = v["cin"], v["cmid"], v["cout"]
    cfp = lambda val: FP["cp10"] if val.startswith("100u") else (FP["c0805"] if val.startswith("1u") else FP["c1210"])
    xL = xV - 22.86 - (len(cin) - 1) * 15.24; xLm = (xQ2 + xQ3) / 2; yb = yt - 7.62
    W = s.W
    ind = v.get("ind_sense")                    # LM51772: peak-current sense resistor in series with the inductor, not at the input
    if ind:
        W((xL, PY), (xQ1 - 5.08, PY))
        s.C("NFET_H_DS", s.ref("Q"), v["fet"], xQ1, PY, {"3": "PIN", "2": "SW1", "1": "HO1"})
        W((xQ1 + 5.08, PY), (xQ2 + 1.27, PY))
        s.C("R_H", s.ref("R"), v["rcs"], xQ2 + 5.08, PY, {"1": "SW1", "2": "SWL"}, FP["r2512"])
        W((xQ2 + 8.89, PY), (xLm - 5.08, PY))
        s.C("L_H", s.ref("L"), v["l"], xLm, PY, {"1": "SWL", "2": "SW2"})
        W((xA, yt), (xA, PY - 10.16), (xQ2 + 1.27, PY - 10.16), (xQ2 + 1.27, PY))    # CSA = positive = SW1 side (current enters here)
        W((xB, yt), (xB, PY - 12.7), (xQ2 + 8.89, PY - 12.7), (xQ2 + 8.89, PY))      # CSB = negative = inductor side
    else:
        W((xL, PY), (xB - 11.43, PY))
        s.C("R_H", s.ref("R"), v["rcs"], xB - 7.62, PY, {"1": "PIN", "2": "PCS"}, FP["r2512"])
        W((xB - 3.81, PY), (xQ1 - 5.08, PY))
        s.C("NFET_H_DS", s.ref("Q"), v["fet"], xQ1, PY, {"3": "PCS", "2": "SW1", "1": "HO1"})
        W((xQ1 + 5.08, PY), (xLm - 5.08, PY))
        s.C("L_H", s.ref("L"), v["l"], xLm, PY, {"1": "SW1", "2": "SW2"})
    W((xLm + 5.08, PY), (xQ4 - 5.08, PY))
    s.C("NFET_H_SD", s.ref("Q"), v["fet"], xQ4, PY, {"2": "SW2", "3": "PMID", "1": "HO2"})
    W((xQ4 + 5.08, PY), (xP + 3.81, PY))
    s.C("R_H", s.ref("R"), v["rout"], xP + 7.62, PY, {"1": "PMID", "2": "POUT"}, FP["r2512"])
    xR = xN + 10.16 + len(cout) * 15.24
    W((xN - 3.81, PY), (xR, PY))
    for role in (("VIN",) if ind else ("VIN", "CSA", "CSB")) + ("SW1", "SW2", "ISP", "ISN") + (("VOUT",) if "VOUT" in n else ()): W((X(role), yt), (X(role), PY))
    W((xQ1, yt), (xQ1, PY + 5.08)); W((xQ4, yt), (xQ4, PY + 5.08))
    s.C("NFET_V_GR", s.ref("Q"), v["fet"], xQ2, PY + 15.24, {"3": "SW1", "2": "GND", "1": "LO1"}, txt=(xQ2 + 1.27, PY + 6.35, "l", xQ2 + 1.27, PY + 8.89, "l"))
    W((xQ2, PY), (xQ2, PY + 10.16)); s.PW("GND", xQ2, PY + 20.32)
    W((xL1p, yt), (xL1p, PY + 15.24), (xQ2 + 5.08, PY + 15.24))
    s.C("NFET_V_GL", s.ref("Q"), v["fet"], xQ3, PY + 15.24, {"3": "SW2", "2": "GND", "1": "LO2"}, txt=(xQ3 - 1.27, PY + 3.81, "r", xQ3 - 1.27, PY + 6.35, "r"))
    W((xQ3, PY), (xQ3, PY + 10.16)); s.PW("GND", xQ3, PY + 20.32)
    W((xL2p, yt), (xL2p, PY + 15.24), (xQ3 - 5.08, PY + 15.24))
    W((X("HB1"), yt), (X("HB1"), yb)); s.C("C_H", s.ref("C"), "100n", X("HB1") + 3.81, yb, {"1": "HB1", "2": "SW1"}, FP["c0603"])
    W((X("HB2"), yt), (X("HB2"), yb)); s.C("C_H", s.ref("C"), "100n", xS2 + 3.81, yb, {"1": "SW2", "2": "HB2"}, FP["c0603"])
    for i, val in enumerate(cin):
        s.hang((xV - 15.24 - i * 15.24, PY), "PIN", [("s", "C", s.ref("C"), val, cfp(val), "GND"), ("g", "GND")])
    for i, val in enumerate(cmid):                          # a column of capacitors under the wire
        y0 = PY + 13.97 * i; s.hang((xQ4 + 17.78, y0), "PMID", [("s", "C", s.ref("C"), val, cfp(val), "GND"), ("g", "GND")], side="L")
        if i: c = s.comps[-2]; c["sym"] = SY["C_VF"]; c["nets"] = {"1": "GND", "2": "PMID"}; W((xQ4 + 5.08, y0 - 13.97), (xQ4 + 5.08, y0), (xQ4 + 17.78, y0))
    for i, val in enumerate(cout):
        s.hang((xN + 10.16 + i * 15.24, PY), "POUT", [("s", "C", s.ref("C"), val, cfp(val), "GND"), ("g", "GND")])
    if v.get("cpcs"):                           # switching-loop capacitors on the FET side of the input sense resistor
        xr, yr = xB - 1.27, PY - 12.7
        W((xr, PY), (xr, yr), (xr - (len(v["cpcs"]) - 1) * 15.24, yr))
        for i, val in enumerate(v["cpcs"]):
            s.hang((xr - i * 15.24, yr), "PCS", [("s", "C", s.ref("C"), val, cfp(val), "GND"), ("g", "GND")], up=True)
    if v.get("sense_filter"):                   # differential filter capacitor across each current-sense pair, at the IC
        yf = yt - 17.78
        s.C("C_H", s.ref("C"), v["sense_filter"], xA + 3.81, yf, {"1": "PIN", "2": "PCS"}, FP["c0603"])
        if abs(xB - xA - 7.62) > 1e-6: W((xA + 7.62, yf), (xB, yf))
        s.C("C_H", s.ref("C"), v["sense_filter"], xP + 3.81, yf, {"1": "PMID", "2": "POUT"}, FP["c0603"]); W((xP + 7.62, yf), (xN, yf))
    return (r4(xL), PY), (r4(xR), PY)

STAGE_NETS = dict(PIN="PIN", PCS="PCS", SW1="SW1", SW2="SW2", HO1="HO1", HO2="HO2", LO1="LO1", LO2="LO2", HB1="HB1", HB2="HB2", PMID="PMID", POUT="POUT")
def gnd_bottom(s, ic, names, pw="GND"):
    for nm in names:
        x, y = s.P(ic, nm); s.W((x, y), (x, y + 1.27)); s.PW(pw, x, y + 1.27)
def rows(s, ic, side):
    sy = [c for c in s.comps if c["ref"] == ic][0]
    return sy

# ---------------------------------------------------------------- charger

# ---------------------------------------------------------------- adjustable output (two copies)

# ---------------------------------------------------------------- pass-through

# ---------------------------------------------------------------- fixed rails

# ---------------------------------------------------------------- second-level protector

# ---------------------------------------------------------------- controller

# ---------------------------------------------------------------- setting switches

# ---------------------------------------------------------------- voltage monitor

# ---------------------------------------------------------------- comms and ports
# ---------------------------------------------------------------- top level

def preview(s, path, scale=6):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (int(s.paper[1] * scale), int(s.paper[2] * scale)), "white"); d = ImageDraw.Draw(im)
    try: f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", int(1.5 * scale))
    except Exception: f = ImageFont.load_default()
    X = lambda p: (p[0] * scale, p[1] * scale)
    for a, b in s.segs: d.line([X(a), X(b)], fill=(0, 130, 0), width=2)
    for p in s.juncs: d.ellipse([p[0] * scale - 4, p[1] * scale - 4, p[0] * scale + 4, p[1] * scale + 4], fill=(0, 130, 0))
    for c in s.comps:
        b = c["sym"].bbox
        d.rectangle([(c["x"] + b[0]) * scale, (c["y"] - b[3]) * scale, (c["x"] + b[2]) * scale, (c["y"] - b[1]) * scale], outline=(150, 0, 0), width=2)
        for p in c["sym"].unit_pins(c["unit"]):
            e = pin_pos(c, p); dx, dy = {0: (1, 0), 180: (-1, 0), 90: (0, -1), 270: (0, 1)}[p[4]]
            d.line([X(e), X((e[0] + dx * p[5], e[1] + dy * p[5]))], fill=(150, 0, 0), width=2)
            if c["sym"].show_names and dy == 0:
                tx = e[0] + dx * (p[5] + 0.6)
                d.text((tx * scale - (len(p[1]) * 0.9 * scale if dx < 0 else 0), e[1] * scale - 0.9 * scale), p[1], fill=(0, 100, 100), font=f)
    for nme, b, k, o in s.boxes:
        if nme.startswith("sheet "): d.rectangle([b[0] * scale, b[1] * scale, b[2] * scale, b[3] * scale], outline=(150, 0, 150), width=2)
        if k == "text" and nme != "note":
            t = nme.split(" of ")[0].replace("text ", "").replace("label ", "")
            if b[2] - b[0] < 2: t = "\n".join(t)
            d.text((b[0] * scale + 1, b[1] * scale + 1), t, fill=(0, 0, 160), font=f)
    for x, y in s.ncs: d.line([X((x - 0.8, y - 0.8)), X((x + 0.8, y + 0.8))], fill="blue", width=2); d.line([X((x - 0.8, y + 0.8)), X((x + 0.8, y - 0.8))], fill="blue", width=2)
    for text, x, y, *_ in s.texts: d.text((x * scale, y * scale), text, fill=(60, 60, 60), font=f)
    im.save(path)
