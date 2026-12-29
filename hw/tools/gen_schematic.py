#!/usr/bin/env python3
import inspect
"""Generate the schematics of BattHub, a 3S-13S battery core and its power modules (KiCad 7 format).

Usage: python3 gen_schematic.py <output_dir> [--preview <png_dir>]

kicad_lib.py holds the symbols, the sheet model and the checks (netlist against intent, shorts, opens, overlaps).
This file defines the sheets, and at the end BOARDS lists which sheets make up each board.
"""
import json, os, re, sys
import kicad_lib as bb
import paginate as pg
from unhook import unhook
from kicad_lib import Sym, Sheet, SY, FP, P, add, mkic, rect, r4

HSOF = {"1": "1", "2": "2", "3": "3"}                      # symbol pin (1 G, 2 S, 3 D) to footprint pad
N = 13                                                      # cells on the balance header
PROJECT = "BattHub"
FPD = bb.FPDPAK
FP["xh14"] = "Connector_JST:JST_XH_B14B-XH-A_1x14_P2.50mm_Vertical"
FP["cp10l"] = "Capacitor_SMD:CP_Elec_10x10"

# BQ76952, TQFP-48. Pin numbers from the datasheet pin table (SLUSE13B).
VC = ["48", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16"]    # VC16 down to VC0
_l = [("39", "PDSG", 34.29)] + [(num, "VC%d" % (16 - i), 31.75 - 2.54 * i) for i, num in enumerate(VC)] + [("17", "VSS", -16.51)]
_p = [(num, nm, -17.78, y, 0, 2.54, P) for num, nm, y in _l]
_p += [(num, "NC", -17.78, -24.13 - 2.54 * i, 0, 2.54, "no_connect") for i, num in enumerate(("19", "44"))]
_p += [(r.split()[0], r.split()[1], 17.78, 31.75 - 2.54 * i, 180, 2.54, P) for i, r in enumerate(bb.R) if r]
_s = Sym("BQ76952", "U", [rect(-15.24, -39.37, 15.24, 36.83, fill="background")], _p, (-15.24, -39.37, 15.24, 36.83), show_names=True, show_nums=True)
_s.base = "BQ76942"; add(_s)
_s = Sym("CONN14U", "J", None, None, (-2.54, -1.27, 2.54, 1.27), show_nums=True,
         units=[([rect(-2.54, -1.27, 2.54, 1.27, fill="background")], [(str(i), str(i), 5.08, 0, 180, 2.54, P)]) for i in range(1, N + 2)])
_s.base = "CONN9U"; add(_s)
# BQ77216, TSSOP-24: same pin numbers as BusBar's symbol, drawn for 13 cells on the left and the tied inputs on top.
_num = {p[1]: p[0] for p in SY["BQ77216"].pins}
mkic("BQ77216_13", top=[(_num["V%d" % i], "V%d" % i) for i in (13, 14, 15, 16)] + [None, (_num["VDD"], "VDD")],
     left=[(_num["V%d" % i], "V%d" % i) for i in range(12, 0, -1)],
     right=[(_num[k], k) for k in ("COUT", "DOUT", "TS")] + [(p[0], p[1], "nc") for p in SY["BQ77216"].pins if p[6] == "no_connect"],
     bottom=[(_num["VSS"], "VSS")], lp=10.16, tp=7.62)

FPH = "Package_TO_SOT_SMD:Infineon_PG-HSOF-8-1"             # TOLL power FET, for the pack path
for _nm in ("NFET_H_SD", "NFET_H_DS"):
    _b = SY[_nm]; _s = Sym(_nm + "_TOLL", "Q", _b.gfx, [(HSOF[p[0]],) + tuple(p[1:]) for p in _b.pins], _b.bbox); _s.base = _nm; add(_s)
def toll(nets): return {HSOF[k]: v for k, v in nets.items()}

LOCAL = set()                                               # labels that stay inside one sheet
class Shifted:
    """View of a sheet with every x moved by dx, so BusBar's coordinates can be kept for the right-hand side."""
    def __init__(s, sheet, dx): s.s, s.dx = sheet, dx
    def C(s, sym, ref, value, x, y, nets, fp="", unit=1, txt="auto", **k):
        if isinstance(txt, tuple): txt = (txt[0] + s.dx, txt[1], txt[2], txt[3] + s.dx, txt[4], txt[5])
        return s.s.C(sym, ref, value, x + s.dx, y, nets, fp, unit=unit, txt=txt, **k)
    def W(s, *pts): s.s.W(*[(x + s.dx, y) for x, y in pts])
    def PW(s, sym, x, y): s.s.PW(sym, x + s.dx, y)
    def HL(s, nm, shape, x, y, ang): s.s.HL(nm, shape, x + s.dx, y, ang)
    def NC(s, x, y): s.s.NC(x + s.dx, y)

mkic("CONN2R", prefix="J", right=[("1", "+"), ("2", "-")])
def pack_monitor():
    s = Sheet("pack_monitor", "BattHub core - Pack input and cell monitor", base=0, paper=("A2", 800, 420))
    LX = {k: 450.0 if k > 6 else 560.0 for k in range(N + 1)}                # the cells stand in two equal columns, 13 to 7 and 6 to 1; x of a cell's column
    LX = {k: r4(round(v / 1.27) * 1.27) for k, v in LX.items()}; Y = {k: 20.32 + ((N if k > 6 else 6) - k) * 20.32 for k in range(N + 1)}                 # tap line y
    DX, ICY = 12.7, 142.24
    XP = 139.7 + DX                                                        # IC left pin ends
    PINY = {k: 120.65 + 2.54 * (12 - k) for k in range(N)}; PINY[13] = 110.49
    for k in range(N + 1):
        y, x0 = Y[k], LX[k]; tap, vcn = "TAP%d" % k, "VCN%d" % k; LOCAL.add(vcn)
        s.W((x0 + 53.34, y), (x0 + 86.36, y))
        s.HL(tap, "passive", x0 + 53.34, y, 180)
        s.C("R_H", "R%d" % (140 + k), "100R", x0 + 90.17, y, {"1": tap, "2": vcn}, FP["r0603"], **({} if k else dict(txt=(x0 + 89.535, y - 2.54, "r", x0 + 90.805, y - 2.54, "l"))))
        s.lane((x0 + 93.98, y), 1, vcn, [("w", 15.24), loc(vcn)]); s.lane((XP, PINY[k]), -1, vcn, [("w", 10.16), loc(vcn)])
    x0, y = LX[7], Y[7] + 20.32; s.W((x0 + 53.34, y), (x0 + 60.96, y)); s.W((x0 + 60.96, y), (x0 + 71.12, y)); s.HL("TAP6", "passive", x0 + 53.34, y, 180); s.lane((x0 + 99.06, y), 1, "VCN6", [("w", 10.16), loc("VCN6")])      # lower end of the first column
    s.W((XP - 2.54, 120.65), (XP - 2.54, 113.03), (XP, 113.03))            # VC15 = VC14 = VC13 = VC12
    for y in (115.57, 118.11): s.W((XP - 2.54, y), (XP, y))
    for k in range(1, N + 1):
        yk, x0 = Y[k], LX[k]; yb = yk + 20.32; yg = yk + 12.7
        tap, low, g, dr = "TAP%d" % k, "TAP%d" % (k - 1), "GATE%d" % k, "BLEED%d" % k
        s.C("R_V", "R%d" % (100 + k), "22R 1W", x0 + 60.96, yk + 3.81, {"1": tap, "2": dr}, FP["r2512"], txt="L")
        s.C("NFET_V_GR", "Q%d" % (100 + k), "N LVT", x0 + 60.96, yg, {"3": dr, "2": low, "1": g})
        s.W((x0 + 60.96, yg + 5.08), (x0 + 60.96, yb)); s.W((x0 + 66.04, yg), (x0 + 74.93, yg))
        s.C("DZ_V_KT", "D%d" % (100 + k), "5V1", x0 + 71.12, yg + 3.81, {"1": g, "2": low}, FP["sod123"], txt="R")
        s.C("R_H", "R%d" % (120 + k), "1k", x0 + 78.74, yg, {"1": g, "2": "VCN%d" % (k - 1)}, FP["r0603"], txt=(x0 + 78.74, yg - 2.54, "r", x0 + 79.375, yg - 2.54, "l"))
        s.W((x0 + 82.55, yg), (x0 + 99.06, yg), (x0 + 99.06, yb))
        s.C("C_V", "C%d" % (100 + k), "220n", x0 + 104.14, yk + 10.16, {"1": "VCN%d" % k, "2": "VCN%d" % (k - 1)}, FP["c0603"])
        s.W((x0 + 104.14, yk), (x0 + 104.14, yk + 6.35)); s.W((x0 + 104.14, yk + 13.97), (x0 + 104.14, yb))
    t = Shifted(s, DX); C, W, PW, HL = t.C, t.W, t.PW, t.HL
    RX = 175.26
    icn = {num: "VCN%d" % (13 if v == 16 else min(v, 12)) for num, v in zip(VC, range(16, -1, -1))}
    icn.update({"39": "PDSG", "17": "VSS", "46": "CP1", "47": "BAT", "45": "CHG", "43": "DSG", "42": "PACK_PIN", "41": "LD_PIN", "40": "NC_PCHG",
                "38": "VSS", "37": "VSS", "36": "VSS", "35": "NC_REG1", "34": "NC_REG2", "24": "REG18", "21": "TS1", "22": "TS2_WAKE", "23": "TS3",
                "25": "ALERT", "26": "SCL", "27": "SDA", "28": "NC_HDQ", "29": "CFETOFF", "30": "DFETOFF", "31": "TS_CONV", "32": "RLY_EN",
                "33": "RST_SHUT", "20": "SRN", "18": "SRP"})
    C("BQ76952", "U1", "BQ76952", 157.48, ICY, icn, FP["tqfp48"])
    for y in (125.73, 135.89, 138.43, 158.75): t.NC(RX, y)
    W((139.7, 158.75), (134.62, 158.75)); PW("VSS", 134.62, 158.75)
    # ---- pack + input, fuse, TVS
    _y = SY["CONN2R"]; s.IC("CONN2R", "J1", "PACK", DX + 151.13 - 2.54 - _y.hw, 50.8 + _y.hh0, {"+": "PACK_IN", "-": "PACK_NEG"}, "BattHub:XT60PW-M_or_Lugs_M4")
    LOCAL.add("PACK_NEG"); W((151.13, 60.96), (151.13, 68.58)); HL("PACK_NEG", "passive", 151.13, 68.58, 270)
    C("FUSE_H", "F1", "30A 58V", 157.48, 40.64, {"1": "PACK_IN", "2": "PFU"}, "Fuse:Fuseholder_Blade_Mini_Keystone_3568")
    W((151.13, 50.8), (151.13, 40.64), (153.67, 40.64)); W((161.29, 40.64), (163.83, 40.64)); LOCAL.add("PFU"); HL("PFU", "passive", 163.83, 40.64, 0); W((165.1, 50.8), (203.2, 50.8))
    C("D_V_KT", "D1", "SMDJ58A", 165.1, 60.96, {"1": "VBAT", "2": "VSS"}, FP["smc"], txt="L")
    C("C_V", "C5", "47u 100V", 177.8, 60.96, {"1": "VBAT", "2": "VSS"}, FP["cp10l"])
    W((177.8, 50.8), (177.8, 57.15)); W((177.8, 64.77), (177.8, 67.31)); PW("VSS", 177.8, 67.31)
    W((165.1, 50.8), (165.1, 57.15)); W((165.1, 64.77), (165.1, 67.31)); PW("VSS", 165.1, 67.31)
    # ---- predischarge path, Q3
    W((170.18, 50.8), (170.18, 30.48), (185.42, 30.48)); W((170.18, 30.48), (160.02, 30.48)); HL("VBAT", "output", 160.02, 30.48, 180)
    C("PFET_H_SD_GT", "Q3", "IRFR5410", 190.5, 30.48, {"2": "VBAT", "3": "PRE_A", "1": "PDSG"}, FPD)
    C("R_V", "R5", "1M", 180.34, 26.67, {"1": "PDSG", "2": "VBAT"}, FP["r0603"], txt="L")
    W((180.34, 22.86), (180.34, 20.32), (190.5, 20.32))
    W((139.7, 107.95), (132.08, 107.95), (132.08, 17.78), (190.5, 17.78), (190.5, 25.4))
    W((195.58, 30.48), (204.47, 30.48))
    C("D_H_AK", "D3", "ES1D", 208.28, 30.48, {"2": "PRE_A", "1": "PRE_K"}, FP["sma"])
    W((212.09, 30.48), (219.71, 30.48))
    C("R_H", "R6", "470R pulse", 223.52, 30.48, {"1": "PRE_K", "2": "VPK"}, FP["r2512"])
    W((227.33, 30.48), (266.7, 30.48), (266.7, 50.8))
    # ---- main FETs
    C("NFET_H_SD_TOLL", "Q1", "IPT015N10N5", 208.28, 50.8, toll({"2": "VBAT", "3": "FET_MID", "1": "CHG_G"}), FPH)
    W((213.36, 50.8), (223.52, 50.8))
    C("NFET_H_DS_TOLL", "Q2", "IPT015N10N5", 228.6, 50.8, toll({"3": "FET_MID", "2": "VPK", "1": "DSG_G"}), FPH)
    W((233.68, 50.8), (274.32, 50.8)); HL("VPK", "output", 274.32, 50.8, 0)
    C("R_V", "R3", "10M", 200.66, 54.61, {"1": "VBAT", "2": "CHG_G"}, FP["r0603"], txt="L")
    W((200.66, 58.42), (208.28, 58.42))
    W((RX, 115.57), (198.12, 115.57), (198.12, 68.58), (199.39, 68.58))
    C("R_H", "R1", "1k", 203.2, 68.58, {"1": "CHG", "2": "CHG_G"}, FP["r0603"])
    W((207.01, 68.58), (208.28, 68.58), (208.28, 55.88))
    C("R_V", "R4", "10M", 236.22, 54.61, {"1": "VPK", "2": "DSG_G"}, FP["r0603"])
    W((236.22, 58.42), (228.6, 58.42))
    W((RX, 118.11), (218.44, 118.11), (218.44, 68.58), (219.71, 68.58))
    C("R_H", "R2", "1k", 223.52, 68.58, {"1": "DSG", "2": "DSG_G"}, FP["r0603"])
    W((227.33, 68.58), (228.6, 68.58), (228.6, 55.88))
    C("R_V", "R7", "10k", 251.46, 60.96, {"1": "VPK", "2": "PACK_PIN"}, FP["r0603"])
    W((251.46, 50.8), (251.46, 57.15)); W((251.46, 64.77), (251.46, 120.65), (RX, 120.65))
    C("R_V", "R8", "10k", 259.08, 60.96, {"1": "VPK", "2": "LD_PIN"}, FP["r0603"])
    W((259.08, 50.8), (259.08, 57.15)); W((259.08, 64.77), (259.08, 123.19), (RX, 123.19))
    # ---- BAT supply, charge pump
    C("D_V_AT", "D2", "1N4148W", 193.04, 73.66, {"2": "VBAT", "1": "BAT_D"}, FP["sod123"], txt="L")
    W((193.04, 50.8), (193.04, 69.85)); W((193.04, 85.09), (193.04, 113.03), (RX, 113.03))
    C("R_V", "R12", "10R", 193.04, 81.28, {"1": "BAT_D", "2": "BAT"}, FP["r0603"], txt="L")
    C("C_V", "C1", "1u 100V", 177.8, 90.17, {"1": "BAT", "2": "VSS"}, FP["c0805"], txt="L")
    W((193.04, 86.36), (177.8, 86.36)); W((177.8, 93.98), (177.8, 96.52)); PW("VSS", 177.8, 96.52)
    C("C_H", "C2", "1u", 187.96, 101.6, {"1": "CP1", "2": "BAT"}, FP["c0603"], txt=(187.96, 97.79, "c", 187.96, 105.41, "c"))
    W((RX, 110.49), (180.34, 110.49), (180.34, 101.6), (184.15, 101.6)); W((191.77, 101.6), (193.04, 101.6))
    # ---- unused regulator pins and FUSE to VSS
    W((RX, 128.27), (180.34, 128.27), (180.34, 133.35), (RX, 133.35)); W((RX, 130.81), (180.34, 130.81)); W((180.34, 130.81), (185.42, 130.81)); PW("VSS", 185.42, 130.81)
    # ---- REG18, thermistors
    W((RX, 140.97), (266.7, 140.97))
    C("C_V", "C3", "2u2", 266.7, 144.78, {"1": "REG18", "2": "VSS"}, FP["c0603"])
    W((266.7, 148.59), (266.7, 151.13)); PW("VSS", 266.7, 151.13)
    W((RX, 143.51), (254.0, 143.51))
    C("CONN2", "J3", "PACK NTC", 259.08, 143.51, {"1": "TS1", "2": "VSS"}, TB(2, "2.54"), txt=(259.08, 151.13, "c", 259.08, 153.67, "c"))
    W((254.0, 146.05), (248.92, 146.05), (248.92, 148.59)); PW("VSS", 248.92, 148.59)
    W((RX, 148.59), (223.52, 148.59))
    C("R_V", "RT1", "10k NTC", 223.52, 152.4, {"1": "TS3", "2": "VSS"}, FP["r0603"])
    W((223.52, 156.21), (223.52, 158.75)); PW("VSS", 223.52, 158.75)
    W((RX, 166.37), (254.0, 166.37))
    HL("TS_CONV", "input", 254.0, 166.37, 0)
    for nm, shape, y in (("TS2_WAKE", "input", 146.05), ("ALERT", "output", 151.13), ("SCL", "input", 153.67), ("SDA", "bidirectional", 156.21),
                         ("CFETOFF", "input", 161.29), ("DFETOFF", "input", 163.83), ("RST_SHUT", "input", 171.45)):
        W((RX, y), (187.96, y)); HL(nm, shape, 187.96, y, 0)
    # ---- master disconnect: a real contact on two heavy wires, right behind the fuse, in front of everything on the board
    s.lane((386.08, 50.8), -1, "PFU", [("w", 25.4), loc("PFU")])
    s.C("CONN2", "J5", "MASTER SWITCH", 391.16, 50.8, {"1": "PFU", "2": "VBAT"}, "BattHub:XT60PW-F_or_Lugs_M4")
    s.W((386.08, 53.34), (381.0, 53.34), (381.0, 71.12)); s.lane((381.0, 71.12), -1, "VBAT", [("w", 20.32), ("hl", "VBAT", "output")])
    W((RX, 168.91), (187.96, 168.91)); HL("RLY_EN", "output", 187.96, 168.91, 0)
    # ---- gate clamps for Q1 and Q2
    for x0, g, src, ref in ((386.08, "CHG_G", "VBAT", "D4"), (441.96, "DSG_G", "VPK", "D5")):
        LOCAL.add(g); s.lane((x0, 106.68), -1, g, [("w", 10.16), loc(g)]); xz, yz = s.hang((x0, 106.68), g, [("s", "Z", ref, "15V", FP["sod123"], src)]); s.lane((xz, yz), -1, src, [("w", 10.16), ("hl", src, "passive")])
    for x0, y0, g in ((208.28, 63.5, "CHG_G"), (228.6, 63.5, "DSG_G")): W((x0, y0), (x0 + 3.81, y0)); HL(g, "passive", x0 + 3.81, y0, 0)
    # ---- pack -, sense resistor
    HL("PACK_NEG", "passive", 170.18, 228.6, 180)
    W((170.18, 228.6), (180.34, 228.6))
    C("NFET_H_DS_TOLL", "Q5", "IPT015N10N5", 185.42, 228.6, toll({"3": "PACK_NEG", "2": "VSS", "1": "RP_G"}), FPH)   # reverse-polarity FET: off when the main leads are swapped
    W((190.5, 228.6), (217.17, 228.6))
    W((185.42, 233.68), (185.42, 241.3))
    s.lane((185.42 + DX, 241.3), -1, "RP_G", [("w", 5.08), ("s", "R", "R60", "2M2", FP["r0603"], "VBAT"), ("w", 5.08), ("hl", "VBAT", "output")])
    _, mrp = s.lane((185.42 + DX, 241.3), 1, "RP_G", [("w", 10.16), ("m", "z"), ("w", 12.7), ("m", "r")])
    s.hang(mrp["z"], "RP_G", [("s", "Z", "D60", "12V", FP["sod123"], "VSS"), ("g", "VSS")])
    s.hang(mrp["r"], "RP_G", [("s", "R", "R61", "10M", FP["r0603"], "VSS"), ("g", "VSS")])
    C("R_H", "R9", "1m 3W", 220.98, 228.6, {"1": "VSS", "2": "GND"}, FP["r2512"])
    W((224.79, 228.6), (241.3, 228.6))
    W((203.2, 228.6), (203.2, 231.14)); PW("VSS", 203.2, 231.14); PW("PWR_FLAG", 208.28, 228.6)
    W((241.3, 228.6), (241.3, 231.14)); PW("GND", 241.3, 231.14); PW("PWR_FLAG", 236.22, 228.6)
    W((RX, 176.53), (228.6, 176.53), (228.6, 212.09)); W((RX, 179.07), (213.36, 179.07), (213.36, 212.09))
    C("R_V", "R10", "100R", 213.36, 215.9, {"1": "SRP", "2": "VSS"}, FP["r0603"], txt="L")
    W((213.36, 219.71), (213.36, 228.6))
    C("R_V", "R11", "100R", 228.6, 215.9, {"1": "SRN", "2": "GND"}, FP["r0603"])
    W((228.6, 219.71), (228.6, 228.6))
    C("C_H", "C4", "100n", 220.98, 200.66, {"1": "SRP", "2": "SRN"}, FP["c0603"])
    W((213.36, 200.66), (217.17, 200.66)); W((224.79, 200.66), (228.6, 200.66))
    s.T("NOTES\n"
        "1. 13S mapping: cells 1-12 on VC0-VC12, cell 13 on VC15-VC16. VC13, VC14 and VC15 are shorted to VC12 at the IC. TI requires real cells\n"
        "   on VC0-VC1, VC1-VC2 and VC15-VC16. 3S-12S packs use an adapter cable: bottom cells to the bottom inputs, top cell to the top input.\n"
        "2. Balancing as on BusBar: the drop across the lower 100R input resistor turns on that cell's N-FET, which bleeds the cell through 22R\n"
        "   (about 190 mA). Q101-Q113 need RDS(on) specified at VGS = 1.5 V or lower. Part TBD. Firmware limits how many cells bleed at once.\n"
        "3. Q1 = charge FET, Q2 = discharge FET, common drain, 100 V, 1.5 mOhm TOLL. Q3/D3/R6 = predischarge path (PDSG). The pack path is sized for\n"
        "   about 23 A continuous and 38 A for a few seconds (a nearly empty 3S pack): about 1.1 W in each FET and 0.5 W in R9 at 23 A.\n"
        "4. VSS = pack negative after the reverse-polarity FET Q5. GND = system ground, on the load side of R9.\n"
        "5. C5 and D1 damp and clamp the plug-in spike of a 13S pack. C5 must have an ESR of 1 ohm or less. R12 with C1 filters the BAT pin.\n"
        "6. R60/R61 are 2M2/10M, not BusBar's 100k/1M: at 54.6 V, 100k into the 12 V zener would draw about 0.4 mA from the pack all the time.\n"
        "7. TS2_WAKE: the controller pulls this line to VSS for a short time to wake U1 from SHUTDOWN. It must not hold it low: U1 then cannot shut down.\n"
        "8. The always-on regulator is not switched by U1 as on BusBar. It runs from VBAT whenever J5 is closed (about 10 uA), so that the controller always\n"
        "   sees the charger and the main switch. Nothing on this board needs the pack to be unplugged to start again.\n"
        "9. CHECK before layout: FUSE/BREG/REGIN tied to VSS when unused, PDSG gate drive of Q3, gate-source protection for Q3,\n"
        "   pulse rating of R6, heat of F1 and its holder at 23 A, C2 value for the gate charge of Q1 and Q2, trip delays long enough for motor dips on 3S (7.6 V seen).\n"
        "10. Shorts: every output has its own cutoff. U1 is the second line: set its short-circuit trip to 100 mV (100 A in R9) with a delay above 50 us, so the\n"
        "   output cutoffs act first. When U1 trips, every output drops, and the controller stays on. F1 is the last resort if Q1, Q2 or the board itself fails.\n"
        "   F1 is a plug-in MINI blade fuse, Littelfuse 0997030 (30 A, breaks 1000 A at 58 V), in a Keystone 3568 holder at the board edge. Above 7S never fit an\n"
        "   ordinary 32 V blade fuse: it fits the holder but may not break the arc. A strong pack can deliver more than 1000 A, and nothing here protects the pack\n"
        "   leads: keep a fuse in the lead at the pack.\n"
        "11. J5 = master disconnect: a panel switch on two heavy wires, right behind the fuse. Open = nothing on this board has a path to pack plus. The relays on the\n"
        "   balance_relays sheet then drop out and open the balance leads too, so the pack drains only by its own self-discharge. Charging needs the disconnect closed.\n"
        "   Switch: DC, rated for the fuse current at the pack's full voltage. A 32 V DC switch is enough up to 7S. Without a switch, plug in a wired link.\n"
        "   J1 and pin 1 of J5 are always live while the pack is wired in: cover the bare lugs. Fuse the pack lead at the pack, and take the fuse out before touching a lug.\n"
        "   J1 and J5 each take an XT60 or two M4 ring lugs, in the same copper. XT60: male at J1, female at J5, because its pin 1 is live.\n"
        "12. Closing J5 only charges C5: Q1, Q2 and the relays are off until the controller has started. It closes the relays (RLY_EN), checks every cell,\n"
        "   then fills the bus through R6 and turns Q1 and Q2 on. Before that U1 must not act on the missing cell voltages.\n"
        "13. Opening J5 cuts the Pi at once. For a clean shutdown turn the small Main switch off first.\n"
        "14. D4 and D5 clamp the gates of Q1 and Q2: when J5 opens under load the sources fall to 0 V while D2 and C1 still hold U1 at pack voltage.\n"
        "15. If J5 opens during charging, the charger keeps the board alive. Firmware sees no charge current, stops the charger, and the board goes dark.\n"
        "16. RLY_EN is U1's DDSG pin used as an output (1.8 V). It is low when U1 shuts down.\n"
        "17. CHECK: DDSG as output against the enable threshold of U1801, pulse current of D4/D5, motor braking energy on VPK when J5 opens at speed, J5 heat at 23 A.", 300.0, 235.0)
    return s

# Omron G6K-2F, two changeover contacts. 1/8 coil, 3 and 6 common, 4 and 5 normally open, 2 and 7 normally closed.
mkic("G6K2F", prefix="K", lp=7.62, left=[("3", "COM1"), ("6", "COM2"), ("1", "COIL+"), ("8", "COIL-")], right=[("4", "NO1"), ("5", "NO2"), ("2", "NC1", "nc"), ("7", "NC2", "nc")], minhw=12.7)
mkic("CONN14B", prefix="J", lp=5.08, left=[(str(k + 1), "B%d" % k) for k in range(N + 1)])
RELAYS = [(1, 2), (3, 13), (4, 5), (6, 7), (8, 9), (10, 11), (12, None)]    # taps switched by K1801-K1807: the first two are all a 4S pack needs
def balance_relays():
    s = Sheet("balance_relays", "BattHub core - Relays that disconnect the balance leads", base=1800, paper=("A2", 594, 420))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    bal = lambda k: "TAP0" if k == 0 else "BAL%d" % k
    y = SY["CONN14B"]; s.IC("CONN14B", "J4", "BAL 13S", 81.28, 45.72 + y.hh0, {"B%d" % k: bal(k) for k in range(N + 1)}, FP["xh14"])
    for k in range(N + 1): s.lane(s.P("J4", "B%d" % k), -1, bal(k), [("w", 5.08), ("hl", "TAP0", "passive") if k == 0 else loc(bal(k))])
    y = SY["G6K2F"]
    for i, (a, b) in enumerate(RELAYS):
        ref = "K%d" % (1801 + i); x0, y0 = 208.28 + 121.92 * (i % 3), 45.72 + 55.88 * (i // 3)
        s.IC("G6K2F", ref, "G6K-2F DC5", x0, y0 + y.hh0, {"COM1": bal(a), "NO1": "TAP%d" % a, "COM2": bal(b) if b else "NC", "NO2": "TAP%d" % b if b else "NC", "COIL+": "RLY_5V", "COIL-": "GND"}, "BattHub:Relay_G6K-2F")
        for p, q, k in (("COM1", "NO1", a), ("COM2", "NO2", b)):
            if k: s.lane(s.P(ref, p), -1, bal(k), [("w", 5.08), loc(bal(k))]); s.lane(s.P(ref, q), 1, "TAP%d" % k, [("w", 5.08), ("hl", "TAP%d" % k, "passive")])
            else: s.NC(*s.P(ref, p)); s.NC(*s.P(ref, q))
        s.lane(s.P(ref, "COIL+"), -1, "RLY_5V", [("w", 5.08), loc("RLY_5V")]); s.lane(s.P(ref, "COIL-"), -1, "GND", G)
    # coil supply: on = every fitted relay closed
    U = "U1801"; y = SY["LMR38020"]; y0 = 213.36
    s.IC("LMR38020", U, "LMR38020S", 185.42, y0 + y.hh0, {"VIN": "VBAT", "EN": "RLY_EN", "RT": "RTR", "BOOT": "BTR", "SW": "SWR", "FB": "FBR", "PG": "NC", "GND": "GND"}, "Package_SO:TI_SO-PowerPAD-8_ThermalVias")
    L = lambda nm, net, items: s.lane(s.P(U, nm), -1, net, items)
    _, m = L("VIN", "VBAT", [("w", 15.24), ("m", "a"), ("w", 15.24), ("m", "b"), ("w", 15.24), ("hl", "VBAT", "input")])
    s.hang(m["a"], "VBAT", [cap("100n 100V", "GND"), ("g", "GND")], up=True); s.hang(m["b"], "VBAT", [cap("4u7 100V", "GND", "c1210"), ("g", "GND")], up=True)
    _, m = L("EN", "RLY_EN", [("w", 45.72), ("m", "r"), ("w", 10.16), ("hl", "RLY_EN", "input")]); s.hang(m["r"], "RLY_EN", [res("100k", "GND"), ("g", "GND")])
    L("RT", "RTR", [("w", 2.54), res("64k9", "GND")] + G)
    xs, ys = s.P(U, "SW"); xb = xs + 15.24; yb = s.P(U, "BOOT")[1]
    s.lane((xs, yb), 1, "BTR", [("w", 3.81), cap("100n", "SWR"), ("w", 3.81)]); s.W((xb, yb), (xb, ys)); s.W((xs, ys), (xb, ys))
    _, m = s.lane((xb, ys), 1, "SWR", [("w", 2.54), ("s", "L", s.ref("L"), "47u 0.6A", "Inductor_SMD:L_Bourns-SRN4018", "RLY_5V"), ("w", 5.08), ("m", "f"), ("w", 15.24), ("m", "o"), ("w", 15.24), ("m", "d"), ("w", 10.16), loc("RLY_5V")])
    s.hang(m["o"], "RLY_5V", [cap("22u 10V", "GND", "c0805"), ("g", "GND")], up=True); s.hang(m["d"], "RLY_5V", [("s", "DR", s.ref("D"), "B5819W", FP["sod123"], "GND"), ("g", "GND")], up=True)
    xf = m["f"][0]; yf = s.P(U, "FB")[1]; s.hang(m["f"], "RLY_5V", [res("100k", "FBR"), ("w", yf - ys - 7.62)])
    s.W(s.P(U, "FB"), (xf, yf)); s.hang((xf, yf), "FBR", [res("24k9", "GND"), ("g", "GND")]); s.NC(*s.P(U, "PG")); bb.gnd_bottom(s, U, ["GND"])
    # links for packs under 13S
    for i, k in enumerate(range(2, 12)):
        x0, y0 = 360.68 + 101.6 * (i % 2), 208.28 + 12.7 * (i // 2)
        s.lane((x0, y0), -1, "TAP%d" % k, [("w", 5.08), ("hl", "TAP%d" % k, "passive")]); s.lane((x0, y0), 1, "TAP%d" % k, [res("0R DNP", "TAP%d" % (k + 1)), ("w", 5.08), ("hl", "TAP%d" % (k + 1), "passive")])
    s.T("NOTES\n"
        "1. The balance leads reach the board only through normally open contacts. With the master disconnect open there is no coil supply, so every contact opens\n"
        "   and nothing on the board touches the cells. TAP0 stays connected: it is the same point as pack minus, and alone it cannot carry a current.\n"
        "2. U1801 makes 5.0 V for the coils from VBAT, so the relays can close before the pack FETs do. Each coil takes about 21 mA: 0.2 W for two relays, 0.7 W for seven.\n"
        "   RLY_EN comes from the cell monitor. In standby and with an empty pack the relays are open as well, and firmware closes them now and then to check the cells.\n"
        "3. Relays to fit: 13S all seven. 4S only K1801 and K1802. 3S the same two.\n"
        "4. Links, only for packs under 13S and only between inputs whose relay contact is not fitted or not wired: they join the unused inputs to the highest used one below.\n"
        "   4S: fit all links from TAP3 to TAP12 (nine). 3S: also TAP2 to TAP3. As built none is fitted.\n"
        "   DANGER: a link between two inputs that both reach the pack shorts a cell. Never plug a bigger pack into a board with links.\n"
        "5. 4S wiring at J4: pin 1 pack minus, pins 2 to 4 cells 1 to 3, pin 14 pack plus.\n"
        "6. The contacts bounce and close in any order, like plugging in a balance plug. The filter capacitors between taps must be 100 V parts for that reason.\n"
        "7. The bleed current (about 190 mA) goes through the contacts, rated 1 A at 30 V DC. Firmware stops bleeding before it opens them.\n"
        "8. CHECK: G6K-2F pinout against the datasheet, coil voltage at high temperature, U1801 values at 5 V, U1 and U601 with one contact stuck open.", 30.48, 304.8)
    return s

def protector():
    s = Sheet("protector", "BattHub core - Second-level overvoltage protector", base=600)
    sy = SY["BQ77216_13"]; ICX, ICY = 254.0, 149.86
    nets = {"V%d" % i: "PV%d" % min(i, N) for i in range(1, 17)}
    nets.update(VDD="PVDD", COUT="OV2_TRIP", DOUT="NC", TS="PTS", VSS="VSS")
    s.IC("BQ77216_13", "U601", "BQ7721606", ICX, ICY, nets, FP["tssop24"])
    Pn = lambda nm: s.P("U601", nm)
    yj = Pn("V12")[1] - 10.16; yt = Pn("V13")[1] - 5.08; yv = yj - 17.78; xl = 60.96
    (xc, _), m = s.lane((xl, yj), 1, "TAP13", [("w", 5.08), ("m", "t"), ("w", 10.16), ("s", "R", s.ref("R"), "1k", FP["r0603"], "PV13"), ("w", 7.62)])
    s.HL("TAP13", "passive", xl, yj, 180)
    s.W((xc, yj), (xc + 10.16, yj), (xc + 10.16, yt), (Pn("V16")[0], yt))      # the ladder has equal steps; its top wire goes up to the top pins further on
    for i in range(N, 17): s.W(Pn("V%d" % i), (Pn("V%d" % i)[0], yt))
    xt = m["t"][0]; s.W((xt, yj), (xt, yv))
    (xd, _), m2 = s.lane((xt, yv), 1, "TAP13", [("w", 2.54), ("s", "R", s.ref("R"), "300R", FP["r0603"], "PVDD"), ("w", 10.16), ("m", "vd")])
    s.W((xd, yv), (Pn("VDD")[0], yv), Pn("VDD"))
    s.hang(m2["vd"], "PVDD", [("s", "C", s.ref("C"), "100n 100V", FP["c0603"], "VSS"), ("g", "VSS")])
    ys = {N: yj}
    for i in range(N - 1, 0, -1):
        y = ys[i] = Pn("V%d" % i)[1]
        (xe, _), _ = s.lane((xl, y), 1, "TAP%d" % i, [("w", 15.24), ("s", "R", s.ref("R"), "1k", FP["r0603"], "PV%d" % i), ("w", 7.62)])
        s.HL("TAP%d" % i, "passive", xl, y, 180); s.W((xe, y), Pn("V%d" % i))
    for i in range(N, 1, -1):
        ym = round((ys[i] + ys[i - 1]) / 2 / 1.27) * 1.27
        s.C("C_V", s.ref("C"), "100n", xc, ym, {"1": "PV%d" % i, "2": "PV%d" % (i - 1)}, FP["c0603"])
        s.W((xc, ys[i]), (xc, ym - 3.81)); s.W((xc, ym + 3.81), (xc, ys[i - 1]))
    s.hang((xc, ys[1]), "PV1", [("w", 1.27), ("s", "C", s.ref("C"), "100n", FP["c0603"], "VSS"), ("g", "VSS")])
    s.lane(Pn("COUT"), 1, "OV2_TRIP", [("w", 5.08), ("hl", "OV2_TRIP", "output")])
    s.lane(Pn("TS"), 1, "PTS", [("w", 2.54), ("s", "R", s.ref("R"), "10k", FP["r0603"], "VSS"), ("w", 2.54), ("g", "VSS")])
    bb.gnd_bottom(s, "U601", ["VSS"], pw="VSS")
    s.T("NOTES\n"
        "1. Same circuit as BusBar, extended to 13 cells. Pin numbers, 1k / 100n input filters and 300R / 100n VDD filter as there (SLUSE36).\n"
        "2. Cells 1-13 on V1-V13. V14-V16 are tied to V13 (top of stack).\n"
        "3. BQ7721606: trips at 4.275 V per cell after 1 s. COUT (active high) forces the charger off on the charger sheet.\n"
        "4. With an adapter cable for fewer cells, the unused inputs read 0 V. Undervoltage detection ignores inputs below 0.5 V.", 30.48, 254.0)
    return s

def charger():
    s = Sheet("charger", "BattHub core - Balance charger", base=700, paper=("A2", 594, 420))
    PY, yt = 60.96, 106.68
    sy = SY["BQ25756"]; ICX, ICY = 236.22, yt + 2.54 + sy.ht
    nets = dict(ACUV="ACUV", VAC="DCIN", ACP="DCIN", ACN="PCS", HIDRV1="HO1", BTST1="HB1", SW1="SW1", LODRV1="LO1", LODRV2="LO2", SW2="SW2", BTST2="HB2", HIDRV2="HO2",
                SRP="PMID", SRN="VPK", SCL="SCL", SDA="SDA", INT="CHG_INT", PG="CHG_PG", STAT1="NC", STAT2="NC", ICHG="GND", ILIM_HIZ="GND", CE="CE",
                REGN="REGN", DRV_SUP="REGN", TS="TS", FSW_SYNC="FSW", ACOV="GND", FB="FB", FBG="FBG", PGND="GND", PGND2="GND", PAD="GND")
    s.IC("BQ25756", "U701", "BQ25756", ICX, ICY, nets, FP["qfn36"])
    P = lambda nm: s.P("U701", nm)
    # the stage uses generic net names; map them to this sheet's names by renaming afterwards
    nmap = dict(PIN="DCIN", POUT="VPK")
    c0 = len(s.comps)
    pl, pr = bb.stage(s, "U701", dict(VIN="VAC", CSA="ACP", CSB="ACN", HO1="HIDRV1", HB1="BTST1", SW1="SW1", LO1="LODRV1", LO2="LODRV2", SW2="SW2", HB2="BTST2", HO2="HIDRV2", ISP="SRP", ISN="SRN"),
                   yt, PY, dict(rcs="5m", rout="5m", fet="BSC0805LS", l="10u 15A", cin=["1u 50V", "10u 50V", "100u 50V"], cpcs=["10u 50V"] * 3, cmid=["4u7 100V"] * 3, cout=["4u7 100V"] * 3 + ["47u 100V"] * 4, sense_filter="470n"))
    for c in s.comps[c0:]:
        if c["value"] == "47u 100V": c["fp"] = FP["cp10l"]
        c["nets"] = {k: nmap.get(v_, v_) for k, v_ in c["nets"].items()}
    xa, ya = P("ACUV"); s.W((xa, ya), (xa, ya - 5.08))
    s.C("R_H", s.ref("R"), "1M", xa + 3.81, ya - 5.08, {"1": "ACUV", "2": "DCIN"}, FP["r0603"])
    s.lane((xa, ya - 5.08), -1, "ACUV", [("w", 2.54), ("s", "R", s.ref("R"), "130k", FP["r0603"], "GND"), ("w", 2.54), ("g", "GND")])
    # DC input: connector, fuse, TVS
    _, m = s.lane(pl, -1, "DCIN", [("w", 7.62), ("m", "tvs"), ("w", 12.7), ("s", "F", s.ref("F"), "10A", "", "VEXT"), ("w", 5.08), ("hl", "VEXT", "input")])
    s.hang(m["tvs"], "DCIN", [("s", "DR", s.ref("D"), "SMDJ30A", FP["smc"], "GND"), ("g", "GND")], side="L")
    # left side
    L = lambda nm, items: s.lane(P(nm), -1, nets[nm], items)
    L("SCL", [("w", 5.08), ("hl", "SCL", "input")]); L("SDA", [("w", 5.08), ("hl", "SDA", "bidirectional")])
    L("INT", [("w", 5.08), ("hl", "CHG_INT", "output")]); L("PG", [("w", 5.08), ("hl", "CHG_PG", "output")])
    L("ICHG", [("w", 2.54), ("g", "GND")]); L("ILIM_HIZ", [("w", 2.54), ("g", "GND")])
    _, m = L("CE", [("w", 15.24), ("m", "c1"), ("w", 5.08), ("s", "R", s.ref("R"), "10k", FP["r0603"], "+3V3A"), ("w", 2.54), ("u", "+3V3A")])
    xc, yc = m["c1"]
    s.C("NFET_V_GL", s.ref("Q"), "2N7002", xc, yc + 10.16, {"3": "CE", "2": "GND", "1": "CE_G"}, FP["sot23"])
    s.W((xc, yc), (xc, yc + 5.08)); s.PW("GND", xc, yc + 15.24)
    _, m = s.lane((xc - 5.08, yc + 10.16), -1, "CE_G", [("w", 2.54), ("m", "g1"), ("w", 15.24), ("m", "g2"), ("w", 7.62), ("s", "R", s.ref("R"), "10k", FP["r0603"], "CHG_EN"), ("w", 2.54), ("hl", "CHG_EN", "input")])
    s.hang(m["g1"], "CE_G", [("s", "R", s.ref("R"), "100k", FP["r0603"], "GND"), ("g", "GND")], side="L")
    xg, yg = m["g2"]
    s.C("NFET_V_GL", s.ref("Q"), "2N7002", xg, yg + 10.16, {"3": "CE_G", "2": "GND", "1": "OV_G"}, FP["sot23"])
    s.W((xg, yg), (xg, yg + 5.08)); s.PW("GND", xg, yg + 15.24)
    _, m = s.lane((xg - 5.08, yg + 10.16), -1, "OV_G", [("w", 2.54), ("m", "g3"), ("w", 7.62), ("s", "R", s.ref("R"), "10k", FP["r0603"], "OV2_TRIP"), ("w", 2.54), ("hl", "OV2_TRIP", "input")])
    s.hang(m["g3"], "OV_G", [("s", "R", s.ref("R"), "100k", FP["r0603"], "GND"), ("g", "GND")], side="L")
    # right side
    Rr = lambda nm, items: s.lane(P(nm), 1, nets[nm], items)
    _, m = Rr("REGN", [("w", 5.08), ("m", "b"), ("w", 20.32), ("m", "a"), ("w", 2.54), ("s", "C", s.ref("C"), "4u7", FP["c0805"], "GND"), ("w", 2.54), ("g", "GND")])
    (x1, y1), _ = Rr("DRV_SUP", [("w", 5.08)]); s.W((x1, y1), m["b"])
    s.lane((x1, y1), 1, "REGN", [("w", 2.54), ("s", "C", s.ref("C"), "4u7", FP["c0805"], "GND"), ("w", 2.54), ("g", "GND")])
    xA, y0 = m["a"]; y2 = P("TS")[1]
    s.C("R_V", s.ref("R"), "5k23", xA, y1, {"1": "REGN", "2": "TS"}, FP["r0603"])
    s.W((xA, y0), (xA, y1 - 3.81)); s.W((xA, y1 + 3.81), (xA, y2))
    Rr("TS", [("w", 25.4), ("w", 2.54), ("s", "R", s.ref("R"), "7k5", FP["r0603"], "GND"), ("w", 2.54), ("g", "GND")])
    Rr("FSW_SYNC", [("w", 2.54), ("s", "R", s.ref("R"), "133k", FP["r0603"], "GND"), ("w", 2.54), ("g", "GND")])
    Rr("ACOV", [("w", 2.54), ("g", "GND")])
    (xf, y7), m = Rr("FB", [("w", 7.62), ("m", "x1"), ("w", 33.02), ("m", "x2"), ("w", 40.64), ("m", "x3"), ("w", 40.64), ("m", "x4"), ("w", 40.64), ("m", "x5"), ("w", 40.64),
                            ("s", "R", s.ref("R"), "249k", FP["r0603"], "VPK"), ("w", 5.08)])
    y8 = P("FBG")[1]; x1 = m["x1"][0]
    s.C("R_V", s.ref("R"), "34k8", x1, (y7 + y8) / 2, {"1": "FB", "2": "FBG"}, FP["r0603"])
    s.W((x1, y7), (x1, (y7 + y8) / 2 - 3.81)); s.W((x1, (y7 + y8) / 2 + 3.81), (x1, y8)); s.W(P("FBG"), (x1, y8))
    for i, (k, val) in enumerate((("x2", "90k9"), ("x3", "45k3"), ("x4", "30k1"), ("x5", "22k6"))):
        x = m[k][0]; leg = "FBLEG%d" % i
        s.hang((x, y7), "FB", [("s", "R", s.ref("R"), val, FP["r0603"], leg)])
        s.C("NFET_V_GR", s.ref("Q"), "2N7002", x, y7 + 12.7, {"3": leg, "2": "GND", "1": "CELL_SEL%d" % i}, FP["sot23"])
        s.PW("GND", x, y7 + 17.78)
        s.lane((x + 5.08, y7 + 12.7), 1, "CELL_SEL%d" % i, [("w", 2.54), ("hl", "CELL_SEL%d" % i, "input")])
    xV = xf + 10.16
    s.W(pr, (xV, PY)); s.W((xf, y7), (xf, PY)); s.HL("VPK", "passive", xV, PY, 0)
    bb.gnd_bottom(s, "U701", ["PGND", "PGND2", "PAD"])
    s.T("NOTES\n"
        "1. BusBar's charger with 100 V parts on the pack side. Pin numbers from the BQ25756 pin table (SLUSEN5). Pins 32 and 33 are both VAC.\n"
        "2. Charge voltage = 1.536 V x (1 + 249k x G). CELL_SEL0..3 add 1, 2, 3 and 4 cells to the 3S base. All four on = 13S, so no combination\n"
        "   can ask for more than 13S. Fine trim is the VFB_REG register: 1530 to 1545 mV is needed, and it covers 1504 to 1566 mV.\n"
        "3. CHG_EN high enables charging. CE is pulled high (off) by default. OV2_TRIP from the BQ77216 forces CE high through Q706\n"
        "   whatever the controller does.\n"
        "4. Input power comes from VEXT: the USB-C charge port (28 V contract) or the bench supply jack (12 to 28 V). Hardware undervoltage lockout: 1.1 V x (1M + 130k) / 130k = 9.6 V.\n"
        "   Firmware checks the 28 V contract before it closes the USB-C switch. The output is the pack side of Q1907 (VPK), so all charging current passes the pack FETs.\n"
        "5. ICHG and ILIM_HIZ grounded: limits are set over I2C. The TS divider holds TS in the normal window; the pack thermistor is on the BQ76952.\n"
        "6. D701 with F701 is the overvoltage crowbar on the charger input.\n"
        "7. CHECK: inductor ripple when boosting 28 V to 54.6 V, capacitance left on the pack side at 54.6 V (the BQ25756 asks for 160 uF),\n"
        "   gate resistors, sense filter capacitors.", 30.48, 330.2)
    return s

def usb_in():
    s = Sheet("usb_in", "BattHub core - Charge port", base=200)
    uy = SY["USB_C_16P"]; s.IC("USB_C_16P", "J201", "USB-C", 55.88, 81.28 + uy.hh0, {"VBUS": "USB_VBUS", "CC1": "CC1", "CC2": "CC2", "D+": "USB_DP_C", "D-": "USB_DM_C", "GND": "GND", "SHIELD": "GND"})
    Pu = lambda nm: s.P("J201", nm)
    xp, y0 = Pu("VBUS")
    ly = SY["USBLC6-2SC6"]; xL6 = xp + 43.18 + ly.hw
    s.IC("USBLC6-2SC6", "U201", "USBLC6-2SC6", xL6, (Pu("D+")[1] + Pu("D-")[1]) / 2, {"IO1": "USB_DP_C", "IO2": "USB_DM_C", "IO1_": "USB_DP", "IO2_": "USB_DM", "VBUS": "NC", "GND": "GND"}, FP["sot236"])
    Pl = lambda nm: s.P("U201", nm)
    s.W(Pu("D+"), Pl("IO1")); s.W(Pu("D-"), Pl("IO2"))
    s.lane(Pl("IO1_"), 1, "USB_DP", [("w", 5.08), ("hl", "USB_DP", "bidirectional")]); s.lane(Pl("IO2_"), 1, "USB_DM", [("w", 5.08), ("hl", "USB_DM", "bidirectional")])
    bb.gnd_bottom(s, "J201", ["GND", "SHIELD"]); bb.gnd_bottom(s, "U201", ["GND"])
    hy = SY["HUSB238A"]
    hn = {"CC1": "CC1", "CC2": "CC2", "EN_N": "GND", "DEBUG_N": "PD_DBG", "EN_HVDCP": "PD_HV", "ADDR": "PD_ADDR", "GATE": "PD_GATE", "SDA": "SDA2", "SCL": "SCL2", "INT_N": "PD_INT",
          "FLGIN": "GND", "FAULT": "NC", "D+": "NC", "D-": "NC", "VBUS": "USB_VBUS", "VDD": "+3V3P", "GND": "GND"}
    s.IC("HUSB238A", "U202", "HUSB238A", xp + 101.6 + 2.54 + hy.hw, Pu("CC1")[1] + hy.hh0, hn)
    Ph = lambda nm: s.P("U202", nm)
    s.W(Pu("CC1"), Ph("CC1")); s.W(Pu("CC2"), Ph("CC2"))
    s.lane(Ph("EN_N"), -1, "GND", [("w", 2.54), ("g", "GND")])
    for nm in ("DEBUG_N", "EN_HVDCP", "ADDR"): s.lane(Ph(nm), -1, hn[nm], [("w", 2.54), ("s", "R", s.ref("R"), "910k", FP["r0603"], "GND"), ("w", 2.54), ("g", "GND")])
    s.lane(Ph("SDA"), 1, "SDA2", [("w", 5.08), ("hl", "SDA2", "bidirectional")]); s.lane(Ph("SCL"), 1, "SCL2", [("w", 5.08), ("hl", "SCL2", "input")])
    s.lane(Ph("INT_N"), 1, "PD_INT", [("w", 5.08), ("hl", "PD_INT", "output")]); s.lane(Ph("FLGIN"), 1, "GND", [("w", 2.54), ("g", "GND")])
    xvb, yth = Ph("VBUS"); s.W((xvb, yth), (xvb, y0))
    _, m = s.lane((xp, y0), 1, "USB_VBUS", [("w", xvb - xp), ("w", 10.16)])
    xn = xvb + 15.24; s.C("PFET_H_DS_GT", s.ref("Q"), "AOD409", xn, y0, {"3": "USB_VBUS", "2": "USB_MID", "1": "PD_PG"}); LOCAL.add("PD_PG")
    s.W((xn, y0 - 5.08), (xn, y0 - 27.94)); s.lane((xn, y0 - 27.94), 1, "PD_PG", [("w", 5.08), loc("PD_PG")])
    _, m = s.lane((xn + 5.08, y0), 1, "USB_MID", [("w", 7.62), ("m", "gs"), ("w", 10.16)]); gx = m["gs"][0]; xq = gx + 15.24
    s.C("PFET_H_SD_GT", s.ref("Q"), "AOD409", xq, y0, {"2": "USB_MID", "3": "VEXT", "1": "PD_PG"})
    s.W((gx, y0), (gx, y0 - 10.16), (gx + 3.81, y0 - 10.16)); s.C("R_H", s.ref("R"), "100k", gx + 7.62, y0 - 10.16, {"1": "USB_MID", "2": "PD_PG"}, FP["r0603"])
    s.W((gx + 11.43, y0 - 10.16), (xq, y0 - 10.16))
    s.W((gx, y0 - 10.16), (gx, y0 - 20.32), (gx + 3.81, y0 - 20.32)); s.C("D_H_KA", s.ref("D"), "10V", gx + 7.62, y0 - 20.32, {"1": "USB_MID", "2": "PD_PG"}, FP["sod123"])
    s.W((gx + 11.43, y0 - 20.32), (xq, y0 - 20.32)); s.W((xq, y0 - 5.08), (xq, y0 - 20.32))
    s.W((xq, y0 - 20.32), (xq, y0 - 27.94)); s.lane((xq, y0 - 27.94), 1, "PD_PG", [("w", 5.08), loc("PD_PG")])
    s.lane((xq + 5.08, y0), 1, "VEXT", [("w", 5.08), ("hl", "VEXT", "output")])
    (xk, _), _ = s.lane((xq, y0 - 20.32), 1, "PD_PG", [("w", 5.08), ("s", "R", s.ref("R"), "100k", FP["r0603"], "PD_SW"), ("w", 27.94)])
    s.C("NFET_V_GR", s.ref("Q"), "2N7002", xk, y0 - 15.24, {"3": "PD_SW", "2": "PD_GATE", "1": "USB_CHG_EN"}, FP["sot23"])
    s.W((xk, y0 - 10.16), (xk, Ph("GATE")[1]), Ph("GATE"))
    _, m = s.lane((xk + 5.08, y0 - 15.24), 1, "USB_CHG_EN", [("w", 2.54), ("m", "p"), ("w", 12.7), ("hl", "USB_CHG_EN", "input")])
    s.hang(m["p"], "USB_CHG_EN", [("s", "R", s.ref("R"), "100k", FP["r0603"], "GND"), ("g", "GND")])
    xv, _ = Ph("VDD"); s.W((xv, yth), (xv, yth - 10.16)); s.PW("+3V3P", xv, yth - 10.16)
    s.lane((xv, yth - 7.62), 1, "+3V3P", [("w", 5.08), ("s", "C", s.ref("C"), "1u", FP["c0603"], "GND"), ("w", 2.54), ("g", "GND")])
    bb.gnd_bottom(s, "U202", ["GND"])
    # charger detection: works with the PD chip off
    s.W((xp + 7.62, y0), (xp + 7.62, y0 - 20.32))
    _, m = s.lane((xp + 7.62, y0 - 20.32), 1, "USB_VBUS", [("w", 5.08), ("s", "R", s.ref("R"), "100k", FP["r0603"], "CHG_DET"), ("w", 5.08), ("m", "a"), ("w", 12.7), ("m", "b"), ("w", 7.62), ("hl", "CHG_DET", "output")])
    s.W((xp + 7.62, y0 - 20.32), (xp + 7.62, y0 - 30.48)); s.lane((xp + 7.62, y0 - 30.48), 1, "USB_VBUS", [("w", 5.08), ("hl", "USB_VBUS", "output")])
    s.hang(m["a"], "CHG_DET", [("s", "R", s.ref("R"), "220k", FP["r0603"], "GND"), ("g", "GND")])
    s.hang(m["b"], "CHG_DET", [("s", "Z", s.ref("D"), "3V3", FP["sod123"], "GND"), ("g", "GND")])
    s.T("NOTES\n"
        "1. Charge port only: it never supplies power. Same HUSB238A circuit as BusBar, 28 V 5 A contract, I2C address 0x42.\n"
        "2. CHG_DET wakes the controller as soon as any charger is plugged in. The controller then turns on +3V3P, which powers U202.\n"
        "   U202 would draw 30 to 45 uA if it stayed powered in standby.\n"
        "3. The power switch passes VBUS to the charger only when U202's GATE and USB_CHG_EN agree. Off by default and at 5 V.\n"
        "4. D+ and D- go to the controller for firmware updates and settings.\n"
        "5. Two FETs back to back: a bench supply on VEXT cannot reach the USB-C connector.\n"
        "6. CHECK: U202 may start from VBUS before +3V3P is on. That is harmless as long as USB_CHG_EN is low.", 30.48, 210.0)
    return s

# Pluggable screw terminals, Cixi Kefa KF2EDG series: R lies flat, V stands up. 2.54 mm: 4 A, 28-20 AWG. 3.5 mm: 8 A, 28-16 AWG. 5.08 mm: 15 A (IEC; 10 A by UL), 24-12 AWG.
def TB(n, pitch, k="R"): return "BattHub:KF2EDG%s-%s-%dP" % (k, pitch, n)
def loc(nm): LOCAL.add(nm); return ("hl", nm, "passive")

bb.UPSYM += ("+3V3P",)
_b = SY["+3V3D"]; add(Sym("+3V3P", "#PWR", _b.gfx, [("1", "+3V3P", 0, 0, 90, 0, "power_in", True)], _b.bbox, power=True))
# LM70880, RRX 29-pin VQFN. Pin numbers from the datasheet pin table (SNVSCD3).
mkic("LM70880", left=[(["1", "2", "3", "27", "28", "29"], "VIN"), None, ("9", "EN"), ("8", "PFM"), ("13", "CONFIG"), ("14", "RT"), ("15", "EXTCOMP"), ("18", "VDDA"), ("19", "VCC")],
     right=[("4", "CBOOT"), ("5", "SW4"), (["20", "21", "22"], "SW"), ("11", "ISNS+"), ("12", "VOUT"), ("6", "BIAS"), ("16", "FB"), ("7", "PG"), ("10", "NC", "nc")],
     bottom=[("17", "AGND"), (["23", "24", "25", "26", "30"], "PGND")])
mkic("TLV3201", left=[("3", "IN+"), ("4", "IN-")], right=[("1", "OUT")], top=[("5", "VCC")], bottom=[("2", "GND")], minhw=10.16)
# TCPP02-M18, QFN-18L. Pin numbers from the datasheet pin table (DS13787). Pad 19 is the exposed pad.
mkic("TCPP02-M18", left=[("3", "VCC"), ("1", "EN"), ("2", "CC1"), ("4", "CC2"), ("16", "SDA"), ("17", "SCL"), ("15", "I2C_ADD"), ("18", "FLGn"), ("5", "IANA")],
     right=[("6", "GATE"), ("7", "SRC"), ("9", "ISENSE"), ("8", "VBUSC"), None, ("13", "CC1C"), ("11", "CC2C"), ("12", "CBIAS")], bottom=[(["10", "14", "19"], "GND")])
FP.update(r1206="Resistor_SMD:R_1206_3216Metric", lqfp64="Package_QFP:LQFP-64_10x10mm_P0.5mm", tbd="")

# --------------------------------------------------------------------------- robot power: motor feed, 5 V, fan, lidar, Bone
mkic("TPS2553F", left=[("1", "IN"), ("3", "EN"), ("5", "ILIM")], right=[("6", "OUT"), None, ("4", "FAULT")], bottom=[("2", "GND")])
# TPS48111-Q1, DGX 19-pin VSSOP (no pin 16). Pin numbers from the datasheet pin table (SLUSEE5).
mkic("TPS48111", left=[("20", "VS"), ("18", "CS+"), ("17", "CS-"), ("19", "ISCP"), ("1", "EN/UVLO"), ("3", "INP"), ("2", "INP_G"), ("10", "DIODE")],
     right=[("15", "PU"), ("14", "PD"), ("12", "BST"), ("13", "SRC"), ("11", "G"), ("5", "FLT_I"), ("4", "FLT_T"), ("9", "TMR"), ("8", "IWRN"), ("7", "IMON")], bottom=[("6", "GND")])

mkic("UCC27517", left=[("3", "IN+"), ("4", "IN-")], right=[("5", "OUT")], top=[("1", "VDD")], bottom=[("2", "GND")], minhw=10.16)
mkic("CONN3T", prefix="J", lp=2.54, left=[("1", "1"), ("2", "2"), ("3", "3")], minhw=17.78)
def brake_chopper(s, out, lo):                             # brake resistor, its FET and driver, on the output side of Q801, so U801 also protects the resistor and its connector
    LOCAL.update(("BR_D", "BR_G", out)); res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2); cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]; yb, xb = 121.92, 436.88
    (xj, _), m = s.lane((xb, yb), 1, out, [("w", 30.48), ("m", "d"), ("w", 43.18)]); s.lane((xb, yb), -1, out, [("w", 5.08), loc(out)])
    jy = SY["CONN3T"]; s.IC("CONN3T", "J802", "BRAKE RESISTOR", xj + 2.54 + jy.hw, yb + jy.hh0, {"1": out, "2": "NC", "3": "BR_D"}, TB(3, "5.08")); assert s.P("J802", "1") == (xj, yb), s.P("J802", "1"); yj = s.P("J802", "3")[1]
    xd, yd = s.hang(m["d"], out, [("w", 5.08), ("s", "DR", s.ref("D"), "SK510C", FP["smc"], "BR_D"), ("w", 5.08)])
    s.W((xj, yj), (xj - 5.08, yj), (xj - 5.08, yd), (xd, yd)); xq = xd
    s.C("NFET_V_GL", s.ref("Q"), "BSC0805LS", xq, yd + 15.24, {"3": "BR_D", "2": "GND", "1": "BR_G"}); s.W((xq, yd), (xq, yd + 10.16)); s.PW("GND", xq, yd + 20.32)
    xv, yv = s.hang((xj - 5.08, yd), "BR_D", [("w", 5.08), res("100k", "BR_SNS")]); s.lane((xv, yv), 1, "BR_SNS", [("w", 15.24), ("hl", "BR_SNS", "output")]); s.hang((xv, yv), "BR_SNS", [res(lo, "GND"), ("g", "GND")])
    yg = yd + 15.24; _, m = s.lane((xq - 5.08, yg), -1, "BR_G", [("w", 15.24), ("m", "r"), ("w", 7.62), loc("BR_G")]); s.hang(m["r"], "BR_G", [res("10k", "GND"), ("g", "GND")])
    y = SY["UCC27517"]; s.IC("UCC27517", "U803", "UCC27517", 487.68, 210.82 + y.hh0, {"VDD": "+5V", "IN+": "BR_IN", "IN-": "GND", "OUT": "BR_DR", "GND": "GND"}, "Package_TO_SOT_SMD:SOT-23-5")
    B = lambda nm: s.P("U803", nm)
    _, m = s.lane(B("IN+"), -1, "BR_IN", [("w", 5.08), res("1k", "BR_T"), ("w", 7.62), ("m", "z"), ("w", 17.78), ("m", "r"), ("w", 10.16), cap("4u7", "BRAKE", "c0805"), ("w", 5.08), loc("BRAKE") if "BRAKE" in LOCAL else ("hl", "BRAKE", "input")])
    s.hang(m["z"], "BR_T", [("s", "DR", s.ref("D"), "BAT54", FP["sod123"], "GND"), ("g", "GND")]); s.hang(m["r"], "BR_T", [res("1M", "GND"), ("g", "GND")])
    s.lane(B("IN-"), -1, "GND", G); s.lane(B("OUT"), 1, "BR_DR", [("w", 2.54), res("4R7", "BR_G"), ("w", 5.08), loc("BR_G")]); bb.gnd_bottom(s, "U803", ["GND"])
    xc, yc = B("VDD"); s.W((xc, yc), (xc, yc - 5.08)); _, m = s.lane((xc, yc - 5.08), 1, "+5V", [("w", 15.24), ("m", "k"), ("w", 12.7), ("u", "+5V")]); s.hang(m["k"], "+5V", [cap("1u", "GND"), ("g", "GND")], up=True)

def motor():
    s = Sheet("motor", "BattHub motor module - Motor output switch, brake resistor and voltage ceiling", base=800, paper=("A2", 594, 420))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    LOCAL.update(("MSNS", "MOT_G", "MOT_PG", "MOT_OUT"))
    # power path: shunt, FET, output
    PY, xq = 50.8, 254.0
    (x1, _), m = s.lane((152.4, PY), 1, "VMOT", [("w", 10.16), res("1m 3W", "MSNS", "r2512"), ("w", 12.7), ("m", "p"), ("w", 20.32), ("m", "l"), ("w", xq - 5.08 - 152.4 - 50.8)])
    s.HL("VMOT", "input", 152.4, PY, 180)
    s.W(m["l"], (m["l"][0], PY - 7.62)); s.HL("MSNS", "passive", m["l"][0], PY - 7.62, 90)
    s.C("NFET_H_DS", s.ref("Q"), "BSC040N10NS5", xq, PY, {"3": "MSNS", "2": "MOT_OUT", "1": "MOT_G"})
    s.W((xq, PY + 5.08), (xq, PY + 10.16)); s.lane((xq, PY + 10.16), -1, "MOT_G", [("w", 10.16), loc("MOT_G")])
    (xe, _), m2 = s.lane((xq + 5.08, PY), 1, "MOT_OUT", [("w", 12.7), ("m", "l"), ("w", 12.7), ("m", "p"), ("w", 15.24), ("m", "tvs"), ("w", 25.4), ("m", "v"), ("w", 53.34)])
    s.W(m2["l"], (m2["l"][0], PY - 7.62)); s.HL("MOT_OUT", "passive", m2["l"][0], PY - 7.62, 90)
    s.hang(m2["tvs"], "MOT_OUT", [("s", "DR", s.ref("D"), "SMDJ33A", FP["smc"], "GND"), ("g", "GND")])
    xm, ym = s.hang(m2["v"], "MOT_OUT", [res("100k", "M_VMON")]); s.lane((xm, ym), 1, "M_VMON", [("w", 15.24), ("hl", "M_VMON", "output")]); s.hang((xm, ym), "M_VMON", [res("10k", "GND"), ("g", "GND")])
    s.C("CONN2", "J801", "MOTORS", xe + 5.08, PY, {"1": "MOT_OUT", "2": "GND"}, TB(2, "5.08"))
    s.W((xe, PY + 2.54), (xe - 2.54, PY + 2.54), (xe - 2.54, PY + 5.08)); s.PW("GND", xe - 2.54, PY + 5.08)
    # precharge path
    yp = PY + 33.02; s.W(m["p"], (m["p"][0], yp))
    s.lane((m["p"][0], yp), 1, "MSNS", [("w", 5.08), res("22R 3W", "PRE_1", "r2512"), ("w", 12.7), res("22R 3W", "PRE_2", "r2512"), ("w", xq - 5.08 - m["p"][0] - 33.02)])
    s.C("NFET_H_DS", s.ref("Q"), "BSC0805LS", xq, yp, {"3": "PRE_2", "2": "MOT_OUT", "1": "MOT_PG"})
    s.W((xq, yp + 5.08), (xq, yp + 10.16)); s.lane((xq, yp + 10.16), -1, "MOT_PG", [("w", 10.16), loc("MOT_PG")])
    s.W((xq + 5.08, yp), (m2["p"][0], yp), m2["p"])
    # driver
    U, y = "U801", SY["TPS48111"]; y0 = 121.92
    s.IC("TPS48111", U, "TPS48111L", 215.9, y0 + y.hh0, {"VS": "MVS", "CS+": "MCSP", "CS-": "MSNS", "ISCP": "MISCP", "EN/UVLO": "MOT_EN", "INP": "M_ON", "INP_G": "MPG_IN", "DIODE": "GND",
         "PU": "MPU", "PD": "MOT_G", "BST": "MBST", "SRC": "MOT_OUT", "G": "MOT_PG", "FLT_I": "M_FAULT", "FLT_T": "M_FAULT", "TMR": "MTMR", "IWRN": "MIW", "IMON": "M_IM", "GND": "GND"}, "BattHub:VSSOP-19_DGX")
    L = lambda nm, net, items: s.lane(s.P(U, nm), -1, net, items)
    R = lambda nm, net, items: s.lane(s.P(U, nm), 1, net, items)
    _, m = L("VS", "MVS", [("w", 20.32), ("m", "c"), ("w", 7.62), res("10R", "VMOT"), ("w", 5.08), ("hl", "VMOT", "input")]); s.hang(m["c"], "MVS", [cap("1u 100V", "GND", "c0805"), ("g", "GND")], up=True)
    L("CS+", "MCSP", [("w", 2.54), res("100R", "VMOT"), ("w", 5.08), ("hl", "VMOT", "input")]); L("CS-", "MSNS", [("w", 5.08), loc("MSNS")])
    L("ISCP", "MISCP", [("w", 2.54), res("3k4", "MSNS"), ("w", 5.08), loc("MSNS")])
    _, m = L("EN/UVLO", "MOT_EN", [("w", 78.74), ("m", "r"), ("w", 7.62), ("hl", "MOT_EN", "output")]); s.hang(m["r"], "MOT_EN", [res("100k", "GND"), ("g", "GND")])
    _, m = L("INP", "M_ON", [("w", 58.42), ("m", "r"), ("w", 5.08), ("hl", "M_ON", "input")]); s.hang(m["r"], "M_ON", [res("100k", "GND"), ("g", "GND")])
    _, m = L("INP_G", "MPG_IN", [("w", 7.62), ("m", "z"), ("w", 12.7), ("m", "r"), ("w", 5.08), cap("4u7", "M_PRE", "c0805"), ("w", 5.08), ("hl", "M_PRE", "input")])
    s.hang(m["z"], "MPG_IN", [("s", "DR", s.ref("D"), "BAT54", FP["sod123"], "GND"), ("g", "GND")]); s.hang(m["r"], "MPG_IN", [res("100k", "GND"), ("g", "GND")])
    L("DIODE", "GND", G)
    R("PU", "MPU", [("w", 2.54), res("10R", "MOT_G"), ("w", 5.08), loc("MOT_G")]); R("PD", "MOT_G", [("w", 5.08), loc("MOT_G")])
    R("BST", "MBST", [("w", 2.54), cap("220n 25V", "MOT_OUT"), ("w", 5.08), loc("MOT_OUT")]); R("SRC", "MOT_OUT", [("w", 5.08), loc("MOT_OUT")]); R("G", "MOT_PG", [("w", 5.08), loc("MOT_PG")])
    _, m = R("FLT_I", "M_FAULT", [("w", 5.08), ("m", "j"), ("w", 10.16), ("hl", "M_FAULT", "output")]); s.W(s.P(U, "FLT_T"), (m["j"][0], s.P(U, "FLT_T")[1]), m["j"])
    _, m = R("TMR", "MTMR", [("w", 22.86), ("m", "a"), ("w", 15.24), ("m", "b")]); s.hang(m["a"], "MTMR", [cap("1u", "GND"), ("g", "GND")]); s.hang(m["b"], "MTMR", [res("100k", "GND"), ("g", "GND")])
    R("IWRN", "MIW", [("w", 2.54), res("49k9", "GND")] + G); _, m = R("IMON", "M_IM", [("w", 25.4), ("m", "r"), ("w", 12.7), res("10k", "M_IMON"), ("w", 5.08), ("m", "c"), ("w", 15.24), ("hl", "M_IMON", "output")])
    s.hang(m["r"], "M_IM", [res("11k", "GND"), ("g", "GND")]); s.hang(m["c"], "M_IMON", [cap("10n", "GND"), ("g", "GND")])
    bb.gnd_bottom(s, U, ["GND"])
    # lockout comparator, powered by the enable signal itself
    y = SY["TLV3201"]; yc0 = 254.0
    s.IC("TLV3201", "U802", "TLV3201", 254.0, yc0 + y.hh0, {"IN+": "LK_IN", "IN-": "LK_SNS", "OUT": "MOT_EN", "VCC": "M_EN", "GND": "GND"}, "Package_TO_SOT_SMD:SOT-23-5")
    Q = lambda nm: s.P("U802", nm)
    _, m = s.lane(Q("IN+"), -1, "LK_IN", [("w", 7.62), ("m", "a"), ("w", 12.7), res("10k 0.1%", "LK_REF"), ("w", 66.04), ("m", "z"), ("w", 15.24), res("10k", "M_EN"), ("w", 15.24), ("m", "p"), ("w", 12.7), ("hl", "M_EN", "input")])
    xa, ya = s.hang(m["a"], "LK_IN", [("w", 5.08), res("1M", "MOT_EN")], up=True); s.lane((xa, ya), -1, "MOT_EN", [("w", 5.08), ("hl", "MOT_EN", "output")])
    s.hang(m["z"], "LK_REF", [("s", "Z", s.ref("D"), "LM4041 1.225V", FP["sot23"], "GND"), ("g", "GND")], side="L")
    s.hang(m["p"], "M_EN", [res("10k", "GND"), ("g", "GND")], side="L")
    _, m = s.lane(Q("IN-"), -1, "LK_SNS", [("w", 7.62), ("m", "c"), ("w", 17.78), ("m", "d"), ("w", 12.7), res("1M 0.1%", "VMOT"), ("w", 5.08), ("hl", "VMOT", "input")])
    s.hang(m["c"], "LK_SNS", [cap("1n", "GND"), ("g", "GND")]); s.hang(m["d"], "LK_SNS", [res("39k2 0.1%", "GND"), ("g", "GND")])
    xc, yc = Q("VCC"); s.W((xc, yc), (xc, yc - 5.08))
    _, m = s.lane((xc, yc - 5.08), 1, "M_EN", [("w", 10.16), ("m", "k"), ("w", 17.78), ("hl", "M_EN", "input")])
    s.hang(m["k"], "M_EN", [cap("100n", "GND"), ("g", "GND")], up=True)
    s.lane(Q("OUT"), 1, "MOT_EN", [("w", 12.7), ("hl", "MOT_EN", "output")])
    bb.gnd_bottom(s, "U802", ["GND"])
    brake_chopper(s, "MOT_OUT", "10k")
    s.T("NOTES\n"
        "1. Output switch for the adjustable motor supply (motor_supply sheet). VMOT is that supply's output, 3.6 to 30 V. Nothing on this sheet touches the pack directly.\n"
        "2. Short circuit: U801 opens Q801 in about 1.2 us once R801 carries more than 60 A (set by the 3k4 on ISCP). No firmware is involved.\n"
        "   Overload: above about 24 A for about 15 ms. Both latch off (100k across the timer capacitor) until M_ON is toggled. M_FAULT goes low.\n"
        "3. Turn-on: M_SET, then M_EN starts the supply, then M_PRE charges the RoboClaw's capacitors through 44 ohm, then M_ON closes Q801. Firmware checks\n"
        "   M_VMON against the wanted voltage before M_ON. The 4u7 on M_PRE ends the precharge after about 0.6 s by itself, so a short cannot cook the 22R resistors.\n"
        "4. Ceiling, no firmware: above 33.0 V on VMOT, U802 stops the supply and opens Q801. It releases at 32.1 V. Calculated spread is about 0.4 V.\n"
        "   The RoboClaw's limit is 34 V. U802 is powered by M_EN itself: without M_EN the supply and the output are off.\n"
        "5. Brake: BRAKE goes high when the motors push VMOT about 5 % above the set voltage, and Q803 puts the resistor across the output. With Q801 open the\n"
        "   braking current still reaches VMOT through Q801's body diode, so the comparator keeps working. It never reaches the pack.\n"
        "6. Brake resistor: 2.2 ohm, 50 W, wirewound, aluminium housed, bolted to the chassis. 6 A / 72 W at 12.6 V, 14 A / 450 W at 31.5 V, in short pulses.\n"
        "   The 4u7 at U803 ends any single pulse after about 0.8 s, so a stuck comparator cannot cook it.\n"
        "7. BR_SNS with the brake off: near the output voltage = resistor present; near zero = resistor missing, wire broken, Q803 shorted, or the wire on J802\n"
        "   pin 2 shorted to ground. Firmware opens Q801 when it stays near zero while M_VMON is not above the set voltage. Before the motors may run, firmware dips M_SET\n"
        "   for a moment, which fires the brake, and checks the current on M_IMON. A shorted resistor trips U801 at that test pulse.\n"
        "8. If the resistor breaks while the motors are braking, the board cannot absorb the energy. The RoboClaw's own maximum battery setting is the second line:\n"
        "   set it to 15 V for a 12 V output, 33 V for a 30 V output. D801 clips spikes only.\n"
        "9. M_IMON: 0.1 V per amp. Firmware holds the average at 200 W and 15 A from the pack, and lowers M_SET or opens Q801 beyond that.\n"
        "10. CHECK: Kelvin connections to R801, pulse rating of the 22R resistors, the RoboClaw's input capacitance, footprint of U801 (19 pins, no pin 16),\n"
        "   L and A suffixes of the TPS48111, copper for 20 A, the resistor's pulse rating, U803 off when the 5 V supply is off.", 30.48, 320.04)
    return s

# LM51770, DCP 38-pin HTSSOP. Pin numbers from the datasheet pin table. Top pins in the slot order the power stage expects.
mkic("LM51770", top=[("3", "VIN"), None, ("37", "CSA"), None, ("38", "CSB"), ("34", "HO1"), ("35", "HB1"), ("36", "SW1"), None, ("32", "LO1"), None, ("29", "LO2"), None,
                     ("25", "SW2"), ("26", "HB2"), ("27", "HO2"), None, None, ("20", "VOUT")],
     left=[("4", "EN/UVLO"), ("10", "DTRK"), ("12", "MODE"), ("7", "nFLT"), ("8", "HO1_LL", "nc"), ("9", "HO2_LL", "nc"), ("2", "NC2", "nc"), ("5", "NC5", "nc"), ("21", "NC21", "nc"), ("24", "NC24", "nc"), ("28", "NC28", "nc"), ("33", "NC33", "nc")],
     right=[("31", "VCC"), ("11", "SYNC"), ("6", "IMONOUT"), ("19", "FB"), None, ("1", "BIAS"), ("23", "ISNSP"), ("22", "ISNSN"), ("15", "RT"), ("14", "SLOPE"), ("13", "CFG"), ("16", "SS"), ("18", "COMP")],
     bottom=[("17", "AGND"), ("30", "PGND"), ("39", "PAD")], lp=7.62)
mkic("SJ_OPEN", prefix="JP", top=[("1", "A")], bottom=[("2", "B")])
def _stage_nosense():                                      # the shared power stage without its output sense resistor
    src = inspect.getsource(bb.stage).replace("def stage(", "def stage_ns(")
    for old, new in ((', X("ISP"), X("ISN")\n', ', X("ISP"), X("ISP") + 15.24\n'),
                     ('    s.C("R_H", s.ref("R"), v["rout"], xP + 7.62, PY, {"1": "PMID", "2": "POUT"}, FP["r2512"])\n', '    W((xP + 3.81, PY), (xP + 11.43, PY))\n'),
                     ('("SW1", "SW2", "ISP", "ISN")', '("SW1", "SW2", "ISP")')):
        assert old in src, old; src = src.replace(old, new)
    exec(src, bb.__dict__); return bb.stage_ns
stage_ns = _stage_nosense()

def motor_supply():
    s = Sheet("motor_supply", "BattHub motor module - Adjustable motor supply, 3.6 to 30 V", base=1100, paper=("A2", 594, 420))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    PY, yt, U = 45.72, 91.44, "U1101"; y = SY["LM51770"]
    nn = {"VIN": "VBUS", "CSA": "SW1", "CSB": "SWL", "HO1": "HO1", "HB1": "HB1", "SW1": "SW1", "LO1": "LO1", "LO2": "LO2", "SW2": "SW2", "HB2": "HB2", "HO2": "HO2", "VOUT": "VMOT",
          "EN/UVLO": "MOT_EN", "DTRK": "DTRK", "MODE": "GND", "nFLT": "NC", "VCC": "MVCC", "SYNC": "MVCC", "IMONOUT": "MVCC", "FB": "MFB", "BIAS": "GND", "ISNSP": "GND", "ISNSN": "GND",
          "RT": "RT", "SLOPE": "SLOPE", "CFG": "CFG", "SS": "SS", "COMP": "COMP", "AGND": "GND", "PGND": "GND", "PAD": "GND"}
    s.IC("LM51770", U, "LM51770", 187.96, yt + 2.54 + y.ht, nn, "BattHub:HTSSOP-38_DCP")
    c0 = len(s.comps)
    pl, pr = stage_ns(s, U, dict(VIN="VIN", CSA="CSA", CSB="CSB", HO1="HO1", HB1="HB1", SW1="SW1", LO1="LO1", LO2="LO2", SW2="SW2", HB2="HB2", HO2="HO2", ISP="VOUT"),
                      yt, PY, dict(rcs="1.5m 3W", rout="", fet="BSC0805LS", l="6u8 26A", cin=["4u7 100V"] * 4 + ["47u 100V"], cmid=["4u7 100V"] * 3, cout=["4u7 100V"] * 3 + ["100u 63V"] * 2, ind_sense=True))
    for c in s.comps[c0:]:
        c["nets"] = {k: dict(PIN="VBUS", POUT="VMOT", PMID="VMOT").get(v, v) for k, v in c["nets"].items()}
        if c["value"] == "6u8 26A": c["fp"] = "Inductor_SMD:L_Coilcraft_XAL1510-682"
    s.lane(pl, -1, "VBUS", [("w", 2.54), ("hl", "VBUS", "input")]); s.lane(pr, 1, "VMOT", [("w", 7.62), ("hl", "VMOT", "output")])
    L = lambda nm, net, items: s.lane(s.P(U, nm), -1, net, items)
    Rr = lambda nm, net, items: s.lane(s.P(U, nm), 1, net, items)
    L("EN/UVLO", "MOT_EN", [("w", 5.08), ("hl", "MOT_EN", "input")]); L("DTRK", "DTRK", [("w", 2.54), res("1k", "M_SET"), ("w", 5.08), ("hl", "M_SET", "input")]); L("MODE", "GND", G)
    _, m = Rr("VCC", "MVCC", [("w", 5.08), ("m", "a"), ("w", 2.54), cap("22u", "GND", "c0805")] + G); xa, ya = m["a"]
    for nm in ("SYNC", "IMONOUT"): s.W(s.P(U, nm), (xa, s.P(U, nm)[1]))
    s.W((xa, ya), (xa, s.P(U, "SYNC")[1]), (xa, s.P(U, "IMONOUT")[1]))
    for nm in ("BIAS", "ISNSP", "ISNSN"): Rr(nm, "GND", G)
    for nm, net, v in (("RT", "RT", "121k"), ("SLOPE", "SLOPE", "226k"), ("CFG", "CFG", "1k15")): Rr(nm, net, [("w", 10.16), res(v, "GND")] + G)
    Rr("SS", "SS", [("w", 33.02), cap("100n", "GND")] + G)
    _, m = Rr("COMP", "COMP", [("w", 2.54), ("m", "c"), ("w", 2.54), res("3k9", "CMP1"), cap("68n", "GND")] + G)
    xc, yc = m["c"]; s.W((xc, yc), (xc, yc + 11.43)); s.lane((xc, yc + 11.43), 1, "COMP", [("w", 5.08), cap("1n", "GND")] + G)
    # feedback divider: solder jumpers set the ceiling
    _, m = Rr("FB", "MFB", [("w", 33.02), ("m", "r"), ("w", 20.32), ("m", "j1"), ("w", 25.4), ("m", "j2"), ("w", 25.4), ("m", "s"), ("w", 12.7), res("110k 0.1%", "VMOT"), ("w", 7.62), ("hl", "VMOT", "output")])
    s.hang(m["r"], "MFB", [res("10k 0.1%", "GND"), ("g", "GND")])
    for k, ref, val, title in (("j1", "JP1101", "18k2 0.1%", "+6 V"), ("j2", "JP1102", "9k09 0.1%", "+12 V")):
        leg = "FBJ" + ref[-1]; xj, yj = s.hang(m[k], "MFB", [res(val, leg), ("w", 2.54)]); y = SY["SJ_OPEN"]
        s.IC("SJ_OPEN", ref, title, xj, yj + 2.54 + y.ht, {"A": leg, "B": "GND"}, "Jumper:SolderJumper-2_P1.3mm_Open_TrianglePad1.0x1.5mm"); bb.gnd_bottom(s, ref, ["B"])
    # brake comparator: same feedback node, reference from the same PWM
    LOCAL.add("MFB"); xs, ys = m["s"]; s.W((xs, ys), (xs, ys + 10.16)); s.lane((xs, ys + 10.16), 1, "MFB", [("w", 7.62), loc("MFB")])
    y = SY["TLV3201"]; s.IC("TLV3201", "U1102", "TLV3201", 464.82, 220.98 + y.hh0, {"IN+": "BRK_P", "IN-": "BRK_REF", "OUT": "BRAKE", "VCC": "+3V3A", "GND": "GND"}, "Package_TO_SOT_SMD:SOT-23-5")
    Q = lambda nm: s.P("U1102", nm)
    _, m = s.lane(Q("IN+"), -1, "BRK_P", [("w", 7.62), ("m", "h"), ("w", 12.7), res("10k", "MFB"), ("w", 5.08), loc("MFB")])
    xh, yh = s.hang(m["h"], "BRK_P", [("w", 5.08), res("4M7", "BRAKE")], up=True); s.lane((xh, yh), -1, "BRAKE", [("w", 5.08), ("hl", "BRAKE", "output")])
    _, m = s.lane(Q("IN-"), -1, "BRK_REF", [("w", 7.62), ("m", "c"), ("w", 17.78), ("m", "d"), ("w", 12.7), res("21k5 0.1%", "M_SET"), ("w", 5.08), ("hl", "M_SET", "input")])
    s.hang(m["c"], "BRK_REF", [cap("100n", "GND"), ("g", "GND")]); s.hang(m["d"], "BRK_REF", [res("10k 0.1%", "GND"), ("g", "GND")])
    xc, yc = Q("VCC"); s.W((xc, yc), (xc, yc - 5.08)); _, m = s.lane((xc, yc - 5.08), 1, "+3V3A", [("w", 12.7), ("m", "k"), ("w", 12.7), ("u", "+3V3A")]); s.hang(m["k"], "+3V3A", [cap("100n", "GND"), ("g", "GND")], up=True)
    s.lane(Q("OUT"), 1, "BRAKE", [("w", 12.7), ("hl", "BRAKE", "output")]); bb.gnd_bottom(s, "U1102", ["GND"]); bb.gnd_bottom(s, U, ["AGND", "PGND", "PAD"])
    s.T("NOTES\n"
        "1. Four-switch buck-boost, 9 to 54.6 V in, 3.6 to 30 V out, about 200 W continuous: 15 A up to 13 V, 10 A at 20 V, 6.7 A at 30 V, and never more than 15 A from the pack.\n"
        "   On an empty 3S pack (9 V) that means about 127 W: 10.6 A at 12 V. Firmware holds these limits. Peaks to about 18 A at 12 V for motor starts.\n"
        "2. MODE low = power-save mode: the inductor current cannot go negative, so braking energy cannot flow back to the pack.\n"
        "3. The solder jumpers set the ceiling, and nothing else can raise it: both open = 12 V (default), JP1101 = 18 V, JP1102 = 24 V, both = 30 V.\n"
        "   Vout = 1.00 V x (1 + 110k / Rb). Below the ceiling, the duty of M_SET (300 kHz) scales the voltage down. M_SET steady high = the ceiling itself.\n"
        "4. 3.6 V is the floor because U801 on the motor sheet needs at least 3.5 V. The RoboClaw needs 6 V or more.\n"
        "5. Brake threshold = 1.048 x the set voltage at every setting, because U1102 watches the same feedback node and its reference comes from the same PWM:\n"
        "   12.6 V at 12 V, 31.6 V at 30 V (32.4 V worst case). Then the ceiling at 33.0 V (motor sheet), then the RoboClaw's limit at 34 V.\n"
        "6. R1101 (1.5m) limits the inductor's peak current to 28 to 38 A. CFG 1k15 = hiccup on: a lasting overload makes the supply switch off and retry.\n"
        "7. Output capacitors are rated 63 V or more because a shorted Q1101 would put the pack voltage (up to 54.6 V) on VMOT until the pack FETs open.\n"
        "8. RT1501 (module_link sheet) sits next to Q1101 and L1101: the controller on that sheet cuts the power when the supply overheats.\n"
        "9. Heat, first-order estimate at full load: 9 to 11 W on 3S to 6S, 12 W on 8S, up to 16 W on a full 13S pack. Needs copper on both sides and a heat path to the chassis.\n"
        "10. CHECK: loop compensation and SLOPE by simulation over the whole range, DTRK duty limits, start-up inrush of the extra 47u on VBUS, CFG table,\n"
        "   accuracy of +3V3A (it sets the brake reference), ripple current of the output capacitors.", 30.48, 304.8)
    return s

VOLTS = (("3V3", "23k2 0.1%"), ("5V", "16k9 0.1%"), ("9V", "40k2 0.1%"), ("12V", "30k1 0.1%"), ("18V", "60k4 0.1%"), ("24V", "59k 0.1%"))   # solder jumper, resistor up to it
def adj_supply():
    s = Sheet("adj_supply", "BattHub adjustable supply - Converter and voltage jumpers", base=1600, paper=("A2", 594, 420))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]; LOCAL.update(("ADJ_P", "AVCC", "AFB", "NSEL", "OVN", "AOK", "ADJ_OUT"))
    PY, yt, U = 45.72, 91.44, "U1601"; y = SY["LM51770"]
    nn = {"VIN": "ADJ_IN", "CSA": "SW1", "CSB": "SWL", "HO1": "HO1", "HB1": "HB1", "SW1": "SW1", "LO1": "LO1", "LO2": "LO2", "SW2": "SW2", "HB2": "HB2", "HO2": "HO2", "VOUT": "ADJ_P",
          "EN/UVLO": "AEN", "DTRK": "DTRK", "MODE": "GND", "nFLT": "NC", "VCC": "AVCC", "SYNC": "AVCC", "IMONOUT": "AILM", "FB": "AFB", "BIAS": "ADJ_P", "ISNSP": "ADJ_P", "ISNSN": "ADJ_OUT",
          "RT": "RT", "SLOPE": "SLOPE", "CFG": "CFG", "SS": "SS", "COMP": "COMP", "AGND": "GND", "PGND": "GND", "PAD": "GND"}
    s.IC("LM51770", U, "LM51770", 187.96, yt + 2.54 + y.ht, nn, "BattHub:HTSSOP-38_DCP")
    c0 = len(s.comps)
    pl, pr = stage_ns(s, U, dict(VIN="VIN", CSA="CSA", CSB="CSB", HO1="HO1", HB1="HB1", SW1="SW1", LO1="LO1", LO2="LO2", SW2="SW2", HB2="HB2", HO2="HO2", ISP="VOUT"),
                      yt, PY, dict(rcs="4m 3W", rout="", fet="BSC0805LS", l="10u 10A", cin=["4u7 100V"] * 4, cmid=["4u7 100V"] * 3, cout=["4u7 100V"] * 2 + ["220u 35V 20m"], ind_sense=True))
    for c in s.comps[c0:]:
        c["nets"] = {k: dict(PIN="ADJ_IN", POUT="ADJ_P", PMID="ADJ_P").get(v, v) for k, v in c["nets"].items()}
        if c["value"] == "10u 10A": c["fp"] = "BattHub:L_Bourns_SRP1265A"
    s.lane(pl, -1, "ADJ_IN", [("w", 2.54), ("hl", "ADJ_IN", "input")])
    # output: 5 A current-sense resistor, connector
    (xo, yo), m = s.lane(pr, 1, "ADJ_P", [("w", 10.16), ("m", "l"), ("w", 10.16), res("10m 1W", "ADJ_OUT", "r1206"), ("w", 12.7), ("m", "k"), ("w", 7.62), ("m", "c"), ("w", 17.78), ("m", "t"), ("w", 17.78), ("m", "v"), ("w", 25.4)])
    s.W(m["l"], (m["l"][0], yo - 7.62)); s.HL("ADJ_P", "passive", m["l"][0], yo - 7.62, 90); s.W(m["k"], (m["k"][0], yo - 7.62)); s.HL("ADJ_OUT", "passive", m["k"][0], yo - 7.62, 90)
    s.hang(m["c"], "ADJ_OUT", [cap("10u 50V", "GND", "c1210"), ("g", "GND")]); s.hang(m["t"], "ADJ_OUT", [("s", "DR", s.ref("D"), "SMF30A", "Diode_SMD:D_SOD-123F", "GND"), ("g", "GND")])
    xm, ym = s.hang(m["v"], "ADJ_OUT", [("w", 7.62), res("100k", "V_MON")]); s.lane((xm, ym), 1, "V_MON", [("w", 2.54), ("hl", "V_MON", "output")]); s.hang((xm, ym), "V_MON", [res("10k", "GND"), ("g", "GND")])
    s.C("CONN2", s.ref("J"), "ADJ OUT 5A", xo + 5.08, yo, {"1": "ADJ_OUT", "2": "GND"}, TB(2, "3.5")); s.W((xo, yo + 2.54), (xo - 2.54, yo + 2.54), (xo - 2.54, yo + 5.08)); s.PW("GND", xo - 2.54, yo + 5.08)
    L = lambda nm, net, items: s.lane(s.P(U, nm), -1, net, items)
    Rr = lambda nm, net, items: s.lane(s.P(U, nm), 1, net, items)
    _, m = L("EN/UVLO", "AEN", [("w", 10.16), ("m", "c"), ("w", 17.78), ("m", "d"), ("w", 12.7), res("100k", "ADJ_EN"), ("w", 10.16), ("hl", "ADJ_EN", "input")]); s.hang(m["c"], "AEN", [cap("1u", "GND"), ("g", "GND")], up=True)
    xd, yd = m["d"]; s.W((xd, yd), (xd, yd - 10.16)); s.lane((xd, yd - 10.16), -1, "AEN", [("w", 12.7), ("s", "D", s.ref("D"), "BAT54", FP["sod123"], "ADJ_EN"), ("w", 10.16), ("hl", "ADJ_EN", "input")])
    _, m = L("DTRK", "DTRK", [("w", 15.24), res("1k", "V_SET"), ("w", 10.16), ("m", "p"), ("w", 12.7), ("hl", "V_SET", "input")]); s.hang(m["p"], "V_SET", [res("10k", "GND"), ("g", "GND")]); L("MODE", "GND", G)
    _, m = Rr("VCC", "AVCC", [("w", 5.08), ("m", "a"), ("w", 2.54), cap("22u", "GND", "c0805")] + G); xa, ya = m["a"]
    s.W(s.P(U, "SYNC"), (xa, s.P(U, "SYNC")[1])); s.W((xa, ya), (xa, s.P(U, "SYNC")[1]))
    Rr("IMONOUT", "AILM", [("w", 12.7), res("4k99", "AIL1"), cap("100n", "GND")] + G)
    for nm, net in (("BIAS", "ADJ_P"), ("ISNSP", "ADJ_P"), ("ISNSN", "ADJ_OUT")): Rr(nm, net, [("w", 5.08), loc(net)])
    for nm, net, v in (("RT", "RT", "75k"), ("SLOPE", "SLOPE", "124k"), ("CFG", "CFG", "5k1")): Rr(nm, net, [("w", 10.16), res(v, "GND")] + G)
    Rr("SS", "SS", [("w", 33.02), cap("100n", "GND")] + G)
    _, m = Rr("COMP", "COMP", [("w", 2.54), ("m", "c"), ("w", 2.54), res("8k2", "CMP1"), cap("68n", "GND")] + G)
    xc, yc = m["c"]; s.W((xc, yc), (xc, yc + 11.43)); s.lane((xc, yc + 11.43), 1, "COMP", [("w", 5.08), cap("1n", "GND")] + G); bb.gnd_bottom(s, U, ["AGND", "PGND", "PAD"])
    # voltage selection: a chain of resistors above FB. A jumper joins its tap to the output and so takes out everything beyond it: the lowest one wins
    items, net = [("w", 35.56), ("m", "r"), ("w", 17.78), ("m", "d"), ("w", 15.24), ("m", "f"), ("w", 7.62)], "AFB"
    for k, (title, val) in enumerate(VOLTS): net = "NSEL" if k == 5 else "TV" + title; items += [res(val, net), ("w", 7.62), ("m", title), ("w", 17.78)]
    _, m = Rr("FB", "AFB", items + [loc("NSEL")]); s.hang(m["r"], "AFB", [res("10k 0.1%", "GND"), ("g", "GND")]); s.hang(m["d"], "AFB", [("s", "D", s.ref("D"), "1N4148WS", "Diode_SMD:D_SOD-323", "+3V3P"), ("u", "+3V3P")], up=True)
    xf, yf = m["f"]; s.W((xf, yf), (xf, yf + 30.48)); s.lane((xf, yf + 30.48), -1, "AFB", [("w", 5.08), loc("AFB")])
    y = SY["SJ_OPEN"]
    for k, (title, _) in enumerate(VOLTS):
        ref = "JP%d" % (1601 + k); net = "NSEL" if k == 5 else "TV" + title; xj, yj = m[title]; s.W((xj, yj), (xj, yj + 5.08))
        s.IC("SJ_OPEN", ref, title, xj, yj + 7.62 + y.ht, {"A": net, "B": "ADJ_P"}, "Jumper:SolderJumper-2_P1.3mm_Open_TrianglePad1.0x1.5mm"); xb, yb = s.P(ref, "B"); s.W((xb, yb), (xb, yb + 5.08)); s.lane((xb, yb + 5.08), 1, "ADJ_P", [("w", 7.62), loc("ADJ_P")])
    # cutoff without firmware: output too high, or no jumper bridged. Latches until the switch is turned off and on
    y = SY["TLV3201"]; xu, yu = 294.64, 266.7
    s.IC("TLV3201", "U1602", "TLV3201", xu, yu + y.hh0, {"IN+": "AREF", "IN-": "OVN", "OUT": "AOK", "VCC": "+3V3P", "GND": "GND"}, "Package_TO_SOT_SMD:SOT-23-5"); Q = lambda nm: s.P("U1602", nm)
    _, m = s.lane(Q("IN+"), -1, "AREF", [("w", 22.86), ("m", "z"), ("w", 7.62), res("3k3", "+3V3P"), ("w", 5.08), ("u", "+3V3P")]); xz, yz = m["z"]
    s.hang((xz, yz), "AREF", [("s", "DR", s.ref("D"), "LM4041 1.225V", FP["sot23"], "GND"), ("g", "GND")], up=True)
    _, m = s.lane(Q("IN-"), -1, "OVN", [("w", 17.78), ("m", "d"), ("w", 15.24), ("m", "e"), ("w", 7.62), res("47k", "AFB"), ("w", 5.08), loc("AFB")])
    xd, yd = s.hang(m["d"], "OVN", [("w", 5.08), ("s", "D", s.ref("D"), "1N4148WS", "Diode_SMD:D_SOD-323", "+3V3P"), ("w", 2.54)]); s.W((xd, yd), (xd - 7.62, yd), (xd - 7.62, yd - 1.27)); s.PW("+3V3P", xd - 7.62, yd - 1.27)
    xe, ye = m["e"]; s.W((xe, ye), (xe, ye + 12.7)); s.lane((xe, ye + 12.7), -1, "OVN", [("w", 5.08), loc("OVN")])
    xc, yc = Q("VCC"); s.W((xc, yc), (xc, yc - 5.08)); _, m = s.lane((xc, yc - 5.08), 1, "+3V3P", [("w", 12.7), ("m", "k"), ("w", 12.7), ("u", "+3V3P")]); s.hang(m["k"], "+3V3P", [cap("100n", "GND"), ("g", "GND")], up=True)
    s.lane(Q("OUT"), 1, "AOK", [("w", 12.7), ("hl", "AOK", "output")]); bb.gnd_bottom(s, "U1602", ["GND"]); LOCAL.discard("AOK")
    # latch: once AOK is low, Q holds OVN high from the enable signal
    xq, yq = 414.02, 271.78; s.lane((xq - 5.08, yq), -1, "ADJ_EN", [("w", 10.16), ("hl", "ADJ_EN", "input")])
    s.C("PFET_H_SD_GT", s.ref("Q"), "BSS84", xq, yq, {"2": "ADJ_EN", "3": "OVL", "1": "AOK"}, FP["sot23"]); s.W((xq, yq - 5.08), (xq, yq - 10.16)); s.lane((xq, yq - 10.16), 1, "AOK", [("w", 10.16), ("hl", "AOK", "output")])
    s.lane((xq + 5.08, yq), 1, "OVL", [("w", 5.08), res("22k", "OVN"), ("w", 5.08), loc("OVN")])
    # no jumper bridged, or a cracked one: the end of the chain does not follow the output, and this transistor trips the cutoff
    xq, yq = 505.46, 271.78; s.lane((xq - 5.08, yq), -1, "ADJ_P", [("w", 10.16), loc("ADJ_P")])
    s.C("PNP_H_EC_BT", s.ref("Q"), "BC856BW", xq, yq, {"2": "ADJ_P", "3": "NOJ", "1": "NBS"}, "Package_TO_SOT_SMD:SOT-323_SC-70"); s.W((xq, yq - 5.08), (xq, yq - 10.16)); s.lane((xq, yq - 10.16), 1, "NBS", [("w", 5.08), res("100k", "NSEL"), ("w", 5.08), loc("NSEL")])
    s.lane((xq + 5.08, yq), 1, "NOJ", [("w", 5.08), res("10k", "OVN"), ("w", 5.08), loc("OVN")])
    # controller in reset or not running: output off, because without a V_SET signal the converter would go to the bridged voltage
    s.lane((414.02, 299.72), 1, "RQ_ADJ", [("w", 12.7), ("hl", "RQ_ADJ", "output")]); s.hang((414.02, 299.72), "RQ_ADJ", [res("10k", "GND"), ("g", "GND")])
    s.T("NOTES\n"
        "1. Four-switch buck-boost, the same chip as on the motor module. 9 to 54.6 V in, 3.3 to 24 V out, 5 A at most and about 60 W: 5 A up to 12 V, 3.3 A at 18 V, 2.5 A at 24 V.\n"
        "2. Voltage: bridge ONE solder jumper, JP1601 to JP1606, for 3.3, 5, 9, 12, 18 or 24 V. Vout = 1.00 V x (1 + R / 10k), with R the chain from FB up to the first bridged tap:\n"
        "   3.32, 5.01, 9.03, 12.04, 18.08, 23.98 V. If more than one is bridged, the lowest voltage wins.\n"
        "3. Start voltage: the bridged voltage, until a lower one is saved in the controller's flash. After that it starts at the saved voltage. The bridged voltage stays the highest possible:\n"
        "   the duty of V_SET, 150 to 500 kHz, only scales it down, to 3.3 V at the lowest. Adjusting without saving lasts until the next start.\n"
        "   Without a V_SET signal the converter would go to the bridged voltage. So firmware starts V_SET first and RQ_ADJ after it, and R1625 turns the output off whenever the controller\n"
        "   resets. Firmware starts at a low duty and reads V_MON to find out which jumper is bridged. A saved voltage counts only for the jumper it was saved with.\n"
        "4. No jumper bridged: no output. The end of the chain (NSEL) does not follow the output, so Q1606 trips the cutoff as soon as the output starts to rise, below about 4 V.\n"
        "   A jumper that cracks later does the same.\n"
        "5. Cutoff, no firmware: above 1.22 x the bridged voltage (4.1, 6.1, 11, 14.8, 22, 29 V) U1602 opens the input switch on the input_switch sheet. It stays off until the switch,\n"
        "   or the main switch, is turned off and on. The converter itself stops switching at about 1.1 x.\n"
        "6. Overload: R1601 limits the inductor's peak current to 10.6 to 14.4 A, below the 15.5 A saturation of L1601. R1602 and ISNSP/ISNSN limit the average output current to 5 A.\n"
        "   CFG 5k1 = current limit and hiccup on: in a short it switches off and retries every 25 ms.\n"
        "7. The 60 W limit above 12 V is firmware: it reads V_MON and the input current and turns the output off beyond it. Hardware allows up to 5 A at 24 V until the input switch trips.\n"
        "8. An empty 3S pack (9 V) at 60 W needs about 7.2 A in, 9 A in dips to 7.5 V. The port fuse is 10 A.\n"
        "9. RT1501 sits next to L1601 and Q1601. Heat, first-order estimate: 4 to 6 W at 60 W. Needs copper on both sides.\n"
        "10. CHECK: load steps with the input near the output voltage (not simulated), the current-limit loop (4k99, 100n, about 80 Hz: until it acts, R1601 limits the current), DTRK before and during soft start and at low duty, CFG table,\n"
        "   height of the output blip with no jumper bridged, footprint of L1601 (SRP1265A).\n"
        "11. The 220u must be a low-ESR hybrid type, 20 mohm and 2.5 A ripple (EEHZA1V221V, LCSC C454357). With an ordinary one (150 mohm) the loop is close to oscillating at 12 V from an empty 3S pack.\n"
        "    Loop, calculated and simulated with a simplified model from 3.3 to 24 V: phase margin 60 degrees or more, 49 with 1000 uF at the load. On a full load step it dips 7 % at most and rises 10 % at most (3.3 V from a 13S pack), back in 1 to 1.5 ms.", 30.48, 325.12)
    return s

def input_switch():
    s = Sheet("input_switch", "BattHub adjustable supply - Input switch", base=1900, paper=("A2", 594, 420))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]; LOCAL.update(("ASNS", "AG", "AON"))
    PY, xq = 50.8, 254.0
    _, m = s.lane((152.4, PY), 1, "VBUS", [("w", 10.16), res("4m 3W", "ASNS", "r2512"), ("w", 20.32), ("m", "l"), ("w", xq - 5.08 - 152.4 - 38.1)]); s.HL("VBUS", "input", 152.4, PY, 180)
    s.W(m["l"], (m["l"][0], PY - 7.62)); s.HL("ASNS", "passive", m["l"][0], PY - 7.62, 90)
    s.C("NFET_H_DS", s.ref("Q"), "BSC0805LS", xq, PY, {"3": "ASNS", "2": "ADJ_IN", "1": "AG"}); s.W((xq, PY + 5.08), (xq, PY + 10.16))
    _, m = s.lane((xq, PY + 10.16), -1, "AG", [("w", 10.16), ("m", "g"), ("w", 10.16), loc("AG")]); s.hang(m["g"], "AG", [("w", 2.54), res("330R", "AGC"), cap("22n 100V", "GND"), ("g", "GND")])
    s.lane((xq + 5.08, PY), 1, "ADJ_IN", [("w", 25.4), ("hl", "ADJ_IN", "output")])
    U, y = "U1901", SY["TPS48111"]; y0 = 127.0
    s.IC("TPS48111", U, "TPS48111L", 215.9, y0 + y.hh0, {"VS": "AVS", "CS+": "ACSP", "CS-": "ASNS", "ISCP": "AISC", "EN/UVLO": "ADJ_EN", "INP": "AON", "INP_G": "GND", "DIODE": "GND",
         "PU": "APU", "PD": "AG", "BST": "ABST", "SRC": "ADJ_IN", "G": "NC", "FLT_I": "OUT_FLT_N", "FLT_T": "OUT_FLT_N", "TMR": "ATMR", "IWRN": "AIW", "IMON": "AIM", "GND": "GND"}, "BattHub:VSSOP-19_DGX")
    L = lambda nm, net, items: s.lane(s.P(U, nm), -1, net, items)
    R = lambda nm, net, items: s.lane(s.P(U, nm), 1, net, items)
    _, m = L("VS", "AVS", [("w", 20.32), ("m", "c"), ("w", 7.62), res("10R", "VBUS"), ("w", 5.08), ("hl", "VBUS", "input")]); s.hang(m["c"], "AVS", [cap("1u 100V", "GND", "c0805"), ("g", "GND")], up=True)
    L("CS+", "ACSP", [("w", 2.54), res("100R", "VBUS"), ("w", 5.08), ("hl", "VBUS", "input")]); L("CS-", "ASNS", [("w", 5.08), loc("ASNS")]); L("ISCP", "AISC", [("w", 2.54), res("5k9", "ASNS"), ("w", 5.08), loc("ASNS")])
    L("EN/UVLO", "ADJ_EN", [("w", 86.36), ("hl", "ADJ_EN", "input")])
    _, m = L("INP", "AON", [("w", 33.02), ("m", "d"), ("w", 12.7), res("10k", "ADJ_EN"), ("w", 5.08), ("hl", "ADJ_EN", "input")]); xd, yd = m["d"]; s.W((xd, yd), (xd, yd + 25.4))
    s.lane((xd, yd + 25.4), -1, "AON", [("w", 5.08), ("s", "D", s.ref("D"), "BAT54", FP["sod123"], "AOK"), ("w", 5.08), ("hl", "AOK", "input")])
    L("INP_G", "GND", G); L("DIODE", "GND", G)
    R("PU", "APU", [("w", 2.54), res("100k", "AG"), ("w", 5.08), loc("AG")]); R("PD", "AG", [("w", 5.08), loc("AG")]); R("BST", "ABST", [("w", 2.54), cap("220n 25V", "ADJ_IN"), ("w", 5.08), ("hl", "ADJ_IN", "output")]); R("SRC", "ADJ_IN", [("w", 5.08), ("hl", "ADJ_IN", "output")])
    s.NC(*s.P(U, "G")); _, m = R("FLT_I", "OUT_FLT_N", [("w", 5.08), ("m", "j"), ("w", 10.16), ("hl", "OUT_FLT_N", "output")]); s.W(s.P(U, "FLT_T"), (m["j"][0], s.P(U, "FLT_T")[1]), m["j"])
    _, m = R("TMR", "ATMR", [("w", 22.86), ("m", "a"), ("w", 15.24), ("m", "b")]); s.hang(m["a"], "ATMR", [cap("1u", "GND"), ("g", "GND")]); s.hang(m["b"], "ATMR", [res("100k", "GND"), ("g", "GND")])
    R("IWRN", "AIW", [("w", 2.54), res("24k9", "GND")] + G); _, m = R("IMON", "AIM", [("w", 25.4), ("m", "r"), ("w", 12.7), res("10k", "I_MON"), ("w", 5.08), ("m", "c"), ("w", 15.24), ("hl", "I_MON", "output")])
    s.hang(m["r"], "AIM", [res("5k1", "GND"), ("g", "GND")]); s.hang(m["c"], "I_MON", [cap("10n", "GND"), ("g", "GND")]); bb.gnd_bottom(s, U, ["GND"])
    s.T("NOTES\n"
        "1. Switches the pack voltage to the converter on the adj_supply sheet. It sits on the input because the usual output cutoff chips need 3.5 V or more, and this output can be 3.3 V.\n"
        "2. If a converter transistor fails short, AOK goes low and U1901 opens Q1901 in about 1 us, before pack voltage reaches the load. No firmware is involved.\n"
        "3. Short circuit inside the converter: opens in about 1.2 us above 25 A (5k9 on ISCP). Overload: above about 12 A for about 15 ms. Both stay off (100k across the timer capacitor)\n"
        "   until the output's switch is turned off and on. OUT_FLT_N goes low.\n"
        "4. Turn-on: 100k and 22n raise ADJ_IN at about 4 V per ms, so the input capacitors take less than 0.1 A. The converter starts about 50 ms after ADJ_EN, when that is done.\n"
        "   ADJ_EN low stops the converter and the input switch at once.\n"
        "5. I_MON: 0.18 V per amp of input current.\n"
        "6. CHECK: Kelvin connections to R1901, charge pump load of the 100k, footprint of U1901 (19 pins, no pin 16), L and A suffixes of the TPS48111.", 30.48, 279.4)
    return s

def robot_power():
    s = Sheet("robot_power", "BattHub low-voltage module - 5 V supply, fan and lidar", base=1000, paper=("A2", 594, 420))
    L = lambda ref, nm, net, items: s.lane(s.P(ref, nm), -1, net, items)
    R = lambda ref, nm, net, items: s.lane(s.P(ref, nm), 1, net, items)
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    U1 = "U1001"; y = SY["LM70880"]
    nn = {"VIN": "VBUS", "EN": "A5_EN", "PFM": "GND", "CONFIG": "CFG", "RT": "RT", "EXTCOMP": "COMP", "VDDA": "VDDA", "VCC": "VCC", "CBOOT": "BOOT", "SW4": "SW", "SW": "SW",
          "ISNS+": "LOUT", "VOUT": "V5RAW", "BIAS": "V5RAW", "FB": "FB", "PG": "NC", "AGND": "GND", "PGND": "GND"}
    s.IC("LM70880", U1, "LM70880", 190.5, 60.96 + y.hh0, nn, "BattHub:VQFN-29_RRX")
    _, m = L(U1, "VIN", "VBUS", [("w", 15.24)] + sum([[("m", "c%d" % i), ("w", 15.24)] for i in range(4)], []) + [("hl", "VBUS", "input")])
    for i in range(4): s.hang(m["c%d" % i], "VBUS", [cap("4u7 100V" if i else "100n 100V", "GND", "c1210" if i else "c0603"), ("g", "GND")], up=True)
    _, m = L(U1, "EN", "A5_EN", [("w", 5.08), ("m", "a"), ("w", 45.72), ("hl", "A5_EN", "input")])
    s.hang((m["a"][0] - 20.32, m["a"][1]), "A5_EN", [res("100k", "GND"), ("g", "GND")])
    L(U1, "PFM", "GND", G)
    L(U1, "CONFIG", "CFG", [("w", 2.54), res("29k4", "GND")] + G); L(U1, "RT", "RT", [("w", 2.54), res("54k9", "GND")] + G)
    _, m = L(U1, "EXTCOMP", "COMP", [("w", 40.64), ("m", "a"), ("w", 7.62), res("5k76", "CMP1"), ("w", 2.54), cap("6n8", "GND")] + G)
    s.hang(m["a"], "COMP", [cap("47p", "GND"), ("g", "GND")])
    _, mv = L(U1, "VDDA", "VDDA", [("w", 17.78), ("m", "v")]); s.hang(mv["v"], "VDDA", [cap("100n", "GND"), ("g", "GND")])
    L(U1, "VCC", "VCC", [("w", 2.54), cap("4u7", "GND", "c0805")] + G)
    xs, ys = s.P(U1, "SW"); ysw = s.P(U1, "SW4")[1]; ybt = s.P(U1, "CBOOT")[1]; xb = xs + 15.24
    s.lane((xs, ysw), 1, "SW", [("w", 15.24)]); s.W((xb, ysw), (xb, ys))
    s.lane((xs, ybt), 1, "BOOT", [("w", 3.81), cap("47n", "SW"), ("w", 3.81)]); s.W((xb, ybt), (xb, ysw)); s.W((xs, ys), (xb + 7.62, ys))
    _, m = s.lane((xb + 7.62, ys), 1, "SW", [("s", "L", s.ref("L"), "10u 15A", "Inductor_SMD:L_Coilcraft_XAL1010-XXX", "LOUT"), ("w", 5.08), ("m", "p"), ("w", 5.08), res("6m 1W", "V5RAW", "r2512"), ("w", 5.08), ("m", "n"),
                                          ("w", 7.62), ("m", "o0"), ("w", 15.24), ("m", "o1"), ("w", 15.24), ("m", "o2"), ("w", 15.24), ("m", "o3"), ("w", 10.16), ("w", 7.62), ("hl", "V5RAW", "output")])
    s.W(m["p"], (m["p"][0], s.P(U1, "ISNS+")[1]), s.P(U1, "ISNS+")); s.W(m["n"], (m["n"][0], s.P(U1, "VOUT")[1]), s.P(U1, "VOUT"))
    for i in range(4): s.hang(m["o%d" % i], "V5RAW", [cap("47u 10V", "GND", "c1210"), ("g", "GND")])
    R(U1, "BIAS", "V5RAW", [("w", 5.08), ("hl", "V5RAW", "output")])
    _, m2 = R(U1, "FB", "FB", [("w", 7.62), ("m", "a"), ("w", 12.7), res("52k3", "V5RAW"), ("w", 7.62), ("hl", "V5RAW", "output")])
    s.hang(m2["a"], "FB", [res("10k", "GND"), ("g", "GND")])
    bb.gnd_bottom(s, U1, ["AGND", "PGND"])
    # fan and lidar switches
    y = SY["TPS2553F"]
    for u, nm, title, yy in (("U1002", "FAN", "FAN 5V", 60.96), ("U1003", "LID", "LIDAR 5V", 121.92)):
        en, out, il = nm + "_EN", nm + "_5V", nm + "_IL"
        s.IC("TPS2553F", u, "TPS2553", 464.82, yy + y.hh0, {"IN": "+5V", "EN": en, "ILIM": il, "OUT": out, "FAULT": "OUT_FLT_N", "GND": "GND"}, FP["sot236"])
        _, m = L(u, "IN", "+5V", [("w", 12.7), ("m", "c"), ("w", 10.16), ("u", "+5V")]); s.hang(m["c"], "+5V", [cap("1u", "GND"), ("g", "GND")], up=True)
        _, m = L(u, "EN", en, [("w", 27.94), ("m", "r"), ("w", 10.16), ("hl", en, "input")]); s.hang(m["r"], en, [res("100k", "GND"), ("g", "GND")])
        L(u, "ILIM", il, [("w", 2.54), res("24k9", "GND")] + G)
        (xo, yo), m = R(u, "OUT", out, [("w", 10.16), ("m", "c"), ("w", 20.32)]); s.hang(m["c"], out, [cap("22u", "GND", "c0805"), ("g", "GND")], up=True)
        s.C("CONN2", s.ref("J"), title, xo + 5.08, yo, {"1": out, "2": "GND"}, TB(2, "2.54")); s.W((xo, yo + 2.54), (xo - 2.54, yo + 2.54), (xo - 2.54, yo + 5.08)); s.PW("GND", xo - 2.54, yo + 5.08)
        R(u, "FAULT", "OUT_FLT_N", [("w", 5.08), ("hl", "OUT_FLT_N", "output")]); bb.gnd_bottom(s, u, ["GND"])
    s.T("NOTES\n"
        "1. U1001: LM70880 buck, 5 V at up to 8 A from the protected bus. Worst case 2.9 A: fan and lidar at 1.04 A each and the screen at 0.8 A.\n"
        "   The part is larger than needed here, but it is the one the USB-C modules use, so the order needs one converter type less\n"
        "   Same circuit and pin numbers as the USB-C outputs, with a fixed feedback divider (4.98 V).\n"
        "   It replaces the 5 V that used to come back from the Raspberry Pi. It is off until A5_EN is high. V5RAW reaches +5V through the cutoff on the rail_cutoff sheet.\n"
        "2. U1002, U1003: current-limited switches for the fan and the lidar, about 1.0 A each. They hold that current into a short, and the controller then turns the output off.\n"
        "3. OUT_FLT_N is shared by the fan, the lidar and the cutoff. The controller tells the sources apart by switching them one at a time.\n"
        "4. CHECK: load step at 5 V, fan and lidar current, footprint of U1001.\n"
        "5. Loop, calculated and simulated with a simplified model: crossover 29 to 34 kHz, phase margin 42 degrees or more, dip 0.2 V when 0.3 A jumps to 2.9 A.", 30.48, 223.52)
    return s

def output():
    k = 1; s = Sheet("output", "BattHub USB-C module - Output", base=200 + 100 * k, paper=("A2", 594, 420))
    b = str(200 + 100 * k); U1, U2, J = "U%s1" % b[:2], "U%s2" % b[:2], "J%s1" % b[:2]
    N = lambda nm: "%s%d" % (nm, k)
    c1, c2 = "CC1_%d" % k, "CC2_%d" % k
    L = lambda ref, nm, net, items: s.lane(s.P(ref, nm), -1, net, items)
    R = lambda ref, nm, net, items: s.lane(s.P(ref, nm), 1, net, items)
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    # buck converter
    y = SY["LM70880"]
    nn = {"VIN": "VBUS", "EN": N("EN_OUT"), "PFM": "GND", "CONFIG": "CFG", "RT": "RT", "EXTCOMP": "COMP", "VDDA": "VDDA", "VCC": "VCC", "CBOOT": "BOOT", "SW4": "SW", "SW": "SW",
          "ISNS+": "LOUT", "VOUT": "CONV", "BIAS": "CONV", "FB": "FB", "PG": "NC", "AGND": "GND", "PGND": "GND"}
    s.IC("LM70880", U1, "LM70880", 190.5, 60.96 + y.hh0, nn, "BattHub:VQFN-29_RRX")
    xv, yv = s.P(U1, "VIN")
    _, m = s.lane((xv, yv), -1, "VBUS", [("w", 15.24)] + sum([[("m", "c%d" % i), ("w", 15.24)] for i in range(5)], []) + [("hl", "VBUS", "input")])
    for i in range(5): s.hang(m["c%d" % i], "VBUS", [("s", "C", s.ref("C"), "4u7 100V" if i else "100n 100V", FP["c1210" if i else "c0603"], "GND"), ("g", "GND")], up=True)
    _, m = L(U1, "EN", N("EN_OUT"), [("w", 5.08), ("m", "a"), ("w", 45.72), ("hl", N("EN_OUT"), "input")])
    s.hang((m["a"][0] - 20.32, m["a"][1]), N("EN_OUT"), [res("100k", "GND"), ("g", "GND")])
    L(U1, "PFM", "GND", G)
    L(U1, "CONFIG", "CFG", [("w", 2.54), res("29k4", "GND")] + G); L(U1, "RT", "RT", [("w", 2.54), res("54k9", "GND")] + G)
    _, m = L(U1, "EXTCOMP", "COMP", [("w", 40.64), ("m", "a"), ("w", 7.62), res("12k", "CMP1"), ("w", 2.54), cap("4n7", "GND")] + G)
    _, mv = L(U1, "VDDA", "VDDA", [("w", 17.78), ("m", "v")]); s.hang(mv["v"], "VDDA", [cap("100n", "GND"), ("g", "GND")])
    L(U1, "VCC", "VCC", [("w", 2.54), cap("4u7", "GND", "c0805")] + G)
    s.hang(m["a"], "COMP", [cap("10p", "GND"), ("g", "GND")])
    # power path: inductor, shunt
    xs, ys = s.P(U1, "SW")
    s.lane(s.P(U1, "SW4"), 1, "SW", [("w", 15.24)]); xb = s.P(U1, "SW4")[0] + 15.24; s.W((xb, s.P(U1, "SW4")[1]), (xb, ys))
    s.lane(s.P(U1, "CBOOT"), 1, "BOOT", [("w", 3.81), cap("47n", "SW"), ("w", 3.81)]); s.W((xb, s.P(U1, "CBOOT")[1]), (xb, s.P(U1, "SW4")[1]))
    yo = s.P(U1, "CBOOT")[1]
    s.W((xs, ys), (xb, ys)); s.W((xb, ys), (xb + 7.62, ys))
    (xo, _), m = s.lane((xb + 7.62, ys), 1, "SW", [("s", "L", s.ref("L"), "10u 15A", "Inductor_SMD:L_Coilcraft_XAL1010-XXX", "LOUT"), ("w", 5.08), ("m", "p"), ("w", 5.08), res("8m 1W", "CONV", "r2512"), ("w", 5.08), ("m", "n"),
                                               ("w", 7.62), ("m", "o0"), ("w", 15.24), ("m", "o1"), ("w", 15.24), ("m", "o2"), ("w", 15.24), ("m", "o3"), ("w", 15.24), loc("CONV")])
    s.W(m["p"], (m["p"][0], s.P(U1, "ISNS+")[1]), s.P(U1, "ISNS+")); s.W(m["n"], (m["n"][0], s.P(U1, "VOUT")[1]), s.P(U1, "VOUT"))
    for i in range(4): s.hang(m["o%d" % i], "CONV", [("s", "C", s.ref("C"), "22u 25V", FP["c1210"], "GND"), ("g", "GND")])
    R(U1, "BIAS", "CONV", [("w", 5.08), loc("CONV")])
    # feedback: 511k / 24k9, voltage set by the DAC through 100k with a 5k1 pull-up
    (xf, yf), m2 = R(U1, "FB", "FB", [("w", 7.62), ("m", "a"), ("w", 12.7), ("m", "b"), ("w", 12.7), res("100k", "VSN"), ("w", 7.62), ("m", "c"), ("w", 20.32), ("hl", N("VSET"), "input")])
    s.labels[-1]["net"] = "VSN"
    s.hang(m2["a"], "FB", [res("24k9", "GND"), ("g", "GND")])
    s.hang(m2["b"], "FB", [("w", 5.08), res("511k", "CONV")]); s.lane((m2["b"][0], m2["b"][1] + 12.7), 1, "CONV", [("w", 5.08), loc("CONV")])
    s.hang(m2["c"], "VSN", [res("5k1", "+3V3P"), ("u", "+3V3P")], up=True)
    bb.gnd_bottom(s, U1, ["AGND", "PGND"])
    # overvoltage cutoff: a second divider with the same VSET slope as the feedback, a fast comparator and a gate pull-down
    U3 = "U%s3" % b[:2]; y = SY["TLV3201"]
    s.IC("TLV3201", U3, "TLV3201", 414.02, 124.46 + y.hh0, {"IN+": "OVS", "IN-": "OVREF", "OUT": "OV_OUT", "VCC": "+3V3P", "GND": "GND"}, "Package_TO_SOT_SMD:SOT-23-5")
    _, m = L(U3, "IN+", "OVS", [("w", 7.62), ("m", "c"), ("w", 15.24), ("m", "d"), ("w", 15.24), ("m", "e"), ("w", 7.62), res("511k", "CONV"), ("w", 5.08), loc("CONV")])
    s.hang(m["c"], "OVS", [cap("22p", "GND"), ("g", "GND")], up=True); s.hang(m["d"], "OVS", [res("41k2", "GND"), ("g", "GND")], up=True)
    xx, yy_ = m["e"]; s.W((xx, yy_), (xx, yy_ - 20.32)); s.lane((xx, yy_ - 20.32), -1, "OVS", [res("100k", "VSN"), ("w", 5.08), ("hl", N("VSET"), "input")]); s.labels[-1]["net"] = "VSN"
    _, m = L(U3, "IN-", "OVREF", [("w", 7.62), ("m", "z"), ("w", 27.94), ("m", "r")])
    s.hang(m["z"], "OVREF", [("s", "Z", s.ref("D"), "LM4041 1.225V", FP["sot23"], "GND"), ("g", "GND")], side="L"); s.hang(m["r"], "OVREF", [("w", 2.54), res("10k", "+3V3P")])
    s.W((m["r"][0], m["r"][1] + 10.16), (m["r"][0] - 5.08, m["r"][1] + 10.16)); s.PW("+3V3P", m["r"][0] - 5.08, m["r"][1] + 10.16)
    xc, yc = s.P(U3, "VCC"); s.W((xc, yc), (xc, yc - 5.08)); s.PW("+3V3P", xc, yc - 5.08); s.lane((xc, yc - 2.54), 1, "+3V3P", [("w", 5.08), cap("100n", "GND")] + G)
    bb.gnd_bottom(s, U3, ["GND"])
    _, m = R(U3, "OUT", "OV_OUT", [("w", 15.24), loc("OV_OUT")])
    for i, (net, x) in enumerate((("GOFF", 480.06), ("OUT_FLT_N", 535.94))):
        s.C("NFET_V_GL", s.ref("Q"), "2N7002" if i else "AO3400A", x, 144.78, {"3": net, "2": "GND", "1": "OV_OUT"}, FP["sot23"]); s.PW("GND", x, 149.86)
        s.lane((x - 5.08, 144.78), -1, "OV_OUT", [("w", 5.08), loc("OV_OUT")])
        if i: s.W((x, 139.7), (x, 134.62)); s.lane((x, 134.62), -1, net, [("w", 5.08), ("hl", net, "output")])
        else:
            x2, y2 = s.hang((x, 139.7), net, [("w", 2.54), res("470R", "GATE"), ("w", 5.08)], up=True)
            s.lane((x2, y2), -1, "GATE", [("w", 5.08), loc("GATE")])
            s.lane((x2, y2), 1, "GATE", [("w", 5.08), ("s", "DR", s.ref("D"), "12V zener", FP["sod123"], "VSRC"), ("w", 5.08), loc("VSRC")])
    # output switch, PD port protection, connector
    y = SY["TCPP02-M18"]
    tn = {"VCC": "+3V3P", "EN": "+3V3P", "CC1": c1, "CC2": c2, "SDA": "SDA2", "SCL": "SCL2", "I2C_ADD": "GND", "FLGn": "OUT_FLT_N", "IANA": N("IANA"),
          "GATE": "GATE", "SRC": "VSRC", "ISENSE": "VSRC", "VBUSC": "VOUT", "CC1C": "CC1C", "CC2C": "CC2C", "CBIAS": "CBIAS", "GND": "GND"}
    s.IC("TCPP02-M18", U2, "TCPP02-M18", 190.5, 220.98 + y.hh0, tn, "BattHub:QFN-18_TCPP02")
    _, m = L(U2, "VCC", "+3V3P", [("w", 5.08), ("m", "a"), ("w", 20.32), ("u", "+3V3P")])
    s.lane((m["a"][0] - 20.32, m["a"][1]), -1, "+3V3P", [("w", 5.08), cap("1u", "GND")] + G)
    L(U2, "EN", "+3V3P", [("w", 5.08)]); s.W((m["a"][0], s.P(U2, "EN")[1]), m["a"])
    for nm, net, sh in (("CC1", c1, "bidirectional"), ("CC2", c2, "bidirectional"), ("SDA", "SDA2", "bidirectional"), ("SCL", "SCL2", "input"), ("FLGn", "OUT_FLT_N", "output"), ("IANA", N("IANA"), "output")):
        L(U2, nm, net, [("w", 5.08), ("hl", net, sh)])
    L(U2, "I2C_ADD", "GND", G)
    yg = s.P(U2, "GATE")[1]; xg = s.P(U2, "GATE")[0]; yp = yg - 15.24; xfet = xg + 33.02
    s.lane((xfet - 5.08, yp), -1, "CONV", [("w", 5.08), loc("CONV")])
    s.C("NFET_H_DS", s.ref("Q"), "BSC0805LS", xfet, yp, {"3": "CONV", "2": "VSRC", "1": "GATE"})
    s.W((xg, yg), (xfet, yg), (xfet, yp + 5.08))
    s.W((xg + 2.54, yg), (xg + 2.54, yg - 5.08)); LOCAL.update(("GATE", "VSRC", "OVS", "OV_OUT")); s.HL("GATE", "passive", xg + 2.54, yg - 5.08, 90)
    (xe, _), m = s.lane((xfet + 5.08, yp), 1, "VSRC", [("w", 5.08), ("m", "s"), ("w", 5.08), res("7m 1W", "VOUT", "r2512"), ("w", 5.08), ("m", "v"), ("w", 12.7), ("m", "a"), ("w", 15.24), ("m", "b"), ("w", 15.24), ("m", "c")])
    s.W(m["s"], (m["s"][0], yp - 5.08)); s.HL("VSRC", "passive", m["s"][0], yp - 5.08, 90)
    for nm in ("SRC", "ISENSE"): R(U2, nm, "VSRC", [("w", m["s"][0] - xg)])
    s.W(m["s"], (m["s"][0], s.P(U2, "SRC")[1]), (m["s"][0], s.P(U2, "ISENSE")[1]))
    R(U2, "VBUSC", "VOUT", [("w", m["v"][0] - xg)]); s.W(m["v"], (m["v"][0], s.P(U2, "VBUSC")[1]))
    s.hang(m["a"], "VOUT", [("s", "C", s.ref("C"), "2u2 50V", FP["c0805"], "GND"), ("g", "GND")])
    s.hang(m["b"], "VOUT", [("s", "DR", s.ref("D"), "SMF22A", "Diode_SMD:D_SOD-123F", "GND"), ("g", "GND")])
    xm, ym = s.hang(m["c"], "VOUT", [res("100k", N("VMON"))])
    s.lane((xm, ym), 1, N("VMON"), [("w", 15.24), ("hl", N("VMON"), "output")]); s.hang((xm, ym), N("VMON"), [res("15k", "GND"), ("g", "GND")])
    s.lane(m["c"], 1, "VOUT", [("w", 15.24), loc("VOUT")])
    for i, nm in enumerate(("CC1C", "CC2C")):
        _, mm = R(U2, nm, nm, [("w", 7.62 + 22.86 * i), ("m", "a"), ("w", 45.72 - 22.86 * i), loc(nm)])
        s.lane((mm["a"][0], mm["a"][1] + 5.08), 1, nm, [cap("330p", "GND"), ("w", 1.27), ("g", "GND")]); s.W(mm["a"], (mm["a"][0], mm["a"][1] + 5.08))
    R(U2, "CBIAS", "CBIAS", [("w", 2.54), cap("100n 50V", "GND")] + G)
    bb.gnd_bottom(s, U2, ["GND"])
    y = SY["USB_C_16P"]
    s.IC("USB_C_16P", J, "USB-C OUT", 398.78, 220.98 + y.hh0, {"VBUS": "VOUT", "CC1": "CC1C", "CC2": "CC2C", "D+": "DCP", "D-": "DCP", "GND": "GND", "SHIELD": "GND"})
    R(J, "VBUS", "VOUT", [("w", 7.62), loc("VOUT")])
    for nm in ("CC1", "CC2"): R(J, nm, nm + "C", [("w", 7.62), loc(nm + "C")])
    R(J, "D+", "DCP", [("w", 7.62)]); R(J, "D-", "DCP", [("w", 7.62)]); s.W((s.P(J, "D+")[0] + 7.62, s.P(J, "D+")[1]), (s.P(J, "D+")[0] + 7.62, s.P(J, "D-")[1]))
    bb.gnd_bottom(s, J, ["GND", "SHIELD"])
    s.T("NOTES\n"
        "1. LM70880 buck from the protected bus, about 400 kHz, up to 5 A at 5 V and 3 A at 9, 15 or 20 V.\n"
        "2. The output voltage follows VSET (controller DAC): 0.2 V gives about 20.3 V, 3.3 V gives about 5 V, and 0 V would give about 21.3 V.\n"
        "   If only the DAC pin floats, the 5k1 pull-up brings the output back to about 5 V. The pull-up is on +3V3P so that it draws nothing in standby.\n"
        "3. EN is pulled low, so the output is off until the controller turns it on, and goes off if the controller resets.\n"
        "4. TCPP02-M18: closes the output FET, measures current (IANA), cuts off at about 6 A, and discharges the port when it is switched off.\n"
        "   I2C address 0x34. VCONN for 5 A cable markers comes from +3V3P.\n"
        "5. D+ and D- are joined, which old non-PD devices read as a dedicated charger.\n"
        "6. Overvoltage cutoff, no firmware: about 1.4 V above the set voltage, the comparator pulls the gate of the output FET low. It follows VSET.\n"
        "   It is there for a shorted high-side FET in the LM70880. The output FET is a 100 V part so that it can hold off the pack. The controller\n"
        "   then asks the core to open the pack FETs. PFM is grounded (forced PWM) so that the converter can pull its own output down when the set voltage drops.\n"
        "   Firmware must ramp VSET, not step it, and trim it with VMON: with 1 % resistors 5 V can start out 0.5 V off.\n"
        "7. CHECK: cutoff speed on the bench, gate driver with its output pulled low, SRC / ISENSE order against ST's reference board, load step at 5 V, 20 V from a nearly empty 7S pack,\n"
        "   footprints of the LM70880 and TCPP02-M18.\n"
        "8. Loop (12k, 4n7, 10p), calculated and simulated with a simplified model from 5 to 20 V: crossover 3 to 56 kHz, phase margin 46 degrees or more with up to 470 uF at the load.\n"
        "   Worst dip at 5 V, 0.5 to 5 A at once with no capacitor at the load: 0.6 V.", 30.48, 340.36)
    return s

# --------------------------------------------------------------------------- controllers. The core and the USB-C module use the same chip.
# STM32G0B1CBT6 and STM32G030C8T6, LQFP-48. Pin numbers and functions from ST's STM32_open_pin_data files. Both share this pin order.
P48 = "1 PC13,2 PC14,3 PC15,8 PF0,9 PF1,10 NRST,11 PA0,12 PA1,13 PA2,14 PA3,15 PA4,16 PA5,17 PA6,18 PA7,19 PB0,20 PB1,21 PB2,22 PB10,23 PB11,24 PB12,25 PB13," \
      "26 PB14,27 PB15,28 PA8,29 PA9,30 PC6,31 PC7,32 PA10,33 PA11,34 PA12,35 PA13,36 PA14,37 PA15,38 PD0,39 PD1,40 PD2,41 PD3,42 PB3,43 PB4,44 PB5,45 PB6,46 PB7,47 PB8,48 PB9"
P48 = [tuple(e.split()) for e in P48.split(",")]
for _nm in ("STM32G0B1CBT6", "STM32G030C8T6"):
    mkic(_nm, lp=5.08, left=P48[:21], right=P48[21:], top=[("6", "VDD"), ("5", "VREF+"), ("4", "VBAT")], bottom=[("7", "VSS")], minhw=25.4)
# STM32G030F6P6, TSSOP-20.
P20 = [("20", "PB6"), ("17", "PA12"), ("1", "PB7"), ("16", "PA11"), ("3", "PC15"), ("2", "PC14"), ("18", "PA13"), ("19", "PA14"), ("6", "NRST"),
       ("13", "PA6"), ("12", "PA5"), ("14", "PA7"), ("15", "PB0"), ("11", "PA4"), ("7", "PA0"), ("8", "PA1"), ("9", "PA2"), ("10", "PA3")]
mkic("STM32G030F6P6", lp=5.08, left=P20[:9], right=P20[9:], top=[("4", "VDD")], bottom=[("5", "VSS")], minhw=17.78)
MCUFP = {"STM32G0B1CBT6": "Package_QFP:LQFP-48_7x7mm_P0.5mm", "STM32G030C8T6": "Package_QFP:LQFP-48_7x7mm_P0.5mm", "STM32G030F6P6": "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm"}
OUTPUT_PINS = ("OUT_FLT_N", "M_FAULT", "CHG_DET", "CHG_INT", "ALERT", "CHG_PG", "PD_INT", "DC_DET", "DCS_FLT", "WF_RX", "SCR_RX", "PC_RX", "PC_HALTED", "BR_SNS")
def place_mcu(s, U, part, x, yt, use, rail):              # the chip, a wire and a label on every used pin, decoupling
    y = SY[part]; pins = P20 if part.endswith("F6P6") else P48
    nets = {nm: "NC" for _, nm in pins}; assert set(use) <= set(nets), set(use) - set(nets)
    nets.update(use); tops = [p[1] for p in y.pins if p[1] in ("VDD", "VREF+", "VBAT")]; nets.update({k: rail for k in tops}, VSS="GND")
    s.IC(part, U, part, x, yt + y.hh0, nets, MCUFP[part]); half = 9 if len(pins) == 18 else 21
    for i, (_, nm) in enumerate(pins):
        net = nets[nm]
        if net == "NC": continue
        end = ("g", "GND") if net == "GND" else loc(net) if net in LOCAL else ("hl", net, "output" if net in OUTPUT_PINS or net.startswith(("SW", "FLT_", "IANA", "VMON")) or net.endswith(("VMON", "IMON")) else "bidirectional" if net[:3] in ("SDA", "CC1", "CC2", "USB") else "input")
        s.lane(s.P(U, nm), -1 if i < half else 1, net, [("w", 5.08), end])
    yr = s.P(U, "VDD")[1] - 7.62
    for nm in tops: s.W(s.P(U, nm), (s.P(U, nm)[0], yr))
    xs = [s.P(U, nm)[0] for nm in tops]; s.W((min(xs), yr), (max(xs), yr))
    _, m = s.lane((min(xs), yr), -1, rail, [("w", 25.4), ("m", "a"), ("w", 12.7), ("m", "b"), ("w", 12.7), ("m", "c"), ("w", 10.16), ("u", rail)])
    for a, v in (("a", "100n"), ("b", "100n"), ("c", "4u7")): s.hang(m[a], rail, [("s", "C", s.ref("C"), v, FP["c0603"], "GND"), ("g", "GND")])
    bb.gnd_bottom(s, U, ["VSS"])
def swd_led_reset(s, J, x, y0, rail):                     # programming connector, status LED, reset capacitor
    res = lambda val, net2: ("s", "R", s.ref("R"), val, FP["r0603"], net2); G = [("w", 2.54), ("g", "GND")]
    y = SY["CONN5_SWD"]; s.IC("CONN5_SWD", J, "SWD", x, y0 + y.hh0, {"3V3": rail, "SWDIO": "SWDIO", "SWCLK": "SWCLK", "NRST": "NRST", "GND": "GND"}); P = lambda nm: s.P(J, nm)
    s.lane(P("3V3"), -1, rail, [("w", 2.54), ("u", rail)]); s.lane(P("GND"), -1, "GND", G)
    for nm in ("SWDIO", "SWCLK", "NRST"): s.lane(P(nm), -1, nm, [("w", 5.08), loc(nm)])
    yy = y0 + 38.1; s.lane((x - 15.24, yy), -1, "NRST", [("w", 5.08), loc("NRST")]); s.hang((x - 15.24, yy), "NRST", [("s", "C", s.ref("C"), "100n", FP["c0603"], "GND"), ("g", "GND")])
    s.lane((x + 20.32, yy), 1, "LED", [res("1k", "LED_A"), ("s", "D", s.ref("D"), "LED", FP["led"], "GND")] + G); s.lane((x + 20.32, yy), -1, "LED", [("w", 5.08), loc("LED")])

CORE_USE = dict(PC13="SWM_N", PC14="RST_SHUT", PC15="TS2_DRV", PF0="LED", PF1="CHG_EN", NRST="NRST", PA0="CHG_DET", PA1="DC_DET", PA2="WF_TX", PA3="WF_RX", PA4="CHG_PG", PA5="PD_INT", PA6="DCS_FLT", PA7="FLT_WF",
                PB0="WF_RDY", PB1="EN_WF", PB2="WF_EN", PB10="BUS", PB11="USB_CHG_EN", PB12="WF_BOOT", PB13="SCL2", PB14="SDA2", PA9="CFETOFF", PC6="DFETOFF", PA10="ALERT", PA11="USB_DM", PA12="USB_DP", PA13="SWDIO", PA14="SWCLK",
                PA15="CELL_SEL0", PB5="CELL_SEL1", PD1="CELL_SEL2", PB8="CELL_SEL3", PB3="CHG_INT", PB4="DCS_ON", PB6="SCL", PB7="SDA", PB9="P_ON_N", PC7="RUN_HOLD_N",
                PA8="LAMP1", PB15="LAMP2", PD0="LAMP3", PD2="LAMP4", PD3="BUZ_N")
def controller():
    s = Sheet("controller", "BattHub core - Controller", base=500, paper=("A2", 594, 420))
    res = lambda val, net2: ("s", "R", s.ref("R"), val, FP["r0603"], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    LOCAL.update(("TS2_DRV", "LED", "NRST", "SWDIO", "SWCLK", "P_ON_N", "SWCM"))
    place_mcu(s, "U501", "STM32G0B1CBT6", 220.98, 71.12, CORE_USE, "+3V3A")
    X = 355.6
    for i, (net, rail) in enumerate((("SCL", "+3V3A"), ("SDA", "+3V3A"), ("SCL2", "+3V3P"), ("SDA2", "+3V3P"))):
        x = X + 5.08 + 27.94 * i; s.lane((x, 45.72), -1, net, [("w", 5.08), ("hl", net, "bidirectional")]); s.hang((x, 45.72), net, [res("4k7", rail), ("u", rail)], up=True)
    # switched peripheral supply
    yq = 81.28; xq = X + 15.24
    s.W((X, yq - 2.54), (X, yq)); s.PW("+3V3A", X, yq - 2.54); s.W((X, yq), (xq - 5.08, yq))
    s.C("PFET_H_SD_GT", s.ref("Q"), "AO3401A", xq, yq, {"2": "+3V3A", "3": "+3V3P", "1": "P_ON_N"}, FP["sot23"])
    s.W((X + 5.08, yq), (X + 5.08, yq - 10.16)); _, m = s.lane((X + 5.08, yq - 10.16), 1, "+3V3A", [res("100k", "P_ON_N"), ("w", 20.32), ("m", "b"), ("w", 12.7), loc("P_ON_N")]); s.hang(m["b"], "P_ON_N", [cap("1u", "+3V3A"), ("u", "+3V3A")], up=True); s.W((xq, yq - 5.08), (xq, yq - 10.16))
    _, m = s.lane((xq + 5.08, yq), 1, "+3V3P", [("w", 7.62), ("m", "c"), ("w", 10.16), ("m", "f"), ("w", 5.08), ("u", "+3V3P")])
    s.hang(m["c"], "+3V3P", [cap("10u", "GND", "c0805"), ("g", "GND")]); s.PW("PWR_FLAG", *m["f"])
    # main switch: the only switch on the core
    ys, x1 = 129.54, X + 88.9
    s.C("CONN2", "J505", "MAIN SWITCH", x1 + 7.62, ys, {"1": "SWCM", "2": "GND"}, TB(2, "2.54")); s.W((x1 + 2.54, ys + 2.54), (x1, ys + 2.54), (x1, ys + 5.08)); s.PW("GND", x1, ys + 5.08)
    s.W((x1 + 2.54, ys), (x1, ys))
    _, m = s.lane((x1, ys), -1, "SWCM", [("w", 2.54), res("47k", "SWM_N"), ("w", 7.62), ("m", "d"), ("w", 15.24), ("m", "c"), ("w", 15.24), ("m", "r"), ("w", 7.62), ("hl", "SWM_N", "output")])
    s.hang(m["d"], "SWM_N", [("s", "Z", s.ref("D"), "ESD 5V", "Diode_SMD:D_SOD-323", "GND"), ("g", "GND")]); s.hang(m["c"], "SWM_N", [cap("100n", "GND"), ("g", "GND")]); s.hang(m["r"], "SWM_N", [res("1M", "+3V3A"), ("u", "+3V3A")], up=True)
    # monitor wake
    xw, yw = 381.0, 170.18
    s.lane((xw, yw), 1, "TS2_DRV", [("s", "DR", s.ref("D"), "BAT54", FP["sod123"], "TS2_WAKE"), ("w", 7.62), ("hl", "TS2_WAKE", "output")]); s.lane((xw, yw), -1, "TS2_DRV", [("w", 5.08), loc("TS2_DRV")])
    swd_led_reset(s, "J504", 510.54, 109.22, "+3V3A")
    # always-on supply
    ry = SY["LM5165Y"]; s.IC("LM5165Y", "U502", "LM5165Y", 429.26, 210.82 + ry.hh0, dict(VIN="AON_IN", EN="AON_IN", SS="AON_SS", RT="GND", ILIM="GND", SW="AON_SW", VOUT="+3V3A", PGOOD="NC", HYS="NC", GND="GND"))
    Pr = lambda nm: s.P("U502", nm)
    _, m = s.lane(Pr("VIN"), -1, "AON_IN", [("w", 5.08), ("m", "e"), ("w", 10.16), ("m", "c"), ("w", 10.16), ("s", "R", s.ref("R"), "47R", FP["r0603"], "AON_SRC"), ("w", 5.08), ("hl", "AON_SRC", "input")])
    s.hang(m["c"], "AON_IN", [cap("2u2 100V", "GND", "c1206"), ("g", "GND")], side="L"); s.W(m["e"], (m["e"][0], Pr("EN")[1]), Pr("EN"))
    s.lane(Pr("SS"), -1, "AON_SS", [("w", 2.54), cap("33n", "GND")] + G)
    for nm in ("RT", "ILIM"): s.lane(Pr(nm), -1, "GND", G)
    _, m = s.lane(Pr("SW"), 1, "AON_SW", [("w", 5.08), ("s", "L", s.ref("L"), "150u", "Inductor_SMD:L_Bourns_SRN8040TA", "+3V3A"), ("w", 5.08), ("m", "o"), ("w", 10.16), ("m", "c"), ("w", 10.16), ("m", "f"), ("w", 10.16), ("u", "+3V3A")])
    s.W(Pr("VOUT"), (m["o"][0], Pr("VOUT")[1]), m["o"]); s.hang(m["c"], "+3V3A", [cap("22u", "GND", "c0805"), ("g", "GND")]); s.PW("PWR_FLAG", *m["f"])
    bb.gnd_bottom(s, "U502", ["GND"])
    s.T("NOTES\n"
        "1. STM32G0B1CBT6, LQFP-48, the same chip as on the USB-C module. It runs the charger, the cell monitor, the bench supply switchover and the module bus.\n"
        "2. U502 runs from the pack (master disconnect closed), the bench supply jack or a USB-C charger, so the controller always sees the charger (CHG_DET) and the main switch. Both are on wake-up pins.\n"
        "3. J505 is the main switch, closed = on. It carries only a signal. Open: the controller runs the switch-off sequence and then drops RUN. If the controller is not running, RUN drops by itself (module_ports sheet, note 5).\n"
        "   Then the pack FETs open and all modules lose power. Charging still works with it open. The contact that isolates the pack is J5 on the pack_monitor sheet.\n"
        "4. +3V3P powers the PD chip on the charge port, its I2C bus, the module bus and the WiFi switch. It is off in standby.\n"
        "   The 1u on P_ON_N keeps it on through a controller restart, so a restart does not drop RUN.\n"
        "5. The BAT54 pulls TS2_WAKE low for a moment to wake the cell monitor after a shutdown.\n"
        "6. BUS is USART3 in single-wire mode (PB10). WF_TX and WF_RX are USART2, for the WiFi header.\n"
        "7. LAMP1 to LAMP4 are on PA8, PB15, PD0 and PD2, USB-C pins with their own pull-downs: the lamps stay dark until firmware drives them. Every pin is now used.\n"
        "8. BOOT0 is shared with SWCLK (PA14). Firmware updates over the charge port need this checked.\n"
        "9. CHECK: ILIM and HYS connections of U502, PC14/PC15 drive limits.", 30.48, 320.04)
    return s

# The plug every module uses: a 4-way pluggable terminal, two power and two signal contacts.
mkic("PLUG4", prefix="J", right=[("1", "+"), ("2", "-"), ("3", "BUS"), ("4", "RUN")])
PLUG_M, PLUG_F = TB(4, "5.08"), TB(4, "5.08", "V")
PORTS = (("USB-C", "10A 58V"), ("USB-C", "10A 58V"), ("LOW VOLTAGE", "7.5A 58V"), ("ADJUSTABLE", "10A 58V"), ("PASS-THROUGH", "15A 58V"), ("SPARE", "15A 58V"))
def module_ports():                                       # core side: six identical ports
    s = Sheet("module_ports", "BattHub core - Module ports", base=1400, paper=("A2", 594, 420))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    LOCAL.update(("RUN", "BUS_C")); y = SY["PLUG4"]
    for i, (what, amps) in enumerate(PORTS):
        x0, y0 = 60.96 + 177.8 * (i % 3), 50.8 + 71.12 * (i // 3); J = "J140%d" % (i + 1); p = str(i + 1); s.T("PORT %s: %s" % (p, what), x0 - 15.24, y0 - 15.24)
        s.IC("PLUG4", J, "MODULE " + p, x0, y0 + y.hh0, {"+": "PV" + p, "-": "GND", "BUS": "PB" + p, "RUN": "PR" + p}, PLUG_F); Q = lambda nm: s.P(J, nm)
        s.lane(Q("+"), 1, "PV" + p, [("w", 12.7), ("s", "F", s.ref("F"), amps, "Fuse:Fuseholder_Blade_Mini_Keystone_3568", "VBUS"), ("w", 12.7), ("hl", "VBUS", "input")])
        s.lane(Q("-"), 1, "GND", G); s.lane(Q("BUS"), 1, "PB" + p, [("w", 12.7), res("1k", "BUS_C", "r1206"), ("w", 12.7), loc("BUS_C")]); s.lane(Q("RUN"), 1, "PR" + p, [("w", 12.7), res("10k", "RUN", "r1206"), ("w", 12.7), loc("RUN")])
    # shared bus
    yb = 213.36; _, m = s.lane((60.96, yb), 1, "BUS_C", [("w", 12.7), ("m", "z"), ("w", 20.32), ("m", "p"), ("w", 12.7), res("100R", "BUS"), ("w", 7.62), ("hl", "BUS", "bidirectional")]); s.HL("BUS_C", "passive", 60.96, yb, 180)
    s.hang(m["z"], "BUS_C", [("s", "Z", s.ref("D"), "ESD 5V", "Diode_SMD:D_SOD-323", "GND"), ("g", "GND")]); s.hang(m["p"], "BUS_C", [res("10k", "+3V3P"), ("u", "+3V3P")], up=True)
    # RUN: high only while the main switch is closed
    xq = 254.0; s.W((xq - 5.08, yb), (xq - 12.7, yb), (xq - 12.7, yb - 5.08)); s.PW("+3V3P", xq - 12.7, yb - 5.08)
    s.C("PFET_H_SD_GT", s.ref("Q"), "AO3401A", xq, yb, {"2": "+3V3P", "3": "RUN", "1": "SWM_N"}, FP["sot23"]); s.W((xq, yb - 5.08), (xq, yb - 10.16)); s.lane((xq, yb - 10.16), 1, "SWM_N", [("w", 10.16), ("hl", "SWM_N", "input")])
    _, m = s.lane((xq + 5.08, yb), 1, "RUN", [("w", 12.7), ("m", "r"), ("w", 17.78), ("m", "z"), ("w", 10.16), loc("RUN")]); s.hang(m["r"], "RUN", [res("100k", "GND"), ("g", "GND")]); s.hang(m["z"], "RUN", [("s", "Z", s.ref("D"), "ESD 5V", "Diode_SMD:D_SOD-323", "GND"), ("g", "GND")])
    # the core's controller can keep RUN high for the switch-off sequence after the main switch opens
    xh = 350.52; s.W((xh - 5.08, yb), (xh - 12.7, yb), (xh - 12.7, yb - 5.08)); s.PW("+3V3P", xh - 12.7, yb - 5.08)
    s.C("PFET_H_SD_GT", s.ref("Q"), "AO3401A", xh, yb, {"2": "+3V3P", "3": "RUN", "1": "RHG"}, FP["sot23"]); s.W((xh, yb - 5.08), (xh, yb - 10.16)); s.lane((xh + 5.08, yb), 1, "RUN", [("w", 7.62), loc("RUN")])
    _, m = s.lane((xh, yb - 10.16), 1, "RHG", [("w", 7.62), ("m", "r"), ("w", 17.78), ("m", "c"), ("w", 12.7), res("1k", "RUN_HOLD_N"), ("w", 7.62), ("hl", "RUN_HOLD_N", "input")])
    s.hang(m["r"], "RHG", [res("100k", "+3V3P"), ("u", "+3V3P")], up=True); s.hang(m["c"], "RHG", [cap("1u", "+3V3P"), ("u", "+3V3P")], up=True)
    # board temperature for the cell monitor
    s.lane((502.92, yb), -1, "TS_CONV", [("w", 7.62), ("hl", "TS_CONV", "output")]); s.hang((502.92, yb), "TS_CONV", [("s", "R", "RT2", "10k NTC", FP["r0603"], "VSS"), ("g", "VSS")])
    s.T("NOTES\n"
        "1. Six identical ports. Any module works in any port; only the blade fuse is chosen to suit the module. Each port gives fused pack voltage, 9 to 54.6 V, plus two signal wires.\n"
        "2. The core works with any number of modules, or none: it is then a balance charger and battery protector.\n"
        "3. Plug-in screw terminals, 5.08 mm. The core's stand upright to save board area; a lead is four wires, 24 to 12 AWG, with the same plug on both ends, wired 1 to 1.\n"
        "   The pins here are live and recessed in the housing. Pull a lead only with the main switch off, and leave no port empty in a robot without a cover over it.\n"
        "4. BUS: one serial wire shared by all modules (one-wire UART, open drain, about 57600 baud, with checksums and retries). The core asks and one module answers. No bus chips are needed.\n"
        "   A dead bus stops reporting and remote control. The switches, short-circuit cutoffs and RUN keep working.\n"
        "5. RUN: high while the main switch is closed, made by Q1401 without firmware. Low, or a broken wire, makes a module cut its outputs in hardware.\n"
        "   After the main switch opens, the controller can keep RUN high through RUN_HOLD_N while it switches the outputs off in order, 60 s at most. If the controller stops or never answers,\n"
        "   the 100k lets RUN drop after about 0.1 s. The 1u carries RUN through a quick controller restart. Opening the master disconnect still cuts everything at once.\n"
        "   Sequences: the core loads each module with its steps, then starts them all with one broadcast on BUS, so they act together. A module keeps its outputs off until it gets that start.\n"
        "6. Rules for a module: rated for 60 V at its input, at most about 100 uF there, protects its own outputs, never feeds energy back into the port (except braking energy, note 1 of the claw sheet), and keeps its signal pins safe when unpowered.\n"
        "   The input capacitors charge through the core's predischarge path, so modules must keep their loads off until RUN is high.\n"
        "7. A plain regulator without a controller can use a port too: it needs only the two power contacts, and it then runs whenever the pack FETs are on.\n"
        "8. Signal grounds return through the power contact. At 15 A a short lead shifts it by less than 0.1 V, which the levels allow for.\n"
        "9. RT2 sits next to the ports. Firmware holds the total from the pack at 23 A, or below the main fuse.\n"
        "10. A short in a module lead can trip the pack FETs before the port fuse blows. Everything then drops, and the core retries.\n"
        "11. The terminal is rated 15 A by IEC and 10 A by UL: a port fuse may not be larger than 15 A. Use 14 AWG for the two power wires of the pass-through module. Plugs hold by friction; secure the leads against vibration.\n"
        "12. CHECK: heating of the 5.08 mm terminal at the claw's real current, swapped wires in a lead (battery + on BUS or RUN, + and - reversed), which fuse blows first (port, main or none),\n"
        "   the 1k and 10k resistors with a signal wire touching pack voltage, bus errors beside running motors, bus capacitance with six leads,\n"
        "   and that a module without power (its port fuse blown) does not hold the bus low.", 30.48, 269.24)
    return s

# --------------------------------------------------------------------------- parts every module shares
mkic("AP2112K", left=[("1", "VIN"), ("3", "EN")], right=[("5", "VOUT"), ("4", "NC", "nc")], bottom=[("2", "GND")], minhw=10.16)
def module_link(what, part, use, notes, rail="+3V3P", five=False):
    """Module side of the plug: power in, bus and RUN, the module's own supply and its controller."""
    s = Sheet("module_link", "BattHub %s - Plug, supply and controller" % what, base=1500, paper=("A2", 594, 420))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    LOCAL.update(("TS_MOD", "ADDR", "SWDIO", "SWCLK", "NRST", "LED", "BUS"))
    y = SY["PLUG4"]; J = "J1501"; s.IC("PLUG4", J, "FROM CORE", 60.96, 50.8 + y.hh0, {"+": "VBUS", "-": "GND", "BUS": "BUS_C", "RUN": "RUN_C"}, PLUG_M); Q = lambda nm: s.P(J, nm)
    _, m = s.lane(Q("+"), 1, "VBUS", [("w", 15.24), ("m", "f"), ("w", 15.24), ("m", "t"), ("w", 20.32), ("hl", "VBUS", "output")]); s.PW("PWR_FLAG", *m["f"])
    _, m = s.lane(Q("-"), 1, "GND", [("w", 2.54), ("m", "f"), ("w", 5.08), ("g", "GND")])
    _, m = s.lane(Q("BUS"), 1, "BUS_C", [("w", 12.7), res("1k", "BUS", "r1206"), ("w", 7.62), ("m", "z"), ("w", 17.78), ("m", "p"), ("w", 12.7), loc("BUS")])
    s.hang(m["p"], "BUS", [res("1M", rail), ("u", rail)], up=True); zb = m["z"]
    _, m = s.lane(Q("RUN"), 1, "RUN_C", [("w", 12.7), res("1k", "RUN", "r1206"), ("w", 33.02), ("m", "z"), ("w", 17.78), ("m", "c"), ("w", 17.78), ("m", "r"), ("w", 7.62), ("hl", "RUN", "output")])
    s.hang(m["z"], "RUN", [("s", "Z", s.ref("D"), "ESD 5V", "Diode_SMD:D_SOD-323", "GND"), ("g", "GND")]); s.hang(m["c"], "RUN", [cap("10n", "GND"), ("g", "GND")]); s.hang(m["r"], "RUN", [res("1M", "GND"), ("g", "GND")])
    s.hang(zb, "BUS", [("s", "DR", s.ref("D"), "ESD 5V", "Diode_SMD:D_SOD-323", "GND"), ("g", "GND")], up=True)
    # supply from the port, about 150 mA: 3.3 V directly, or 5 V and then 3.3 V
    y = SY["LM5165Y"]; U = "U1501"; vo = "+5V" if five else rail; s.IC("LM5165Y", U, "LM5165X" if five else "LM5165Y", 119.38, 152.4 + y.hh0, dict(VIN="A_IN", EN="A_IN", SS="A_SS", RT="GND", ILIM="GND", SW="A_SW", VOUT=vo, PGOOD="NC", HYS="NC", GND="GND"))
    P = lambda nm: s.P("U1501", nm)
    _, m = s.lane(P("VIN"), -1, "A_IN", [("w", 5.08), ("m", "e"), ("w", 10.16), ("m", "c"), ("w", 10.16), res("47R", "VBUS"), ("w", 5.08), ("hl", "VBUS", "output")])
    s.hang(m["c"], "A_IN", [cap("2u2 100V", "GND", "c1206"), ("g", "GND")], side="L"); s.W(m["e"], (m["e"][0], P("EN")[1]), P("EN"))
    s.lane(P("SS"), -1, "A_SS", [("w", 2.54), cap("33n", "GND")] + G)
    for nm in ("RT", "ILIM"): s.lane(P(nm), -1, "GND", G)
    _, m = s.lane(P("SW"), 1, "A_SW", [("w", 5.08), ("s", "L", s.ref("L"), "150u", "Inductor_SMD:L_Bourns_SRN8040TA", vo), ("w", 5.08), ("m", "o"), ("w", 10.16), ("m", "c"), ("w", 10.16), ("m", "f"), ("w", 10.16), ("u", vo)])
    s.W(P("VOUT"), (m["o"][0], P("VOUT")[1]), m["o"]); s.hang(m["c"], vo, [cap("22u", "GND", "c0805"), ("g", "GND")]); s.PW("PWR_FLAG", *m["f"]); bb.gnd_bottom(s, U, ["GND"])
    if five:
        y = SY["AP2112K"]; s.IC("AP2112K", "U1502", "AP2112K-3.3", 119.38, 251.46 + y.hh0, {"VIN": "+5V", "EN": "+5V", "VOUT": rail, "GND": "GND"}, "Package_TO_SOT_SMD:SOT-23-5"); P = lambda nm: s.P("U1502", nm)
        _, m = s.lane(P("VIN"), -1, "+5V", [("w", 5.08), ("m", "e"), ("w", 10.16), ("m", "c"), ("w", 10.16), ("u", "+5V")]); s.hang(m["c"], "+5V", [cap("1u", "GND"), ("g", "GND")]); s.W(m["e"], (m["e"][0], P("EN")[1]), P("EN"))
        _, m = s.lane(P("VOUT"), 1, rail, [("w", 7.62), ("m", "c"), ("w", 10.16), ("m", "f"), ("w", 10.16), ("u", rail)]); s.hang(m["c"], rail, [cap("4u7", "GND"), ("g", "GND")]); s.PW("PWR_FLAG", *m["f"]); bb.gnd_bottom(s, "U1502", ["GND"])
    # controller
    place_mcu(s, "U1503", part, 358.14, 71.12, use, rail)
    x0 = 490.22; yy = 182.88
    s.lane((x0, yy), -1, "TS_MOD", [("w", 5.08), loc("TS_MOD")]); s.hang((x0, yy), "TS_MOD", [res("10k 1%", rail), ("u", rail)], up=True); s.hang((x0, yy), "TS_MOD", [("s", "R", "RT1501", "10k NTC", FP["r0603"], "GND"), ("g", "GND")])
    s.lane((x0 + 45.72, yy), -1, "ADDR", [("w", 5.08), loc("ADDR")]); xj, yj = s.hang((x0 + 45.72, yy), "ADDR", [("w", 5.08)]); y = SY["SJ_OPEN"]; s.IC("SJ_OPEN", "JP1501", "ADDRESS +1", xj, yj + 2.54 + y.ht, {"A": "ADDR", "B": "GND"}, "Jumper:SolderJumper-2_P1.3mm_Open_TrianglePad1.0x1.5mm"); bb.gnd_bottom(s, "JP1501", ["B"])
    swd_led_reset(s, "J1503", 510.54, 81.28, rail)
    s.T("NOTES\n"
        "1. The same plug, bus and supply circuit is on every module. The lead has the same plug on both ends, wired 1 to 1.\n"
        "2. BUS is a one-wire serial line shared by all modules, on USART1 in single-wire mode (PB6). JP1501 gives a second module of the same kind its own address.\n"
        "3. RUN is high while the main switch is closed, and while the core switches the outputs off in order after that. The switches sheet cuts the outputs without firmware when it is low or its wire breaks.\n"
        "4. At start the outputs stay off until the core starts the sequence. If the core goes silent later, the module keeps them as they are, except where a note says otherwise. Its switches and its short-circuit cutoffs do not need the bus.\n"
        "5. U1501 supplies this module's own 3.3 V, about 150 mA. It runs only while the core feeds the port, so a module draws nothing in standby.\n"
        "   Fault lines without a resistor use the controller's internal pull-ups.\n" + notes, 30.48, 304.8)
    return s

def switches(what, cuts, notes, rail="+3V3P"):
    """The module's switch connector. Each switch cuts its output without firmware, and so does RUN. cuts: (title, switch net, request, enable, hard cut fitted)"""
    s = Sheet("switches", "BattHub %s - Switches" % what, base=1700, paper=("A2", 594, 420))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    LOCAL.add("SWRET"); jy = SY["SJ_OPEN"]; jfp = "Jumper:SolderJumper-2_P1.3mm_Open_TrianglePad1.0x1.5mm"; n_ = len(cuts)
    for i, (title, sw, rq, en, hard) in enumerate(cuts):
        x, y = 88.9 + 177.8 * (i % 3), 45.72 + 60.96 * (i // 3); gate = sw if hard else sw[:-2] + "_CUT"
        s.T(title, x - 25.4, y - 7.62); s.lane((x, y), -1, rq, [("w", 5.08), ("hl", rq, "input")])
        _, m = s.lane((x, y), 1, rq, [res("330R" if en == "M_EN" else "1k", en), ("w", 12.7), ("m", "d"), ("w", 33.02), ("hl", en, "output")])
        xd, yd = m["d"]; s.W((xd, yd), (xd, yd + 2.54)); s.PW("GND", xd, yd + 12.7)
        s.C("NFET_V_GR", s.ref("Q"), "BSS138W", xd, yd + 7.62, {"3": en, "2": "GND", "1": gate}, "Package_TO_SOT_SMD:SOT-323_SC-70", txt="auto")
        _, m = s.lane((xd + 5.08, yd + 7.62), 1, gate, [("w", 20.32), ("m", "j"), ("w", 22.86)] + ([("m", "z")] if not hard else [("hl", sw, "input")]))
        ref = "JP%d" % (1701 + i); xj, yj = m["j"]; yj += 5.08; s.W(m["j"], (xj, yj))
        s.IC("SJ_OPEN", ref, title + (" NO SWITCH" if hard else " HARD CUT"), xj, yj + 2.54 + jy.ht, {"A": gate, "B": "SWRET" if hard else sw}, jfp)
        if not hard: LOCAL.add(gate); s.hang(m["z"], gate, [res("10M", "GND"), ("g", "GND")])
        xb, yb = s.P(ref, "B"); s.W((xb, yb), (xb, yb + 5.08)); s.lane((xb, yb + 5.08), 1, "SWRET" if hard else sw, [("w", 7.62), loc("SWRET") if hard else ("hl", sw, "input")])
    # switch inputs
    for i, (title, sw, rq, en, hard) in enumerate(cuts):
        a = sw[:-2].replace("SW", "SWC", 1); LOCAL.add(a); x1, yy = 149.86 + 132.08 * (i % 3), 193.04 + 38.1 * (i // 3); s.T(title + " SWITCH", x1 - 76.2, yy - 12.7)
        s.lane((x1, yy), 1, a, [("w", 2.54), loc(a)])
        _, m = s.lane((x1, yy), -1, a, [("w", 2.54), res("47k", sw), ("w", 7.62), ("m", "d"), ("w", 15.24), ("m", "c"), ("w", 15.24), ("m", "r"), ("w", 7.62), ("hl", sw, "output")])
        s.hang(m["d"], sw, [("s", "Z", s.ref("D"), "ESD 5V", "Diode_SMD:D_SOD-323", "GND"), ("g", "GND")]); s.hang(m["c"], sw, [cap("100n", "GND"), ("g", "GND")]); s.hang(m["r"], sw, [res("1M", rail), ("u", rail)], up=True)
    # connector, and the FET that lets the switches work only while RUN is high
    nm = "SWCONN%d" % (n_ + 1)
    if nm not in SY: mkic(nm, prefix="J", lp=5.08, left=[(str(k + 1), "S%d" % (k + 1) if k < n_ else "RET") for k in range(n_ + 1)])
    y = SY[nm]; J = "J1701"; nets = {"S%d" % (k + 1): c[1][:-2].replace("SW", "SWC", 1) for k, c in enumerate(cuts)}; nets["RET"] = "SWRET"
    s.IC(nm, J, "SWITCHES", 546.1, 210.82 + y.hh0, nets, TB(n_ + 1, "2.54"))
    for p, net in nets.items(): s.lane(s.P(J, p), -1, net, [("w", 5.08), loc(net)])
    xq, yq = 101.6, 279.4; s.C("NFET_V_GR", s.ref("Q"), "BSS138W", xq, yq, {"3": "SWRET", "2": "GND", "1": "RUN"}, "Package_TO_SOT_SMD:SOT-323_SC-70"); s.PW("GND", xq, yq + 5.08); s.W((xq, yq - 5.08), (xq, yq - 10.16)); s.lane((xq, yq - 10.16), -1, "SWRET", [("w", 7.62), loc("SWRET")])
    s.lane((xq + 5.08, yq), 1, "RUN", [("w", 10.16), ("hl", "RUN", "input")])
    s.T("NOTES\n"
        "1. RQ_ = what the controller asks for. An output runs only when the controller asks for it, its switch is closed and RUN is high.\n"
        "2. A closed switch pulls its SW_N line low through SWRET. When it opens, or a wire breaks, the 1M pull-up raises SW_N and the FET holds the enable at 0 V. The controller cannot override that,\n"
        "   and it does not have to be running.\n"
        "3. SWRET is connected to ground only while RUN is high, so when RUN drops, it does the same as opening every switch here. Do not use another ground for the switches: it would bypass RUN.\n"
        "4. The outputs go off electronically. A real gap in the power path comes only from the master disconnect on the core.\n"
        "5. An output without a switch, controlled only digitally: bridge its NO SWITCH jumper. As built, an unused input keeps its output off.\n"
        "6. The 47k resistors and clamps keep a switch wire that touches pack voltage from reaching a controller pin.\n" + notes +
        "CHECK: BSS138W at 3.3 V gate drive through 1M, leakage of long switch wires.", 30.48, 312.42)
    return s

def pc_link(what, i2c=False):                               # USB-C and adjustable modules: plug for the computer they power
    s = Sheet("pc_link", "BattHub %s - Computer plug" % what, base=600, paper=("A2", 594, 420))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    if "CONN5_PC" not in SY: mkic("CONN5_PC", prefix="J", lp=40.64, left=[(str(i + 1), nm) for i, nm in enumerate(("SHUTDOWN", "HALTED", "FROM PC", "TO PC", "GND"))], minhw=20.32)
    y = SY["CONN5_PC"]; J = "J601"
    s.IC("CONN5_PC", J, "COMPUTER", 254.0 + y.hw, 50.8 + y.hh0, {"SHUTDOWN": "JSD", "HALTED": "JHL", "FROM PC": "JRX", "TO PC": "JTX", "GND": "GND"}, TB(5, "2.54")); P = lambda nm: s.P(J, nm)
    for pin, net, q, gate in (("SHUTDOWN", "JSD", "QSD", "PC_SHDN"), ("TO PC", "JTX", "QTX", "PC_TX")):      # open drain: can pull low, never drives high
        (xd, yd), _ = s.lane(P(pin), -1, net, [("w", 7.62), res("4k7", q, "r1206"), ("w", 15.24)])
        s.C("NFET_V_GR", s.ref("Q"), "2N7002", xd, yd + 7.62, {"3": q, "2": "GND", "1": gate}, FP["sot23"], txt="auto"); s.W((xd, yd), (xd, yd + 2.54)); s.PW("GND", xd, yd + 12.7)
        s.W((xd + 5.08, yd + 7.62), (xd + 7.62, yd + 7.62), (xd + 7.62, yd + 25.4)); _, m = s.lane((xd + 7.62, yd + 25.4), -1, gate, [("w", 25.4), ("m", "r"), ("w", 17.78), ("hl", gate, "input")])
        s.hang(m["r"], gate, [res("100k", "GND"), ("g", "GND")])
    for pin, net, out in (("HALTED", "JHL", "PC_HALTED"), ("FROM PC", "JRX", "PC_RX")):
        _, m = s.lane(P(pin), -1, net, [("w", 7.62), res("22k", out, "r1206"), ("w", 12.7), ("m", "r"), ("w", 17.78), ("m", "z"), ("w", 12.7), ("hl", out, "output")])
        s.hang(m["r"], out, [res("470k", "GND"), ("g", "GND")]); s.hang(m["z"], out, [("s", "Z", s.ref("D"), "ESD 5V", "Diode_SMD:D_SOD-323", "GND"), ("g", "GND")])
    s.lane(P("GND"), -1, "GND", [("w", 5.08), ("g", "GND")])
    if i2c:
        for i, net in enumerate(("SCL2", "SDA2", "OUT_FLT_N")):
            x = 391.16 + 45.72 * i; s.lane((x, 81.28), -1, net, [("w", 5.08), ("hl", net, "bidirectional")]); s.hang((x, 81.28), net, [res("4k7", "+3V3P"), ("u", "+3V3P")], up=True)
    s.T("NOTES\n"
        "1. J601 goes to the computer this module powers, for example a Raspberry Pi or a BeagleBone. All signals are 3.3 V. The same plug is on the USB-C and the adjustable module.\n"
        "2. TO PC and FROM PC are a serial link, 57600 baud or slower: pack voltage, current, cell voltages and faults go to the computer, and requests come back. The module passes them on over BUS.\n"
        "3. Clean shutdown: the request goes over the serial link, and SHUTDOWN is also pulled low for 1 s. Power is cut once the computer has halted, 30 s after the request at the latest.\n"
        "   It is sent when this output's switch opens, when RUN goes low, when the pack is nearly empty, or when the other computer asks for it.\n"
        "4. One computer can switch the other off, cleanly or at once if it hangs, and on again. An open switch still wins: no request can turn its output on.\n"
        "   To start a computer that was switched off by request, ask from the other one, or turn its switch off and on.\n"
        "5. How the module knows it has halted: HALTED goes high (Raspberry Pi: dtoverlay=gpio-poweroff), or FROM PC stays low for 2 s because the computer's 3.3 V is gone. With neither, it waits the full 30 s.\n"
        "6. Smallest wiring is three wires: FROM PC, TO PC and GND, with a small service on the computer. Without a service, a Raspberry Pi can use SHUTDOWN (dtoverlay=gpio-shutdown) and HALTED instead.\n"
        "7. FROM PC has never been high since the output started: no computer is plugged in, and the output is cut at once. For a computer without the serial link, a saved setting keeps the 30 s.\n"
        "8. The module never drives a line high, so it cannot feed a computer that is off through its pins. The computer's own pull-ups make the high level, so set PC_TX inverted (TXINV).\n"
        "9. 4k7, 22k and the clamps protect the controller against a wire that touches pack voltage. The computer itself is not protected against that.\n"
        "10. CHECK: pull-up strength on the computer's receive and shutdown pins, whether the BeagleBone's 3.3 V drops after a halt, edge speed at 57600 baud."
        + ("\n11. The pull-ups on the right belong to the output sheet's I2C and fault lines." if i2c else ""), 30.48, 279.4)
    return s

# --------------------------------------------------------------------------- screen
mkic("LMR38020", left=[("3", "VIN"), ("2", "EN"), ("4", "RT")], right=[("7", "BOOT"), ("8", "SW"), ("5", "FB"), ("6", "PG")], bottom=[(["1", "9"], "GND")])
mkic("CONN4S", prefix="J", left=[("1", "5V"), ("2", "FROM_SCREEN"), ("3", "TO_SCREEN"), ("4", "GND")])

def buck33(s, U, x, y0, vin, en, raw):                      # 3.37 V, up to 2 A, from the pack bus
    L = lambda ref, nm, net, items: s.lane(s.P(ref, nm), -1, net, items)
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]; y = SY["LMR38020"]
    s.IC("LMR38020", U, "LMR38020S", x, y0 + y.hh0, {"VIN": vin, "EN": en, "RT": "RT33", "BOOT": "BT33", "SW": "SW33", "FB": "FB33", "PG": "NC", "GND": "GND"}, "Package_SO:TI_SO-PowerPAD-8_ThermalVias")
    _, m = L(U, "VIN", vin, [("w", 15.24), ("m", "a"), ("w", 15.24), ("m", "b"), ("w", 15.24), ("m", "c"), ("w", 7.62), ("hl", vin, "input") if vin not in LOCAL else loc(vin)])
    for k, v, f in (("a", "100n 100V", "c0603"), ("b", "4u7 100V", "c1210"), ("c", "4u7 100V", "c1210")): s.hang(m[k], vin, [cap(v, "GND", f), ("g", "GND")], up=True)
    L(U, "EN", en, [("w", 12.7), ("hl", en, "input")]); L(U, "RT", "RT33", [("w", 2.54), res("64k9", "GND")] + G)
    xs, ys = s.P(U, "SW"); xb = xs + 15.24; yb = s.P(U, "BOOT")[1]
    s.lane((xs, yb), 1, "BT33", [("w", 3.81), cap("100n", "SW33"), ("w", 3.81)]); s.W((xb, yb), (xb, ys)); s.W((xs, ys), (xb, ys))
    _, m = s.lane((xb, ys), 1, "SW33", [("w", 2.54), ("s", "L", s.ref("L"), "15u 3.5A", "Inductor_SMD:L_Bourns_SRP7028A_7.3x6.6mm", raw), ("w", 5.08), ("m", "f"), ("w", 12.7), ("m", "o0"), ("w", 15.24), ("m", "o1"), ("w", 15.24), ("m", "o2"), ("w", 7.62), ("hl", raw, "output") if raw not in LOCAL else loc(raw)])
    for i in range(3): s.hang(m["o%d" % i], raw, [cap("47u 10V", "GND", "c1206"), ("g", "GND")], up=True)
    xf = m["f"][0]; yf = s.P(U, "FB")[1]; s.hang(m["f"], raw, [res("100k", "FB33"), ("w", yf - ys - 7.62)]) if yf - ys > 7.62 else None
    s.W(s.P(U, "FB"), (xf, yf)); s.hang((xf, yf), "FB33", [res("42k2", "GND"), ("g", "GND")]); bb.gnd_bottom(s, U, ["GND"])

def screen():
    s = Sheet("screen", "BattHub low-voltage module - Screen", base=1200, paper=("A2", 594, 420))
    L = lambda ref, nm, net, items: s.lane(s.P(ref, nm), -1, net, items)
    R = lambda ref, nm, net, items: s.lane(s.P(ref, nm), 1, net, items)
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    # current-limited, latching switch for the screen
    y = SY["TPS2553F"]; u = "U1201"; x, yy = 294.64, 60.96
    s.IC("TPS2553F", u, "TPS2553-1", x, yy + y.hh0, {"IN": "+5V", "EN": "EN_SCR", "ILIM": "IL_SCR", "OUT": "OUT_SCR", "FAULT": "FLT_SCR", "GND": "GND"}, FP["sot236"])
    _, m = L(u, "IN", "+5V", [("w", 12.7), ("m", "c"), ("w", 10.16), ("u", "+5V")]); s.hang(m["c"], "+5V", [cap("1u", "GND"), ("g", "GND")], up=True)
    _, m = L(u, "EN", "EN_SCR", [("w", 27.94), ("m", "r"), ("w", 10.16), ("hl", "EN_SCR", "input")]); s.hang(m["r"], "EN_SCR", [res("100k", "GND"), ("g", "GND")])
    L(u, "ILIM", "IL_SCR", [("w", 2.54), res("32k4", "GND")] + G)
    _, m = R(u, "OUT", "OUT_SCR", [("w", 10.16), ("m", "c"), ("w", 20.32), loc("OUT_SCR")]); s.hang(m["c"], "OUT_SCR", [cap("22u", "GND", "c0805"), ("g", "GND")], up=True)
    R(u, "FAULT", "FLT_SCR", [("w", 5.08), ("hl", "FLT_SCR", "output")]); bb.gnd_bottom(s, u, ["GND"])
    s.lane((419.1, 109.22), -1, "FLT_SCR", [("w", 2.54), ("hl", "FLT_SCR", "output")]); s.hang((419.1, 109.22), "FLT_SCR", [res("100k", "+3V3P"), ("u", "+3V3P")], up=True)
    # screen connector
    y = SY["CONN4S"]; J = "J1220"; s.IC("CONN4S", J, "SCREEN", 530.86, 195.58 + y.hh0, {"5V": "OUT_SCR", "FROM_SCREEN": "SCR_C2", "TO_SCREEN": "SCR_C3", "GND": "GND"}, "Connector_Molex:Molex_PicoBlade_53048-0410_1x04_P1.25mm_Horizontal")
    L(J, "5V", "OUT_SCR", [("w", 5.08), loc("OUT_SCR")]); L(J, "GND", "GND", G)
    _, m = L(J, "FROM_SCREEN", "SCR_C2", [("w", 2.54), ("s", "R", s.ref("R"), "10k", FP["r1206"], "SCR_RX"), ("w", 12.7), ("m", "z"), ("w", 40.64), ("m", "r"), ("w", 5.08), ("hl", "SCR_RX", "output")])
    s.hang(m["r"], "SCR_RX", [res("100k", "+3V3P"), ("u", "+3V3P")], up=True); s.hang((m["z"][0], m["z"][1]), "SCR_RX", [("s", "DR", s.ref("D"), "ESD 5V", "Diode_SMD:D_SOD-323", "GND"), ("g", "GND")], up=True)
    _, m = L(J, "TO_SCREEN", "SCR_C3", [("w", 2.54), ("s", "R", s.ref("R"), "10k", FP["r1206"], "SCR_TX"), ("w", 12.7), ("m", "z"), ("w", 12.7), ("hl", "SCR_TX", "input")])
    s.hang(m["z"], "SCR_TX", [("s", "Z", s.ref("D"), "ESD 5V", "Diode_SMD:D_SOD-323", "GND"), ("g", "GND")])
    s.T("NOTES\n"
        "1. U1201: about 0.8 A for the screen (32k4). It limits the current at once, and switches off and stays off after about 7.5 ms without firmware. Turning EN_SCR off and on resets it.\n"
        "2. The 100k on EN_SCR keeps the screen off while the controller is in reset. The screen follows the main switch and has no switch of its own.\n"
        "3. The spare 5 V and 3.3 V outputs were dropped to save cost and area. A second adjustable module makes either voltage if one is needed later.\n"
        "4. J1220 is for an ESP32-2432S028R screen (5 V supply, 3.3 V signals, not 5 V tolerant). Take 5 V and GND to its P1 connector, but the two signals\n"
        "   to its CN1 connector: J1220 pin 2 to IO22 (screen sends), J1220 pin 3 to IO27 (screen receives). The RX pin on P1 is also driven by the\n"
        "   screen's own USB chip. Version: the one with two USB ports has inverted colours (firmware setting). Check IO22 on the actual screen: some batches leave it open on CN1, and it is also on P3.\n"
        "5. The screen only displays and asks. Every protection and switch input works with the screen missing or crashed. Firmware keeps SCR_TX low\n"
        "   while the screen is off, and an 'on' request works only while that output's own switch is on (or its jumper on the switches sheet is bridged).\n"
        "6. The 10k resistors and clamps protect the controller if a signal wire touches pack voltage (54.6 V).\n"
        "7. CHECK: screen model and its peak current.", 30.48, 238.76)
    return s

def rail_cutoff():
    s = Sheet("rail_cutoff", "BattHub low-voltage module - Overvoltage cutoff", base=1300, paper=("A2", 594, 420))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    # shared reference
    _, m = s.lane((431.8, 40.64), 1, "+3V3P", [("w", 5.08), res("4k7", "OVREF"), ("w", 12.7), ("m", "z"), ("w", 15.24), loc("OVREF")]); s.W((431.8, 40.64), (431.8, 35.56)); s.PW("+3V3P", 431.8, 35.56)
    s.hang(m["z"], "OVREF", [("s", "Z", s.ref("D"), "LM4041 1.225V", FP["sot23"], "GND"), ("g", "GND")], side="L")
    for k, raw, out, fet, tvs, top, y0, vs, u, uc in (("5", "V5RAW", "+5V", "BSC040N10NS5", "SMDJ6.0A", "37k4 1%", 50.8, "V5RAW", "U1301", "U1302"),):
        N = lambda n_: n_ + k
        g, ok, sn, rf, vsn, bst, pu = N("OVG"), N("OVOK"), N("OVSN"), N("OVRF"), N("OVVS"), N("OVBST"), N("OVPU"); xq = 139.7
        _, m = s.lane((50.8, y0), 1, raw, [("w", 22.86), ("m", "t"), ("w", xq - 5.08 - 73.66)]); s.HL(raw, "input", 50.8, y0, 180)
        s.hang(m["t"], raw, [("s", "DR", s.ref("D"), tvs, FP["smc"], "GND"), ("g", "GND")])
        s.C("NFET_H_DS", s.ref("Q"), fet, xq, y0, {"3": raw, "2": out, "1": g})
        s.W((xq, y0 + 5.08), (xq, y0 + 10.16)); s.lane((xq, y0 + 10.16), -1, g, [("w", 7.62), loc(g)])
        endl = [("m", "f"), ("w", 12.7), ("u", "+5V")]
        _, m = s.lane((xq + 5.08, y0), 1, out, [("w", 15.24), ("m", "c"), ("w", 20.32)] + endl); s.hang(m["c"], out, [cap("22u 10V", "GND", "c1206"), ("g", "GND")])
        if out == "+5V": s.PW("PWR_FLAG", *m["f"])
        # gate driver
        y = SY["TPS48111"]; yi = y0 + 25.4
        s.IC("TPS48111", u, "TPS48111L", 139.7, yi + y.hh0, {"VS": vsn, "CS+": vsn, "CS-": vsn, "ISCP": vsn, "EN/UVLO": ok, "INP": ok, "INP_G": "GND", "DIODE": "GND", "PU": pu, "PD": g, "BST": bst, "SRC": out, "G": "NC",
             "FLT_I": "NC", "FLT_T": "NC", "TMR": "GND", "IWRN": "GND", "IMON": "GND", "GND": "GND"}, "BattHub:VSSOP-19_DGX")
        P = lambda nm: s.P(u, nm); xv = P("VS")[0] - 7.62
        end = [("hl", raw, "input")] if vs == raw else [("u", "+5V")]
        _, m = s.lane(P("VS"), -1, vsn, [("w", 7.62), ("w", 7.62), ("m", "c"), ("w", 12.7), res("10R", vs), ("w", 5.08)] + end); s.hang(m["c"], vsn, [cap("1u 100V", "GND", "c0805"), ("g", "GND")], up=True)
        for nm in ("CS+", "CS-", "ISCP"): s.W(P(nm), (xv, P(nm)[1]))
        ys_ = [P(nm)[1] for nm in ("VS", "CS+", "CS-", "ISCP")]
        for p, q in zip(ys_, ys_[1:]): s.W((xv, p), (xv, q))
        s.lane(P("INP"), -1, ok, [("w", 15.24), loc(ok)]); s.lane(P("EN/UVLO"), -1, ok, [("w", 15.24), loc(ok)])
        for nm in ("INP_G", "DIODE"): s.lane(P(nm), -1, "GND", G)
        for nm in ("TMR", "IWRN", "IMON"): s.lane(P(nm), 1, "GND", G)
        o = lambda: [("u", "+5V")]
        s.lane(P("PU"), 1, pu, [("w", 2.54), res("10R", g), ("w", 5.08), loc(g)]); s.lane(P("PD"), 1, g, [("w", 5.08), loc(g)])
        s.lane(P("BST"), 1, bst, [("w", 2.54), cap("220n 25V", out), ("w", 12.7)] + o()); s.lane(P("SRC"), 1, out, [("w", 27.94)] + o()); bb.gnd_bottom(s, u, ["GND"])
        # comparator, latched by the diode from its reference input to its output
        y = SY["TLV3201"]; yc = y0 + 55.88
        s.IC("TLV3201", uc, "TLV3201", 431.8, yc + y.hh0, {"IN+": rf, "IN-": sn, "OUT": ok, "VCC": "+3V3P", "GND": "GND"}, "Package_TO_SOT_SMD:SOT-23-5"); C_ = lambda nm: s.P(uc, nm)
        _, m = s.lane(C_("IN+"), -1, rf, [("w", 12.7), ("m", "d"), ("w", 12.7), res("10k", "OVREF"), ("w", 5.08), loc("OVREF")])
        xd, yd = s.hang(m["d"], rf, [("w", 2.54), ("s", "D", s.ref("D"), "BAT54", FP["sod123"], ok)], up=True); s.lane((xd, yd), -1, ok, [("w", 5.08), loc(ok)])
        _, m = s.lane(C_("IN-"), -1, sn, [("w", 7.62), ("m", "c"), ("w", 17.78), ("m", "r"), ("w", 12.7), res(top, raw), ("w", 5.08), ("hl", raw, "input")])
        s.hang(m["c"], sn, [cap("100p", "GND"), ("g", "GND")]); s.hang(m["r"], sn, [res("10k 1%", "GND"), ("g", "GND")])
        xc, yv = C_("VCC"); s.W((xc, yv), (xc, yv - 5.08)); _, m = s.lane((xc, yv - 5.08), 1, "+3V3P", [("w", 12.7), ("m", "k"), ("w", 12.7), ("u", "+3V3P")]); s.hang(m["k"], "+3V3P", [cap("100n", "GND"), ("g", "GND")], up=True)
        _, m = s.lane(C_("OUT"), 1, ok, [("w", 12.7), ("m", "p"), ("w", 15.24), ("m", "f"), ("w", 12.7), loc(ok)]); s.hang(m["p"], ok, [res("100k", "GND"), ("g", "GND")])
        xf, yf = s.hang(m["f"], ok, [("w", 5.08), ("s", "DR", s.ref("D"), "BAT54", FP["sod123"], "OUT_FLT_N"), ("w", 2.54)]); s.lane((xf, yf), 1, "OUT_FLT_N", [("w", 7.62), ("hl", "OUT_FLT_N", "output")]); bb.gnd_bottom(s, uc, ["GND"])
    s.T("NOTES\n"
        "1. If the 5 V converter fails shorted, its output heads for pack voltage. The comparator opens the series FET within about 2 to 3 us (calculated),\n"
        "   above 5.8 V. No firmware is involved.\n"
        "2. The loads then see a short peak of about 6.5 V (calculated from L, C and 54.6 V in). Measure this on the bench.\n"
        "3. The cutoff latches: the BAT54 pulls the comparator's reference low. It resets only when the converter has been off and its output is near zero.\n"
        "4. The TVS holds the converter's own output near 10 V until the cell monitor or F1 cuts the pack current. So a failed converter normally turns the whole board off.\n"
        "   OUT_FLT_N stays low, and firmware must stop retrying after a few attempts. The board then needs repair.\n"
        "5. U1301 is used only as a gate driver: its current sensing is tied off.\n"
        "6. Everything here runs from +3V3P, so it draws nothing in standby. Without it, the FET is off.\n"
        "7. CHECK: peak voltages, tied-off CS pins of the TPS48111 with TI, trip points against load steps, leakage of the TVS at 5.0 V.", 30.48, 345.44)
    return s

def pack_switch(s, k, uref, jref, title, jfp, en):          # protected high-side switch for pack voltage; k = prefix of its nets
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    LOCAL.update(k + n_ for n_ in ("SNS", "G1", "G2", "OUT"))
    # power path: shunt, FET, output
    PY, xq = 50.8, 254.0
    (x1, _), m = s.lane((152.4, PY), 1, "VBUS", [("w", 10.16), res("1m 3W", k + "SNS", "r2512"), ("w", 12.7), ("m", "p"), ("w", 20.32), ("m", "l"), ("w", xq - 5.08 - 152.4 - 50.8)])
    s.HL("VBUS", "input", 152.4, PY, 180)
    s.W(m["l"], (m["l"][0], PY - 7.62)); s.HL(k + "SNS", "passive", m["l"][0], PY - 7.62, 90)
    s.C("NFET_H_DS", s.ref("Q"), "BSC040N10NS5", xq, PY, {"3": k + "SNS", "2": k + "OUT", "1": k + "G1"})
    s.W((xq, PY + 5.08), (xq, PY + 10.16)); s.lane((xq, PY + 10.16), -1, k + "G1", [("w", 10.16), loc(k + "G1")])
    (xe, _), m2 = s.lane((xq + 5.08, PY), 1, k + "OUT", [("w", 12.7), ("m", "l"), ("w", 12.7), ("m", "p"), ("w", 15.24), ("m", "tvs"), ("w", 25.4), ("m", "v"), ("w", 53.34)])
    s.W(m2["l"], (m2["l"][0], PY - 7.62)); s.HL(k + "OUT", "passive", m2["l"][0], PY - 7.62, 90)
    s.hang(m2["tvs"], k + "OUT", [("s", "DR", s.ref("D"), "SMDJ58A", FP["smc"], "GND"), ("g", "GND")])
    xm, ym = s.hang(m2["v"], k + "OUT", [res("100k", k + "_VMON")]); s.lane((xm, ym), 1, k + "_VMON", [("w", 15.24), ("hl", k + "_VMON", "output")]); s.hang((xm, ym), k + "_VMON", [res("5k6", "GND"), ("g", "GND")])
    s.C("CONN2", jref, title, xe + 5.08, PY, {"1": k + "OUT", "2": "GND"}, jfp)
    s.W((xe, PY + 2.54), (xe - 2.54, PY + 2.54), (xe - 2.54, PY + 5.08)); s.PW("GND", xe - 2.54, PY + 5.08)
    # precharge path
    yp = PY + 33.02; s.W(m["p"], (m["p"][0], yp))
    s.lane((m["p"][0], yp), 1, k + "SNS", [("w", 5.08), res("100R 3W", k + "P1", "r2512"), ("w", 12.7), res("100R 3W", k + "P2", "r2512"), ("w", xq - 5.08 - m["p"][0] - 33.02)])
    s.C("NFET_H_DS", s.ref("Q"), "BSC0805LS", xq, yp, {"3": k + "P2", "2": k + "OUT", "1": k + "G2"})
    s.W((xq, yp + 5.08), (xq, yp + 10.16)); s.lane((xq, yp + 10.16), -1, k + "G2", [("w", 10.16), loc(k + "G2")])
    s.W((xq + 5.08, yp), (m2["p"][0], yp), m2["p"])
    # driver
    U, y = uref, SY["TPS48111"]; y0 = 121.92
    s.IC("TPS48111", U, "TPS48111L", 215.9, y0 + y.hh0, {"VS": k + "VS", "CS+": k + "CSP", "CS-": k + "SNS", "ISCP": k + "ISC", "EN/UVLO": en, "INP": k + "_ON", "INP_G": k + "PIN", "DIODE": "GND",
         "PU": k + "PU", "PD": k + "G1", "BST": k + "BST", "SRC": k + "OUT", "G": k + "G2", "FLT_I": "M_FAULT", "FLT_T": "M_FAULT", "TMR": k + "TMR", "IWRN": k + "IW", "IMON": "GND", "GND": "GND"}, "BattHub:VSSOP-19_DGX")
    L = lambda nm, net, items: s.lane(s.P(U, nm), -1, net, items)
    R = lambda nm, net, items: s.lane(s.P(U, nm), 1, net, items)
    _, m = L("VS", k + "VS", [("w", 20.32), ("m", "c"), ("w", 7.62), res("10R", "VBUS"), ("w", 5.08), ("hl", "VBUS", "input")]); s.hang(m["c"], k + "VS", [cap("1u 100V", "GND", "c0805"), ("g", "GND")], up=True)
    L("CS+", k + "CSP", [("w", 2.54), res("100R", "VBUS"), ("w", 5.08), ("hl", "VBUS", "input")]); L("CS-", k + "SNS", [("w", 5.08), loc(k + "SNS")])
    L("ISCP", k + "ISC", [("w", 2.54), res("3k4", k + "SNS"), ("w", 5.08), loc(k + "SNS")])
    _, m = L("EN/UVLO", en, [("w", 78.74), ("m", "r"), ("w", 7.62), loc(en) if en in LOCAL else ("hl", en, "input")]); s.hang(m["r"], en, [res("100k", "GND"), ("g", "GND")])
    _, m = L("INP", k + "_ON", [("w", 58.42), ("m", "r"), ("w", 5.08), ("hl", k + "_ON", "input")]); s.hang(m["r"], k + "_ON", [res("100k", "GND"), ("g", "GND")])
    _, m = L("INP_G", k + "PIN", [("w", 7.62), ("m", "z"), ("w", 12.7), ("m", "r"), ("w", 5.08), cap("4u7", k + "_PRE", "c0805"), ("w", 5.08), ("hl", k + "_PRE", "input")])
    s.hang(m["z"], k + "PIN", [("s", "DR", s.ref("D"), "BAT54", FP["sod123"], "GND"), ("g", "GND")]); s.hang(m["r"], k + "PIN", [res("100k", "GND"), ("g", "GND")])
    L("DIODE", "GND", G)
    R("PU", k + "PU", [("w", 2.54), res("10R", k + "G1"), ("w", 5.08), loc(k + "G1")]); R("PD", k + "G1", [("w", 5.08), loc(k + "G1")])
    R("BST", k + "BST", [("w", 2.54), cap("220n 25V", k + "OUT"), ("w", 5.08), loc(k + "OUT")]); R("SRC", k + "OUT", [("w", 5.08), loc(k + "OUT")]); R("G", k + "G2", [("w", 5.08), loc(k + "G2")])
    _, m = R("FLT_I", "M_FAULT", [("w", 5.08), ("m", "j"), ("w", 10.16), ("hl", "M_FAULT", "output")]); s.W(s.P(U, "FLT_T"), (m["j"][0], s.P(U, "FLT_T")[1]), m["j"])
    _, m = R("TMR", k + "TMR", [("w", 22.86), ("m", "a"), ("w", 15.24), ("m", "b")]); s.hang(m["a"], k + "TMR", [cap("1u", "GND"), ("g", "GND")]); s.hang(m["b"], k + "TMR", [res("100k", "GND"), ("g", "GND")])
    R("IWRN", k + "IW", [("w", 2.54), res("33k2", "GND")] + G); R("IMON", "GND", G)
    bb.gnd_bottom(s, U, ["GND"])
def claw():
    s = Sheet("claw", "BattHub pass-through module - Protected battery output", base=800, paper=("A2", 594, 420))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    LOCAL.add("MOT_EN")
    pack_switch(s, "M", "U801", "J801", "CLAW", TB(2, "5.08"), "MOT_EN")
    # lockout comparator, powered by the enable signal itself
    y = SY["TLV3201"]; yc0 = 254.0
    s.IC("TLV3201", "U802", "TLV3201", 254.0, yc0 + y.hh0, {"IN+": "LK_IN", "IN-": "LK_SNS", "OUT": "MOT_EN", "VCC": "M_EN", "GND": "GND"}, "Package_TO_SOT_SMD:SOT-23-5")
    Q = lambda nm: s.P("U802", nm)
    _, m = s.lane(Q("IN+"), -1, "LK_IN", [("w", 7.62), ("m", "a"), ("w", 12.7), res("10k 0.1%", "LK_REF"), ("w", 66.04), ("m", "z"), ("w", 15.24), res("10k", "M_EN"), ("w", 15.24), ("m", "p"), ("w", 12.7), ("hl", "M_EN", "input")])
    xa, ya = s.hang(m["a"], "LK_IN", [("w", 5.08), res("1M", "MOT_EN")], up=True); s.lane((xa, ya), -1, "MOT_EN", [("w", 5.08), loc("MOT_EN")])
    s.hang(m["z"], "LK_REF", [("s", "Z", s.ref("D"), "LM4041 1.225V", FP["sot23"], "GND"), ("g", "GND")], side="L")
    s.hang(m["p"], "M_EN", [res("10k", "GND"), ("g", "GND")], side="L")
    _, m = s.lane(Q("IN-"), -1, "LK_SNS", [("w", 7.62), ("m", "c"), ("w", 17.78), ("m", "d"), ("w", 12.7), res("1M 0.1%", "VBUS"), ("w", 5.08), ("hl", "VBUS", "input")])
    s.hang(m["c"], "LK_SNS", [cap("2n2", "GND"), ("g", "GND")]); s.hang(m["d"], "LK_SNS", [res("41k2 0.1%", "GND"), ("g", "GND")])
    xj, yj = s.hang((m["d"][0] - 7.62, m["d"][1]), "LK_SNS", [("w", 27.94)]); jy = SY["SJ_OPEN"]; s.IC("SJ_OPEN", "JP801", "LOCKOUT OFF", xj, yj + 2.54 + jy.ht, {"A": "LK_SNS", "B": "GND"}, "Jumper:SolderJumper-2_P1.3mm_Open_TrianglePad1.0x1.5mm"); bb.gnd_bottom(s, "JP801", ["B"])
    xc, yc = Q("VCC"); s.W((xc, yc), (xc, yc - 5.08))
    _, m = s.lane((xc, yc - 5.08), 1, "M_EN", [("w", 10.16), ("m", "k"), ("w", 17.78), ("hl", "M_EN", "input")])
    s.hang(m["k"], "M_EN", [cap("100n", "GND"), ("g", "GND")], up=True)
    s.lane(Q("OUT"), 1, "MOT_EN", [("w", 12.7), loc("MOT_EN")])
    bb.gnd_bottom(s, "U802", ["GND"])
    # brake: a comparator with its own supply and reference, so it also works with the claw switched off; the controller can brake earlier
    LOCAL.update(("BRAKE", "BRK_HW", "LK_SNS")); s.lane((xj, yj - 7.62), -1, "LK_SNS", [("w", 5.08), loc("LK_SNS")]); brake_chopper(s, "MOUT", "5k6")
    y = SY["TLV3201"]; s.IC("TLV3201", "U804", "TLV3201", 487.68, 264.16 + y.hh0, {"IN+": "LK_SNS", "IN-": "BK_REF", "OUT": "BRK_HW", "VCC": "+3V3P", "GND": "GND"}, "Package_TO_SOT_SMD:SOT-23-5")
    B = lambda nm: s.P("U804", nm); s.lane(B("IN+"), -1, "LK_SNS", [("w", 5.08), loc("LK_SNS")])
    _, m = s.lane(B("IN-"), -1, "BK_REF", [("w", 27.94), ("m", "h"), ("w", 15.24), ("m", "d"), ("w", 10.16), res("1k82 0.1%", "BK_Z"), ("w", 7.62), ("m", "z"), ("w", 15.24), res("3k3", "+3V3P"), ("w", 5.08), ("u", "+3V3P")])
    s.hang(m["d"], "BK_REF", [res("100k 0.1%", "GND"), ("g", "GND")], side="L"); s.hang(m["z"], "BK_Z", [("s", "Z", s.ref("D"), "LM4041 1.225V", FP["sot23"], "GND"), ("g", "GND")], side="L")
    xd, yd = s.hang(m["h"], "BK_REF", [res("133k", "BK_H")], side="L"); s.W((xd, yd), (xd, yd + 2.54)); s.PW("GND", xd, yd + 12.7)
    s.C("NFET_V_GR", s.ref("Q"), "BSS138W", xd, yd + 7.62, {"3": "BK_H", "2": "GND", "1": "BRK_HW"}, "Package_TO_SOT_SMD:SOT-323_SC-70", txt="auto"); s.lane((xd + 5.08, yd + 7.62), 1, "BRK_HW", [("w", 10.16), loc("BRK_HW")])
    xc, yc = B("VCC"); s.W((xc, yc), (xc, yc - 5.08)); _, m = s.lane((xc, yc - 5.08), 1, "+3V3P", [("w", 12.7), ("m", "k"), ("w", 12.7), ("u", "+3V3P")]); s.hang(m["k"], "+3V3P", [cap("100n", "GND"), ("g", "GND")], up=True)
    s.lane(B("OUT"), 1, "BRK_HW", [("w", 7.62), loc("BRK_HW")]); bb.gnd_bottom(s, "U804", ["GND"])
    for q, (net, tag) in enumerate((("BRK_HW", loc("BRK_HW")), ("BR_RQ", ("hl", "BR_RQ", "input")))):
        xo, yo = 543.56, 279.4 + 12.7 * q; s.lane((xo, yo), 1, "BRAKE", [("w", 5.08), loc("BRAKE")]); s.lane((xo, yo), -1, "BRAKE", [("w", 2.54), ("s", "DR", s.ref("D"), "BAT54", FP["sod123"], net), ("w", 5.08), tag])
    s.lane((528.32, 309.88), -1, "BRAKE", [("w", 5.08), loc("BRAKE")]); s.lane((528.32, 309.88), 1, "BRAKE", [("w", 2.54), res("10k", "GND")] + G)
    s.T("NOTES\n"
        "1. Switched, protected pack voltage for the claw (RoboClaw 2x7A): 15 A continuous, 30 A for a moment. One FET, so braking current returns to VBUS through\n"
        "   its body diode even when the switch is off.\n"
        "2. Short circuit: U801 opens Q801 in about 1.2 us once R801 carries more than 60 A (set by the 3k4 on ISCP). No firmware is involved.\n"
        "   Overload: above about 36 A for about 15 ms. Both latch off (100k across the timer capacitor) until M_ON is toggled. M_FAULT goes low.\n"
        "3. Turn-on: M_EN, then M_PRE charges the claw's capacitors through 200 ohm, then M_ON closes Q801. Firmware checks M_VMON before M_ON and does not\n"
        "   turn on into a short. The 4u7 on M_PRE ends the precharge after about 0.6 s by itself, so a short cannot cook the 100R resistors.\n"
        "4. Lockout, no firmware: U802 lets the switch turn on only below 31.5 V. It releases again below 30.7 V. Calculated spread is about 0.4 V.\n"
        "   A full 7S pack is 29.4 V, a full 8S pack is 33.6 V, and the RoboClaw's limit is 34 V.\n"
        "5. Other loads: bridge JP801 to switch the lockout off. The output then follows the pack, up to 54.6 V. For another limit V, change the 41k2 to\n"
        "   1M x 1.246 / (V - 1.246). With JP801 bridged, never connect the RoboClaw on 8S or more. Every part on this sheet is rated for a full 13S pack.\n"
        "6. A partly empty 8S pack can be below 31.5 V. Firmware must also keep M_EN low when the cell monitor counts 8 or more cells, unless its\n"
        "   lockout setting is off too.\n"
        "7. Set the RoboClaw's maximum battery voltage below the lockout: 31 V on 7S, 18.5 V on 4S. The robot's software limits duty to 12 V / pack voltage.\n"
        "8. U802 is powered by M_EN itself. Without M_EN, or with the reference not yet up, the switch stays off.\n"
        "9. The SMDJ58A clamps the output below ground when the wiring inductance kicks after a cutoff, and clips spikes. It does not protect the RoboClaw from overvoltage.\n"
        "10. Brake resistor on J802, for when the pack cannot take the braking energy: a bench supply runs the loads, the pack is full, or its FETs are open. Without firmware, U804\n"
        "   puts the resistor across the output above 30.4 V and releases it below 30.0 V, spread about 0.2 V. It works with the claw switched off too. Below the lockout, above a full 7S pack.\n"
        "   Firmware brakes earlier through BR_RQ: 1.5 V above a bench supply, 1 V above the full pack voltage. The core sends that level. Without it only the 30.4 V level is left.\n"
        "11. Resistor: 2.2 ohm, 50 W, wirewound, bolted to the chassis: 14 A / 420 W at 30.4 V, in short pulses. The 4u7 at U803 ends any single pulse after about 0.8 s. Firmware keeps the\n"
        "   average below 50 W. Shorted resistor: U801 opens. BR_SNS near zero with the brake off and the output on = resistor missing or wire broken.\n"
        "12. JP801 bridged also switches the 30.4 V brake off, so a higher pack cannot heat the resistor. Leave J802 empty when no resistor is needed. Its plug has 3 ways with the middle one unused, so it cannot be swapped with the claw's.\n"
        "13. CHECK: Kelvin connections to R801, pulse rating of the 100R resistors and the brake resistor, the RoboClaw's input capacitance, footprint of U801 (19 pins, no pin 16),\n"
        "   L and A suffixes of the TPS48111, copper for 15 A, U804's reaction time against the bus capacitance.", 30.48, 337.82)
    return s

# LM74800-Q1, DRR 12-pin WSON. Pin numbers from the datasheet pin table (SNOSDB4). The pad is RTN and must stay floating: never tie it to GND.
mkic("LM74800", left=[("2", "A"), ("1", "DGATE"), ("12", "C"), ("10", "VS"), ("3", "VSNS"), ("11", "CAP"), ("13", "RTN", "nc")], right=[("8", "HGATE"), ("9", "OUT"), ("4", "SW"), ("5", "OV"), ("6", "EN/UVLO")], bottom=[("7", "GND")], minhw=12.7)
def ext_supply():                                          # bench supply in, and the switchover between it and the pack
    s = Sheet("ext_supply", "BattHub core - Bench supply input and switchover", base=1900, paper=("A2", 594, 420))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    L = lambda ref, nm, net, items: s.lane(s.P(ref, nm), -1, net, items)
    R = lambda ref, nm, net, items: s.lane(s.P(ref, nm), 1, net, items)
    LOCAL.update(("DCJ", "DCM", "DCDG", "DCHG", "DCEN", "DCD", "SSNS", "SCOM", "SG", "Q3_ON", "Q3G"))
    down = lambda x, y, net: (s.W((x, y + 5.08), (x, y + 10.16)), s.lane((x, y + 10.16), 1, net, [("w", 5.08), loc(net)]))
    # 1. jack, fuse, ideal diode and load switch
    PY = 50.8; y = SY["CONN2R"]; s.IC("CONN2R", "J1901", "BENCH SUPPLY 12-28V", 45.72, PY - 2.54 + y.hh0, {"+": "DCIN_J", "-": "GND"}, TB(2, "5.08"))
    xp, yp = s.P("J1901", "+"); s.lane(s.P("J1901", "-"), 1, "GND", G)
    (x1, _), m = s.lane((xp, yp), 1, "DCIN_J", [("w", 12.7), ("s", "F", "F1901", "15A 58V", "Fuse:Fuseholder_Blade_Mini_Keystone_3568", "DCJ"), ("w", 10.16), ("m", "t"), ("w", 17.78), ("m", "d"), ("w", 15.24), ("m", "l"), ("w", 17.78)])
    s.hang(m["t"], "DCJ", [("s", "DR", s.ref("D"), "SMDJ33CA", FP["smc"], "GND"), ("g", "GND")]); s.W(m["l"], (m["l"][0], yp - 7.62)); s.HL("DCJ", "passive", m["l"][0], yp - 7.62, 90)
    s.C("NFET_H_SD", s.ref("Q"), "BSC0805LS", x1 + 5.08, yp, {"2": "DCJ", "3": "DCM", "1": "DCDG"}); down(x1 + 5.08, yp, "DCDG")
    (x2, _), m = s.lane((x1 + 10.16, yp), 1, "DCM", [("w", 17.78), ("m", "l"), ("w", 17.78)]); s.W(m["l"], (m["l"][0], yp - 7.62)); s.HL("DCM", "passive", m["l"][0], yp - 7.62, 90)
    s.C("NFET_H_DS", s.ref("Q"), "BSC0805LS", x2 + 5.08, yp, {"3": "DCM", "2": "VEXT", "1": "DCHG"}); down(x2 + 5.08, yp, "DCHG")
    s.lane((x2 + 10.16, yp), 1, "VEXT", [("w", 25.4), ("hl", "VEXT", "output")])
    U = "U1901"; y = SY["LM74800"]; s.IC("LM74800", U, "LM74800-Q1", 170.18, 96.52 + y.hh0, {"A": "DCJ", "DGATE": "DCDG", "C": "DCM", "VS": "DCM", "VSNS": "DCM", "CAP": "DCCP", "HGATE": "DCHG", "OUT": "VEXT", "SW": "DCSW", "OV": "DCOV", "EN/UVLO": "DCEN", "GND": "GND"}, "BattHub:WSON-12_DRR0012E")
    for nm, net in (("A", "DCJ"), ("DGATE", "DCDG"), ("C", "DCM"), ("VSNS", "DCM")): L(U, nm, net, [("w", 5.08), loc(net)])
    _, m = L(U, "VS", "DCM", [("w", 38.1), ("m", "c"), ("w", 7.62), loc("DCM")]); s.hang(m["c"], "DCM", [cap("100n 100V", "GND"), ("g", "GND")])
    L(U, "CAP", "DCCP", [("w", 2.54), cap("220n 25V", "DCM"), ("w", 5.08), loc("DCM")])
    _, m = R(U, "HGATE", "DCHG", [("w", 7.62), loc("DCHG")]); R(U, "OUT", "VEXT", [("w", 7.62), ("hl", "VEXT", "output")])
    _, m = R(U, "SW", "DCSW", [("w", 2.54), res("232k 1%", "DCOV"), ("w", 12.7), ("m", "o")]); xo, yo = m["o"]; ov = s.P(U, "OV"); s.W(ov, (xo, ov[1]), (xo, yo)); s.lane((xo, ov[1]), 1, "DCOV", [("w", 5.08), res("10k 1%", "GND")] + G)
    _, m = R(U, "EN/UVLO", "DCEN", [("w", 7.62), loc("DCEN")]); bb.gnd_bottom(s, U, ["GND"])
    # turn-on network: undervoltage, delay, and off while USB-C feeds VEXT or on a cell overvoltage trip
    ye = 101.6; _, m = s.lane((269.24, ye), 1, "DCM", [res("63k4 1%", "DCEN"), ("w", 7.62), ("m", "r"), ("w", 12.7), ("m", "c"), ("w", 22.86), ("m", "q"), ("w", 45.72), ("m", "z"), ("w", 27.94), loc("DCEN")]); s.lane((269.24, ye), -1, "DCM", [("w", 5.08), loc("DCM")])
    s.hang(m["r"], "DCEN", [res("10k 1%", "GND"), ("g", "GND")]); s.hang(m["c"], "DCEN", [cap("1u", "GND"), ("g", "GND")])
    for k, net in (("q", "USB_CHG_EN"), ("z", "OV2_TRIP")):
        xq, yq = m[k]; s.W((xq, yq), (xq, yq + 5.08)); s.C("NFET_V_GR", s.ref("Q"), "2N7002", xq, yq + 10.16, {"3": "DCEN", "2": "GND", "1": net}, FP["sot23"]); s.PW("GND", xq, yq + 15.24); s.lane((xq + 5.08, yq + 10.16), 1, net, [("w", 5.08), ("hl", net, "input")])
    # detection and the controller's own supply, from whichever source is there
    xa, yd = 426.72, 45.72
    _, m = s.lane((xa, yd), 1, "DCJ", [("s", "D", s.ref("D"), "1N4148W", FP["sod123"], "DCD"), ("w", 5.08), ("m", "w"), ("w", 7.62), res("100k", "DC_DET"), ("w", 5.08), ("m", "r"), ("w", 12.7), ("m", "z"), ("w", 20.32), ("hl", "DC_DET", "output")]); s.lane((xa, yd), -1, "DCJ", [("w", 5.08), loc("DCJ")])
    s.hang(m["r"], "DC_DET", [res("33k", "GND"), ("g", "GND")]); s.hang(m["z"], "DC_DET", [("s", "Z", s.ref("D"), "3V3", FP["sod123"], "GND"), ("g", "GND")])
    xw, yw = m["w"]; s.W((xw, yw), (xw, yw + 27.94)); s.lane((xw, yw + 27.94), 1, "DCD", [("w", 7.62), res("100k", "CHG_DET"), ("w", 38.1), ("hl", "CHG_DET", "output")])
    for i, src in enumerate(("VBAT", "DCJ", "USB_VBUS")):
        yy = 91.44 + 10.16 * i; s.lane((xa, yy), -1, src, [("w", 5.08), loc(src) if src in LOCAL else ("hl", src, "input")])
        s.lane((xa, yy), 1, src, [("s", "D", s.ref("D"), "1N4148W", FP["sod123"], "AON_SRC"), ("w", 12.7)])
    xj = xa + 20.32; s.W((xj, 91.44), (xj, 101.6)); s.W((xj, 101.6), (xj, 111.76)); s.lane((xj, 101.6), 1, "AON_SRC", [("w", 17.78), ("hl", "AON_SRC", "output")])
    # 2. VEXT to the load bus: shunt, back-to-back FETs, latching driver
    PY = 187.96; _, m = s.lane((60.96, PY), 1, "VEXT", [("w", 7.62), res("2m 3W", "SSNS", "r2512"), ("w", 15.24), ("m", "l"), ("w", 15.24)]); s.HL("VEXT", "input", 60.96, PY, 180)
    x1 = 60.96 + 7.62 + 7.62 + 30.48; s.W(m["l"], (m["l"][0], PY - 7.62)); s.HL("SSNS", "passive", m["l"][0], PY - 7.62, 90)
    s.C("NFET_H_DS", s.ref("Q"), "BSC040N10NS5", x1 + 5.08, PY, {"3": "SSNS", "2": "SCOM", "1": "SG"}); down(x1 + 5.08, PY, "SG")
    _, m = s.lane((x1 + 10.16, PY), 1, "SCOM", [("w", 15.24), ("m", "l"), ("w", 15.24)]); s.W(m["l"], (m["l"][0], PY - 7.62)); s.HL("SCOM", "passive", m["l"][0], PY - 7.62, 90); x2 = x1 + 40.64
    s.C("NFET_H_SD", s.ref("Q"), "BSC040N10NS5", x2 + 5.08, PY, {"2": "SCOM", "3": "VBUS", "1": "SG"}); down(x2 + 5.08, PY, "SG")
    _, m = s.lane((x2 + 10.16, PY), 1, "VBUS", [("w", 20.32), ("m", "t"), ("w", 17.78), ("m", "a"), ("w", 15.24), ("m", "b"), ("w", 12.7), ("m", "f"), ("w", 10.16), ("hl", "VBUS", "output")])
    s.hang(m["t"], "VBUS", [("s", "DR", s.ref("D"), "SMDJ58A", FP["smc"], "GND"), ("g", "GND")])
    for k in "ab": s.hang(m[k], "VBUS", [("s", "C", s.ref("C"), "47u 100V", FP["cp10l"], "GND"), ("g", "GND")])
    s.PW("PWR_FLAG", *m["f"])
    U = "U1902"; y = SY["TPS48111"]; y0 = 233.68
    s.IC("TPS48111", U, "TPS48111L", 160.02, y0 + y.hh0, {"VS": "SVS", "CS+": "SCSP", "CS-": "SSNS", "ISCP": "SISC", "EN/UVLO": "SUV", "INP": "DCS_ON", "INP_G": "GND", "DIODE": "GND", "PU": "SPU", "PD": "SG", "BST": "SBST", "SRC": "SCOM", "G": "NC",
         "FLT_I": "DCS_FLT", "FLT_T": "DCS_FLT", "TMR": "STMR", "IWRN": "SIW", "IMON": "GND", "GND": "GND"}, "BattHub:VSSOP-19_DGX")
    _, m = L(U, "VS", "SVS", [("w", 20.32), ("m", "c"), ("w", 7.62), res("10R", "VEXT"), ("w", 5.08), ("hl", "VEXT", "input")]); s.hang(m["c"], "SVS", [cap("1u 100V", "GND", "c0805"), ("g", "GND")], up=True)
    L(U, "CS+", "SCSP", [("w", 2.54), res("100R", "VEXT"), ("w", 5.08), ("hl", "VEXT", "input")]); L(U, "CS-", "SSNS", [("w", 5.08), loc("SSNS")]); L(U, "ISCP", "SISC", [("w", 2.54), res("3k4", "SSNS"), ("w", 5.08), loc("SSNS")])
    _, m = L(U, "EN/UVLO", "SUV", [("w", 81.28), ("m", "r"), ("w", 5.08), res("63k4 1%", "VEXT"), ("w", 5.08), ("hl", "VEXT", "input")]); s.hang(m["r"], "SUV", [res("10k 1%", "GND"), ("g", "GND")])
    _, m = L(U, "INP", "DCS_ON", [("w", 48.26), ("m", "r"), ("w", 7.62), ("hl", "DCS_ON", "input")]); s.hang(m["r"], "DCS_ON", [res("100k", "GND"), ("g", "GND")])
    for nm in ("INP_G", "DIODE"): L(U, nm, "GND", G)
    _, m = R(U, "PU", "SPU", [("w", 2.54), res("100k", "SG"), ("w", 7.62), ("m", "c"), ("w", 15.24), loc("SG")]); s.hang(m["c"], "SG", [res("1k", "SGC"), cap("18n 100V", "GND"), ("g", "GND")], up=True)
    R(U, "PD", "SG", [("w", 5.08), loc("SG")]); R(U, "BST", "SBST", [("w", 2.54), cap("220n 25V", "SCOM"), ("w", 5.08), loc("SCOM")]); R(U, "SRC", "SCOM", [("w", 5.08), loc("SCOM")])
    _, m = R(U, "FLT_I", "DCS_FLT", [("w", 5.08), ("m", "j"), ("w", 10.16), ("hl", "DCS_FLT", "output")]); s.W(s.P(U, "FLT_T"), (m["j"][0], s.P(U, "FLT_T")[1]), m["j"])
    _, m = R(U, "TMR", "STMR", [("w", 22.86), ("m", "a"), ("w", 15.24), ("m", "b")]); s.hang(m["a"], "STMR", [cap("1u", "GND"), ("g", "GND")]); s.hang(m["b"], "STMR", [res("100k", "GND"), ("g", "GND")])
    R(U, "IWRN", "SIW", [("w", 2.54), res("40k2", "GND")] + G); R(U, "IMON", "GND", G); bb.gnd_bottom(s, U, ["GND"])
    # 3. Q1907: pack side to the load bus. Its body diode always lets the pack feed the loads.
    x0 = 363.22; _, m = s.lane((x0, PY), 1, "VPK", [("w", 20.32), ("m", "l"), ("w", 20.32)]); s.HL("VPK", "input", x0, PY, 180); xq = x0 + 45.72
    s.C("NFET_H_SD_TOLL", s.ref("Q"), "IPT015N10N5", xq, PY, toll({"2": "VPK", "3": "VBUS", "1": "Q3G"}), FPH); s.lane((xq + 5.08, PY), 1, "VBUS", [("w", 30.48), ("hl", "VBUS", "output")]); down(xq, PY, "Q3G")
    U = "U1903"; s.IC("TPS48111", U, "TPS48111L", 469.9, y0 + y.hh0, {"VS": "QVS", "CS+": "QVS", "CS-": "QVS", "ISCP": "QVS", "EN/UVLO": "Q3_ON", "INP": "Q3_ON", "INP_G": "GND", "DIODE": "GND", "PU": "QPU", "PD": "Q3G", "BST": "QBST", "SRC": "VPK", "G": "NC",
         "FLT_I": "NC", "FLT_T": "NC", "TMR": "GND", "IWRN": "GND", "IMON": "GND", "GND": "GND"}, "BattHub:VSSOP-19_DGX")
    xv = s.P(U, "VS")[0] - 7.62; _, m = L(U, "VS", "QVS", [("w", 7.62), ("w", 7.62), ("m", "c"), ("w", 12.7), res("10R", "VPK"), ("w", 5.08), ("hl", "VPK", "input")]); s.hang(m["c"], "QVS", [cap("1u 100V", "GND", "c0805"), ("g", "GND")], up=True)
    for nm in ("CS+", "CS-", "ISCP"): s.W(s.P(U, nm), (xv, s.P(U, nm)[1]))
    ys = [s.P(U, nm)[1] for nm in ("VS", "CS+", "CS-", "ISCP")]
    for p, q in zip(ys, ys[1:]): s.W((xv, p), (xv, q))
    for nm in ("INP", "EN/UVLO"): L(U, nm, "Q3_ON", [("w", 15.24), loc("Q3_ON")])
    for nm in ("INP_G", "DIODE"): L(U, nm, "GND", G)
    for nm in ("TMR", "IWRN", "IMON"): R(U, nm, "GND", G)
    R(U, "PU", "QPU", [("w", 2.54), res("10R", "Q3G"), ("w", 5.08), loc("Q3G")]); R(U, "PD", "Q3G", [("w", 5.08), loc("Q3G")]); R(U, "BST", "QBST", [("w", 2.54), cap("220n 25V", "VPK"), ("w", 12.7), ("hl", "VPK", "input")]); R(U, "SRC", "VPK", [("w", 27.94), ("hl", "VPK", "input")]); bb.gnd_bottom(s, U, ["GND"])
    yi = 134.62; _, m = s.lane((431.8, yi), 1, "+3V3A", [("w", 5.08), res("100k", "Q3_ON"), ("w", 10.16), ("m", "q"), ("w", 40.64), loc("Q3_ON")]); s.W((431.8, yi), (431.8, yi - 5.08)); s.PW("+3V3A", 431.8, yi - 5.08)
    xq, yq = m["q"]; s.W((xq, yq), (xq, yq + 5.08)); s.C("NFET_V_GR", s.ref("Q"), "2N7002", xq, yq + 10.16, {"3": "Q3_ON", "2": "GND", "1": "DCS_ON"}, FP["sot23"]); s.PW("GND", xq, yq + 15.24); s.lane((xq + 5.08, yq + 10.16), 1, "DCS_ON", [("w", 5.08), ("hl", "DCS_ON", "input")])
    s.T("NOTES\n"
        "1. J1901 takes a bench supply, power brick or 12 V car socket: 12 to 28 V, about 10 A. It works with a pack, with the master disconnect open, or with no pack at all.\n"
        "2. U1901: a reversed lead does nothing, the input turns on above about 9 V (after about 10 ms), and off above about 29.8 V (28.5 to 31.1 V). A pack above that voltage is refused the same way; a smaller one just acts as the supply.\n"
        "   Nothing on the board can feed back out of the jack. It is held off while the USB-C port feeds VEXT (USB_CHG_EN) and after a cell overvoltage trip (OV2_TRIP).\n"
        "3. VEXT feeds the charger. DCS_ON also connects it to VBUS, the bus of all loads, and opens Q1907, so the supply can never push current into the pack around the charger.\n"
        "4. Supply above the pack voltage: DCS_ON = 1. The supply carries the loads and the charger charges the pack at the same time. If the supply sags or is unplugged, the pack carries on\n"
        "   through Q1907's body diode at once. Firmware then drops DCS_ON within a few ms (DC_DET, pack current above 1 A), because the diode gets hot: about 8 W at 10 A.\n"
        "5. Supply below the pack voltage: DCS_ON = 0. The loads run from the pack while the charger refills it. Loads above the charging power then slowly drain the pack.\n"
        "6. No pack, or master open: DCS_ON = 1, all loads run from the supply. The charger and pack FETs stay off. The loads get the supply's voltage: 12 to 16 V suits the 12 V motors.\n"
        "   The same path works from a 28 V USB-C charger.\n"
        "7. U1902: short circuit about 30 A, overload about 15 A for about 15 ms, then it latches off until DCS_ON is toggled. 100k and 18n ramp the bus at about 5 V/ms.\n"
        "8. Motor braking: while DCS_ON = 1 the energy cannot go into the pack or the supply. It only lifts VBUS until the claw's lockout opens at 31.5 V. Set the RoboClaw's maximum\n"
        "   battery voltage 2 V above the supply and slow the deceleration, or drive hard only from the pack.\n"
        "9. If the controller resets, DCS_ON falls: the pack takes over. Without a pack the loads lose power until it has started again.\n"
        "10. The three diodes at AON_SRC start the controller from the pack, this jack or a USB-C charger.\n"
        "11. The supply's current limit is a saved setting (input limit of the BQ25756 for charging; default 3 A). When the supply sags, the BQ25756 lowers the charging current first.\n"
        "12. CHECK: U1901 footprint and RTN pad left floating, DGATE/HGATE stability with these FETs, heat of Q1905/Q1906 during the ramp with loads on, TPS48111 with SRC = VS on U1903,\n"
        "   the cell monitor's behaviour without a pack, 1N4148W leakage into the open jack, DCS_ON handover on the bench at 10 A.", 30.48, 350.52)
    return s

mkic("CONN8H", prefix="J", lp=7.62, left=[("1", "3V3"), ("2", "GND"), ("3", "TO_WIFI"), ("4", "FROM_WIFI"), ("5", "EN"), ("6", "BOOT"), ("7", "READY"), ("8", "GND2")])
def wifi():                                                # header for a WiFi processor
    s = Sheet("wifi", "BattHub core - WiFi processor header", base=2000, paper=("A3", 420, 297))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2)
    cap = lambda val, net2, fp="c0603": ("s", "C", s.ref("C"), val, FP[fp], net2)
    G = [("w", 2.54), ("g", "GND")]
    L = lambda ref, nm, net, items: s.lane(s.P(ref, nm), -1, net, items)
    R = lambda ref, nm, net, items: s.lane(s.P(ref, nm), 1, net, items)
    LOCAL.update(("WF_EN_M", "WF_3V3", "WF_IN", "V33W"))
    # own 3.3 V converter behind a small fuse, so a failed converter cannot reach the controller
    buck33(s, "U2001", 93.98, 60.96, "WF_IN", "EN_WF", "V33W")
    s.lane((63.5, 137.16), -1, "VBUS", [("w", 7.62), ("hl", "VBUS", "input")]); _, m = s.lane((63.5, 137.16), 1, "VBUS", [("s", "F", s.ref("F"), "2A 125V", "Fuse:Fuse_Littelfuse-NANO2-451_453", "WF_IN"), ("w", 15.24), loc("WF_IN")])
    s.lane((139.7, 137.16), -1, "V33W", [("w", 7.62), loc("V33W")]); s.hang((139.7, 137.16), "V33W", [("s", "DR", s.ref("D"), "SMDJ5.0A", FP["smc"], "GND"), ("g", "GND")])
    for i, f in enumerate(("CHG_PG", "PD_INT", "DCS_FLT", "FLT_WF", "WF_RDY")):
        x0 = 53.34 + 27.94 * i; s.lane((x0, 193.04), -1, f, [("w", 2.54), ("hl", f, "input")]); s.hang((x0, 193.04), f, [res("100k", "+3V3P"), ("u", "+3V3P")], up=True)
    # 3.3 V for the module, with its own limit
    y = SY["TPS2553F"]; U = "U2002"; s.IC("TPS2553F", U, "TPS2553-1", 276.86, 60.96 + y.hh0, {"IN": "V33W", "EN": "EN_WF", "ILIM": "WF_IL", "OUT": "WF_3V3", "FAULT": "FLT_WF", "GND": "GND"}, FP["sot236"])
    _, m = L(U, "IN", "V33W", [("w", 12.7), ("m", "c"), ("w", 12.7), loc("V33W")]); s.hang(m["c"], "V33W", [cap("1u", "GND"), ("g", "GND")], up=True)
    _, m = L(U, "EN", "EN_WF", [("w", 27.94), ("m", "r"), ("w", 7.62), ("hl", "EN_WF", "input")]); s.hang(m["r"], "EN_WF", [res("100k", "GND"), ("g", "GND")])
    L(U, "ILIM", "WF_IL", [("w", 2.54), res("24k9", "GND")] + G); R(U, "FAULT", "FLT_WF", [("w", 5.08), ("hl", "FLT_WF", "input")]); bb.gnd_bottom(s, U, ["GND"])
    _, m = R(U, "OUT", "WF_3V3", [("w", 10.16), ("m", "a"), ("w", 15.24), ("m", "b"), ("w", 17.78), loc("WF_3V3")]); s.hang(m["a"], "WF_3V3", [cap("47u 10V", "GND", "c1206"), ("g", "GND")], up=True); s.hang(m["b"], "WF_3V3", [cap("100n", "GND"), ("g", "GND")], up=True)
    # header
    y = SY["CONN8H"]; J = "J2001"; s.IC("CONN8H", J, "WIFI", 378.46, 121.92 + y.hh0, {"3V3": "WF_3V3", "GND": "GND", "TO_WIFI": "WFC_TX", "FROM_WIFI": "WFC_RX", "EN": "WF_EN_M", "BOOT": "WFC_BT", "READY": "WFC_RD", "GND2": "GND"}, "Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical")
    L(J, "3V3", "WF_3V3", [("w", 5.08), loc("WF_3V3")]); L(J, "GND", "GND", G); L(J, "GND2", "GND", G)
    L(J, "TO_WIFI", "WFC_TX", [("w", 12.7), res("1k", "WF_TX"), ("w", 63.5), ("hl", "WF_TX", "input")])
    _, m = L(J, "FROM_WIFI", "WFC_RX", [("w", 12.7), res("1k", "WF_RX"), ("w", 63.5), ("hl", "WF_RX", "output")])
    _, m = L(J, "EN", "WF_EN_M", [("w", 12.7), res("1k", "WF_EN"), ("w", 63.5), ("hl", "WF_EN", "input")])
    L(J, "BOOT", "WFC_BT", [("w", 12.7), res("1k", "WF_BOOT"), ("w", 63.5), ("hl", "WF_BOOT", "input")]); L(J, "READY", "WFC_RD", [("w", 12.7), res("1k", "WF_RDY"), ("w", 63.5), ("hl", "WF_RDY", "input")])
    for i, (net, rail) in enumerate((("WF_RX", "+3V3P"), ("WF_EN", "WF_3V3"), ("WF_BOOT", "WF_3V3"))):
        x0 = 254.0 + 35.56 * i; s.lane((x0, 213.36), -1, net, [("w", 2.54), loc(net) if net in LOCAL else ("hl", net, "output")]); xx, yy = s.hang((x0, 213.36), net, [res("10k" if i else "100k", rail)] + ([("u", rail)] if not i else [("w", 2.54)]), up=True)
        if i: s.lane((xx, yy), 1, rail, [("w", 5.08), loc(rail)])
    s.T("NOTES\n"
        "1. J2001 is for any 3.3 V WiFi module or dev board with a serial port, such as an ESP32-S3 or ESP32-C3. Pins 5 and 6 (EN and BOOT) let the controller restart it and load new firmware.\n"
        "2. U2001 makes 3.3 V straight from the load bus, and U2002 limits the module to about 1 A (off after about 7.5 ms of overload). EN_WF turns both on. Do not power the module over USB at the same time.\n"
        "   If U2001 fails shorted, D2001 holds its output down until F2001 blows.\n"
        "3. The board does everything without the module. The module can only ask: switches, protection and limits stay in the controller, and an open switch always wins.\n"
        "4. WF_TX and WF_RX are USART2 on PA2 and PA3 of the controller.\n"
        "5. EN and BOOT: firmware only pulls them low or lets go. WF_TX stays low while the module is off.\n"
        "6. Keep metal, copper and the pack wires away from the module's antenna: place J2001 at a board edge.\n"
        "7. CHECK: pin order against the module that gets used, peak voltage on V33W while F2001 blows, U2001 with EN at 3.3 V.", 30.48, 231.14)
    return s

mkic("CONN6_IND", prefix="J", lp=5.08, left=[("1", "L1"), ("2", "L2"), ("3", "L3"), ("4", "L4"), ("5", "BUZZER"), ("6", "GND")], minhw=17.78)
def indicators():                                          # core: plug for the charge lights and the buzzer
    s = Sheet("indicators", "BattHub core - Plug for lights and buzzer", base=2100, paper=("A3", 420, 297))
    res = lambda val, net2, fp="r0603": ("s", "R", s.ref("R"), val, FP[fp], net2); esd = lambda: ("s", "Z", s.ref("D"), "ESD 5V", "Diode_SMD:D_SOD-323", "GND")
    LOCAL.update(("LA1", "LA2", "LA3", "LA4", "BUZ_D", "BUZ_O", "BUZ_G")); X = 60.96
    for i in range(4):
        x, y = X + 162.56 * (i % 2), 45.72 + 33.02 * (i // 2); n, a = "LAMP%d" % (i + 1), "LA%d" % (i + 1); s.lane((x, y), -1, n, [("w", 5.08), ("hl", n, "input")])
        _, m = s.lane((x, y), 1, n, [("w", 5.08), res("330R", a, "r1206"), ("w", 12.7), ("m", "z"), ("w", 17.78), loc(a)]); s.hang(m["z"], a, [esd(), ("g", "GND")])
    # buzzer: high-side switch, so the lead needs only one ground
    xq, y = X + 45.72, 134.62; s.W((xq - 5.08, y), (xq - 12.7, y), (xq - 12.7, y - 5.08)); s.PW("+3V3P", xq - 12.7, y - 5.08)
    s.C("PFET_H_SD_GT", s.ref("Q"), "AO3401A", xq, y, {"2": "+3V3P", "3": "BUZ_D", "1": "BUZ_G"}, FP["sot23"]); s.W((xq, y - 5.08), (xq, y - 10.16))
    _, m = s.lane((xq, y - 10.16), 1, "BUZ_G", [("w", 7.62), ("m", "r"), ("w", 17.78), res("1k", "BUZ_N"), ("w", 7.62), ("hl", "BUZ_N", "input")]); s.hang(m["r"], "BUZ_G", [res("100k", "+3V3P"), ("u", "+3V3P")], up=True)
    _, m = s.lane((xq + 5.08, y), 1, "BUZ_D", [("w", 7.62), res("33R", "BUZ_O", "r1206"), ("w", 12.7), ("m", "z"), ("w", 17.78), loc("BUZ_O")]); s.hang(m["z"], "BUZ_O", [esd(), ("g", "GND")])
    y = SY["CONN6_IND"]; J = "J2101"; nets = {"L1": "LA1", "L2": "LA2", "L3": "LA3", "L4": "LA4", "BUZZER": "BUZ_O", "GND": "GND"}
    s.IC("CONN6_IND", J, "LIGHTS AND BUZZER", 320.04, 119.38 + y.hh0, nets, TB(6, "2.54"))
    for p, net in nets.items(): s.lane(s.P(J, p), -1, net, [("w", 5.08), loc(net)] if net != "GND" else [("w", 2.54), ("g", "GND")])
    s.T("NOTES\n"
        "1. J2101 takes a 6-wire lead to the lights and buzzer, wherever they can be seen and heard. Use four panel LEDs without built-in resistors and any 3 V active buzzer that draws 30 mA or less.\n"
        "2. LEDs: plus side to L1-L4, minus side to GND. The resistors are here on the core, about 4 mA for a red LED. Buzzer: plus to pin 5, minus to GND, at most about 30 mA.\n"
        "3. The four lights show the charge level while the core is awake, and blink while charging. They are dark in standby. Both are set by firmware.\n"
        "4. The buzzer sounds before a low battery cuts the outputs, and on a fault. BUZ_N low = on. It is off when the controller is not running.\n"
        "5. Leaving the plug empty changes nothing else. A shorted lead only dims or silences itself: 10 mA per light and 0.1 A for the buzzer.\n"
        "6. A wire of this lead that touches pack voltage burns its resistor open. The clamp keeps it away from the controller for that moment.\n"
        "7. CHECK: note 6 at 54.6 V on the bench, brightness with the chosen LED colours (blue and white are dim at 3.3 V), loudness at about 2.4 V.", 30.48, 187.96)
    return s

NAMES = {"pack_monitor": "Cell monitor and pack switch", "balance_relays": "Balance lead relays", "protector": "Overcharge stop", "charger": "Balance charger", "usb_in": "Charge port", "controller": "Controller",
         "ext_supply": "Bench supply", "wifi": "WiFi header", "indicators": "Lights and buzzer", "module_ports": "Module ports", "module_link": "Plug and controller", "switches": "Switches", "output": "USB-C output", "pc_link": "Computer plug",
         "robot_power": "5 V supply", "rail_cutoff": "5 V cutoff", "screen": "Screen", "adj_supply": "Adjustable supply", "input_switch": "Input switch", "claw": "Protected output", "motor_supply": "Motor supply", "motor": "Output and brake"}
BOARD_TITLE = {"core": "Battery core", "usbc": "USB-C module", "lowvolt": "Low-voltage module", "adjustable": "Adjustable module", "passthrough": "Pass-through module", "motor": "Motor module"}
CUTS = {"pack_monitor": [("y", 62, 205, 206.5), ("y", 80, 208, 290), ("y", 80, 144, 146), ("y", 190, 220, 245)], "charger": [("x", 346.71, 160, 180), ("x", 424.18, 55, 65), ("y", 148.59, 500, 560), ("y", 87.6, 140, 282), ("y", 87.6, 298, 320), ("x", 321, 60, 62)],
        "adj_supply": [("x", 331.47, 125, 134), ("y", 75, 100, 236), ("y", 75, 255, 258), ("x", 330, 45, 46)], "motor_supply": [("y", 75, 100, 236), ("y", 75, 255, 258), ("x", 270, 45, 46)]}                                                   # sheet: where a wire becomes two flags, to put a side circuit elsewhere on the same page
BLOCKS = {                                                  # sheet: the framed blocks of its page as (title, one part of each circuit in it)
    "pack_monitor": [("Cell balancing", [("Cells 7 to 13", "R153"), ("Cells 1 to 6", "R146")]), ("Cell monitor and pack switch", [("Pack plug and fuse", "J1"), ("Master switch plug", "J5"), ("Pack switch", "Q1 D4 D5"), ("Cell monitor and pack thermistor plug", "U1"), ("Current sense and reverse battery protection", "R9")])],
    "balance_relays": [("Balance plug, up to 13S", "J4"), ("Relays", " ".join("K180%d" % i for i in range(1, 8))), ("Relay supply", "U1801"), ("Links for packs under 13 cells", " ".join("R18%02d" % i for i in range(5, 15)))],
    "charger": [("Balance charger", [("Power stage", "Q701"), ("Output capacitors", "C709"), ("Charge controller", "U701")]), ("Charger cell count", [("Cell count", "Q707")])],
    "usb_in": [("USB-C charge port", "J201")],
    "ext_supply": [("Bench supply input", [("Bench supply plug, 12 to 28 V, with fuse and switch", "J1901"), ("Reverse and overvoltage protection", "U1901"), ("Disconnect", "Q1903"), ("Slow start and detection", "R1903 D1902"), ("Controller supply", "D1904")]), ("Supply switchover", [("Bench supply to load bus", "R1908 U1902"), ("Pack to load bus", "Q1907 U1903 Q1908")])],
    "controller": [("Controller", "U501"), ("Controller supply", "U502"), ("Main switch plug", "J505"), ("+3V3P switch", "Q501"), ("Programming plug and reset", "J504 C507"), ("Pull-ups, wake-up and status", "R501 R502 R503 R504 D502 R508")],
    "module_ports": [("Port %d: %s" % (i + 1, n), "J140%d" % (i + 1)) for i, n in enumerate(("USB-C", "USB-C", "low voltage", "adjustable", "pass-through", "spare"))] + [("RUN line", "Q1401 Q1402"), ("Module bus and temperature", "R1413 RT2")],
    "wifi": [("Input fuse and clamp", "F2001 D2001"), ("3.3 V converter", "U2001"), ("Current limit", "U2002"), ("WiFi header", "J2001"), ("Pull-ups", "R2004 R2005 R2006 R2007 R2008 R2016 R2017 R2018")],
    "indicators": [("Charge lights", "R2101 R2102 R2103 R2104"), ("Buzzer", "Q2101"), ("Plug for lights and buzzer", "J2101")],
    "module_link": [("Plug from the core", "J1501"), ("Module supply", "U1501 U1502"), ("Controller", "U1503"), ("Programming plug, reset, status, address and temperature", "J1503 C1508 C1510 R1507 JP1501 R1506")],
    "output": [("USB-C converter", [("Converter", "U301"), ("Overvoltage cutoff", "U303 Q301 Q302")]), ("USB-C port", [("USB-C power controller and output switch", "U302"), ("USB-C socket", "J301")])],
    "pc_link": [("Computer plug", "J601"), ("Pull-ups", "R609 R610 R611")],
    "robot_power": [("5 V converter", "U1001"), ("Fan switch and plug, 5 V", "U1002"), ("Lidar switch and plug, 5 V", "U1003")],
    "rail_cutoff": [("Series switch", "Q1301"), ("Reference", "R1301"), ("Overvoltage comparator", "U1302"), ("Gate driver", "U1301")],
    "screen": [("Screen supply", "U1201 R1203"), ("Screen plug", "J1220")],
    "adj_supply": [("Adjustable supply", [("Power stage", "Q1601"), ("Converter control", "U1601")]), ("Voltage jumpers and output", [("Output plug, 5 A, and current sense", "J1601"), ("Voltage jumpers", "JP1601"), ("Overvoltage comparator", "U1602"), ("Missing jumper", "Q1606"), ("Cutoff", "Q1605 R1625")])],
    "input_switch": [("Input switch", "Q1901"), ("Switch driver", "U1901")],
    "claw": [("Protected output", [("Claw switch and plug", "Q801"), ("Switch driver", "U801")]), ("Voltage lockout and brake", [("Voltage lockout", "U802"), ("Brake switch and resistor plug", "J802"), ("Brake driver", "U803 D807 D808 R831"), ("Brake threshold", "U804")])],
    "motor_supply": [("Motor supply", [("Power stage", "Q1101"), ("Output capacitors", "C1111"), ("Converter control", "U1101")]), ("Brake threshold", [("Brake threshold", "U1102")])],
    "motor": [("Protected output", [("Motor switch and plug", "Q801"), ("Switch driver", "U801")]), ("Voltage ceiling and brake", [("Voltage ceiling", "U802"), ("Brake switch and resistor plug", "J802"), ("Brake driver", "U803")])],
    "switches": "captions"}
HANG = {"charger": [((191.5, 48.26), ("C718", "C717", "C716"), 60.96, 194.31, 15.24), ((345.5, 38.1), ("C706", "C707", "C708"), 60.96, 344.17, 15.24)],
        "adj_supply": [((253.0, 30.48), ("C1607", "C1608", "C1609"), 45.72, 251.46, 15.24)], "motor_supply": [((253.0, 30.48), ("C1108", "C1109", "C1110"), 45.72, 251.46, 15.24)]}     # sheet: ((widen from this x on, mm), parts, height of the wire they hang from, first x, step)
SQUEEZE = {"adj_supply": [("x", 326.0, 7.62, 0, 80), ("x", 360.0, 7.62, 0, 80), ("x", 387.0, 2.54, 0, 80), ("x", 405.5, 2.54, 0, 80), ("x", 424.0, 10.16, 0, 80)]}                                                # sheet: (axis, from here on, mm) to take out of an empty stretch
def index_sheets(pages, what):
    """The first page of a board: one box per page, no wires."""
    out = []
    for step in (20.32, 17.78, 15.24, 12.7, 10.16):         # the third column ends above the title block
        r1, r3 = int(144 / step) + 1, int(118 / step) + 1
        if 2 * r1 + r3 >= len(pages): break
    for i, p in enumerate(pages):
        c, r = divmod(i, r1); out.append(dict(name="%d  %s" % (i + 2, p.title), file=p.name + ".kicad_sch", x=r4(15.24 + c * 81.28), y=r4(33.02 + r * step), w=71.12, h=min(7.62, r4(step - 6.35)), uuid=bb.U("sheet", PROJECT, p.name), page=str(i + 2), pins=[], key=p.name))
    s = Sheet("root", BOARD_TITLE[what], paper=("A3", 280, 198)); s.stubbed = True; s.scale = 1.5; s.margin = 8
    s.sheetboxes = [(d["key"], (d["x"], d["y"] - 3, d["x"] + max(d["w"], len(d["name"]) * 1.56), d["y"] + d["h"])) for d in out] + [("title block", (184, 167, 271, 190))]
    s.T("Draft. A flag with the same name on any page is the same net. The numbers in brackets are the pages it goes to.", 15.24, 17.78); s.texts[-1] += (2.0,)
    return s, out

NM = lambda k: "BattHub-" + k
USBC_USE = dict(PB6="BUS", PC13="RUN", PA0="IANA1", PA1="VMON1", PA2="SW1_N", PA3="RQ_OUT1", PA4="VSET1", PA5="TS_MOD", PB0="PC_SHDN", PB1="PC_HALTED", PB10="PC_TX", PB11="PC_RX", PB2="ADDR", PB13="SCL2", PB14="SDA2", PB15="CC2_1", PA8="CC1_1",
                PA9="GND", PA10="GND", PA13="SWDIO", PA14="SWCLK", PA15="OUT_FLT_N", PB9="LED", NRST="NRST")
SMALL = dict(PB6="BUS", PA12="RUN", PC15="ADDR", PC14="LED", PA13="SWDIO", PA14="SWCLK", NRST="NRST", PA3="TS_MOD")
LV_USE = dict(SMALL, PB7="SWF_N", PB0="SWL_N", PA11="RQ_FAN", PA1="RQ_LID", PA0="A5_EN", PA2="SCR_TX", PA3="SCR_RX", PA4="EN_SCR", PA5="TS_MOD", PA6="FLT_SCR", PA7="OUT_FLT_N")
ADJ_USE = dict(SMALL, PB7="SWV_N", PA11="RQ_ADJ", PA4="OUT_FLT_N", PA6="V_SET", PA0="V_MON", PA1="I_MON", PA2="PC_TX", PA3="PC_RX", PA5="TS_MOD", PA7="PC_SHDN", PB0="PC_HALTED")
SW_USE = dict(SMALL, PA2="BR_SNS", PA6="BR_RQ", PB7="SWC_N", PA11="RQ_CLAW", PA7="M_PRE", PB0="M_ON", PA4="M_FAULT", PA0="M_VMON")
MOT_USE = dict(SMALL, PB7="SWX_N", PA11="RQ_MOT", PA6="M_SET", PA7="M_PRE", PB0="M_ON", PA4="M_FAULT", PA0="M_VMON", PA1="M_IMON", PA2="BR_SNS")
BOARDS = {
    "core": ((pack_monitor, balance_relays, protector, charger, usb_in, ext_supply, controller, module_ports, wifi, indicators), 5),
    "usbc": ((lambda: module_link("USB-C module", "STM32G0B1CBT6", USBC_USE,
                "6. Same chip as the core: it has the USB-C PD hardware and the DAC that sets the output voltage. The core tells it the power limit, for example lower on a 4S pack.\n"
                "7. PA9 and PA10 are grounded: they switch the chip's own USB-C pull-downs, which a power source must not have.\n"
                "8. RT1501 sits next to the converter.\n9. PC_TX and PC_RX are USART3."),
              output, lambda: pc_link("USB-C module", True),
              lambda: switches("USB-C module", [("USB-C", "SW1_N", "RQ_OUT1", "EN_OUT1", False)],
                "7. As built, the switch and RUN ask a computer on J601 to shut down first, and the controller cuts the power at most 30 s later, or at once if none is plugged in.\n   Bridge JP1701 to cut at once in hardware.\n")), 2),
    "lowvolt": ((lambda: module_link("low-voltage module", "STM32G030F6P6", LV_USE,
                "6. SCR_TX and SCR_RX are USART2, for the screen. The screen talks to this controller, which passes its messages on over BUS.\n"
                "7. RT1501 sits next to the 5 V converter. Every pin of the controller is used."),
              robot_power, rail_cutoff, screen,
              lambda: switches("low-voltage module", [("FAN", "SWF_N", "RQ_FAN", "FAN_EN", True), ("LIDAR", "SWL_N", "RQ_LID", "LID_EN", True)], "")), 2),
    "adjustable": ((lambda: module_link("adjustable supply module", "STM32G030F6P6", ADJ_USE, "6. RT1501 sits next to L1601.\n7. V_SET is PA6 (TIM3): a PWM signal that sets the output voltage. It has to run before RQ_ADJ goes high.\n8. PC_TX and PC_RX are USART2. Every pin of the controller is used."), adj_supply, input_switch, lambda: pc_link("adjustable supply module"),
              lambda: switches("adjustable supply module", [("OUTPUT", "SWV_N", "RQ_ADJ", "ADJ_EN", False)], "7. RQ_ADJ is pulled low on the adj_supply sheet, so this output is off until the controller has set its voltage.\n8. As built, the switch and RUN ask a computer on J601 to shut down first, and the controller cuts the power at most 30 s later, or at once if none is plugged in.\n   Bridge JP1701 to cut at once in hardware.\n")), 2),
    "passthrough": ((lambda: module_link("pass-through module", "STM32G030F6P6", SW_USE, "6. The core tells this module how many cells the pack has, for the lockout in note 6 of the claw sheet.\n7. RT1501 sits next to Q801.\n8. U1501 makes 5 V here, for the brake driver, and U1502 makes 3.3 V.", five=True), claw,
              lambda: switches("pass-through module", [("CLAW", "SWC_N", "RQ_CLAW", "M_EN", True)], "7. 330R because M_EN also supplies the lockout comparator, about 0.7 mA.\n")), 1),
    "motor": ((lambda: module_link("motor module", "STM32G030F6P6", MOT_USE,
                "6. U1501 makes 5 V here, for the brake driver, and U1502 makes 3.3 V. Its accuracy scales the motor voltage and the brake threshold.\n"
                "7. This module stops the motors when the core has been silent for 0.5 s. The short-circuit cutoff, the voltage ceiling and the brake work without its controller.\n"
                "8. RT1501 sits next to Q1101 and L1101. Firmware lowers the power above 90 C and stops at 105 C.\n"
                "9. Use this instead of the pass-through module for the claw. Do not connect the claw to both.", rail="+3V3A", five=True),
              motor_supply, motor, lambda: switches("motor module", [("MOTOR", "SWX_N", "RQ_MOT", "M_EN", True)], "", rail="+3V3A")), 2),
}
def main():
    if not all([build(NM(key), key, makers, k) for key, (makers, k) in BOARDS.items() if key in os.environ.get("ONLY", key)]): sys.exit(1)

def build(project, what, makers, _):
    global PROJECT
    PROJECT = project; out = os.path.join(sys.argv[1], what); os.makedirs(out, exist_ok=True); bad = 0
    def report(sh, errs):
        nonlocal bad
        if errs: print("%s: FAILED" % sh.name)
        for e in errs[:25]: print("    " + e)
        bad += len(errs)
    extra = {}                                              # (sheet, label) -> room that the label needs; the pages it names are only known after a first round
    for turn in range(6):
        LOCAL.clear(); subs = {sh.name: sh for sh in (unhook(f()) for f in makers)}; where, pages, refs = {}, [], {}
        for sh in subs.values():                            # the whole circuit is checked first, then cut into pages
            errs = bb.finalize(sh)
            for c in sh.comps:
                if c["sym"].units: continue
                if c["ref"] in refs: errs.append("duplicate reference " + c["ref"])
                refs[c["ref"]] = sh.name
            report(sh, errs)
            if errs: continue
            board = {l["name"] for l in sh.labels if l["name"] not in LOCAL}
            sh.texts = [(re.sub(r"\b(\w+) sheet('s)?", lambda m: NAMES[m[1]] + " page" + ("'s" if m[2] else "") if m[1] in NAMES else m[0], t).replace("on this sheet", "on this page"), x, y) for t, x, y in sh.texts]
            try: ps = pg.paginate(sh, NAMES[sh.name], CUTS.get(sh.name, ()), {k[1]: v for k, v in extra.items() if k[0] == sh.name}, SQUEEZE.get(sh.name, ()), BLOCKS.get(sh.name, ()), HANG.get(sh.name, ()))
            except (ValueError, AssertionError) as e: report(sh, [str(e)]); continue
            for p in ps:
                p.scope = {l["name"]: "" if l["name"] in board else sh.name for l in p.labels}; p.board = BOARD_TITLE[what]; p.source = sh.name; pages.append(p)
                for l in p.labels: where.setdefault((p.scope[l["name"]], l["name"]), set()).add(len(pages) + 1)
        if bad: break
        need = {}
        for i, p in enumerate(pages):
            for l in p.labels:
                to = where[(p.scope[l["name"]], l["name"])] - {i + 2}; l["kind"] = "global" if to else "local"
                need[(p.source, l["name"])] = max(need.get((p.source, l["name"]), 0), 5.0 + bb.CW * len(",".join(map(str, to))) + 2.2 if to else 2.0)
        if all(extra.get(k, 9.0) >= v for k, v in need.items()): break
        extra = need if turn < 3 else {k: max(v, extra.get(k, 0)) for k, v in need.items()}
    else: bad += 1; print("    the page numbers do not settle")
    if "--need" in sys.argv: print(sorted(((v, k[1]) for k, v in extra.items() if v > 13), reverse=True))
    if bad: print("CHECKS FAILED: %d problems, nothing written" % bad); return False
    flags = {}
    for (scope, nm), pgs in where.items():
        if len(pgs) > 1: flags.setdefault(nm, []).append(scope)
        elif not scope: print("    only on one page:", nm)
    for nm, sc in flags.items():
        if len(sc) > 1: bad += 1; print("    one name for several nets:", nm, sc)
    for p in pages:
        report(p, bb.finalize(p))
        if "--preview" in sys.argv: bb.preview(p, os.path.join(sys.argv[sys.argv.index("--preview") + 1], what + "_" + p.name + ".png"))
    root, sheets = index_sheets(pages, what); report(root, bb.finalize(root))
    if "--need" in sys.argv: print(sorted(((v, k[1]) for k, v in extra.items() if v > 13), reverse=True))
    if bad: print("CHECKS FAILED: %d problems, nothing written" % bad); return False
    ru = bb.U("file", PROJECT, "root")
    for f in os.listdir(out):                               # pages of an earlier run
        if f.endswith(".kicad_sch"): os.remove(os.path.join(out, f))
    def write(sh, name, path, **k):
        f = os.path.join(out, name); bb.write_sheet(sh, f, PROJECT, path, **k)
        t = pg.scaled(open(f).read(), sh.scale).replace('"BusBar:', '"%s:' % PROJECT).replace(bb.q(bb.U("file", sh.name)), bb.q(bb.U("file", PROJECT, sh.name)), 1).replace('(date "2026-12-27")', '(date "2026-12-28")')
        open(f, "w").write(t)
    write(root, PROJECT + ".kicad_sch", "/" + ru, root=True, sheets=sheets)
    for p, d in zip(pages, sheets): write(p, d["file"], "/%s/%s" % (ru, d["uuid"]))
    used = {(c["sym"].name, p.scale): (c["sym"], p.scale) for p in pages for c in p.comps}.values()
    open(os.path.join(out, PROJECT + ".kicad_sym"), "w").write('(kicad_symbol_lib (version 20220914) (generator kicad_symbol_editor)\n' + "\n".join(pg.scaled(y.lib(""), k, True).replace('(symbol "%s' % y.name, '(symbol "%s%s' % (y.name, pg.tag(k))) for y, k in sorted(used, key=lambda u: (u[0].name, u[1]))) + "\n)\n")
    open(os.path.join(out, "sym-lib-table"), "w").write('(sym_lib_table\n  (version 7)\n  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.kicad_sym")(options "")(descr ""))\n)\n' % (PROJECT, PROJECT))
    pro = os.path.join(out, PROJECT + ".kicad_pro"); d = json.load(open(pro)) if os.path.exists(pro) else {"meta": {"filename": PROJECT + ".kicad_pro", "version": 1}}
    d.setdefault("schematic", {}).setdefault("drawing", {}).update(intersheets_ref_show=True, intersheets_ref_own_page=False, intersheets_ref_short=False, intersheets_ref_prefix="[", intersheets_ref_suffix="]")
    d["schematic"]["page_layout_descr_file"] = "../BattHub.kicad_wks"; open(os.path.join(sys.argv[1], "BattHub.kicad_wks"), "w").write(pg.drawing_sheet())
    json.dump(d, open(pro, "w"), indent=2); print("%-12s %2d pages, all checks passed; scales: %s" % (what, len(pages) + 1, ", ".join("%s %g" % (p.name, p.scale) for p in pages))); return True

if __name__ == "__main__":
    main()
