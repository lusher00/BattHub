#!/usr/bin/env python3
"""Writes hw/BattHub.3dshapes: simple 3D shapes for the parts that KiCad's own library has no model of.

python3 hw/tools/gen_models.py hw/BattHub.3dshapes
They are for pictures and for a feel of the size. Heights and outlines follow the data sheets roughly, so do not design a housing from them.
"""
import math, os, sys
COL = {"green": (.06, .36, .13), "black": (.035, .035, .04), "grey": (.16, .16, .17), "metal": (.78, .78, .76), "gold": (.83, .62, .22), "yellow": (.93, .66, .04), "white": (.9, .9, .87),
       "red": (.65, .03, .03), "steel": (.6, .61, .63), "ceramic": (.82, .8, .72), "hole": (.01, .01, .01)}
class M:                                                         # mm; x right, y up the board (KiCad's footprint y is the other way), z away from the board
    def __init__(s, name): s.name, s.f = name, []
    def poly(s, c, pts, faces): s.f.append((c, pts, faces)); return s
    def prism(s, c, pts, z1, z2):                                # outline counterclockwise in x, y
        n = len(pts); return s.poly(c, [(x, y, z1) for x, y in pts] + [(x, y, z2) for x, y in pts], [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])
    def box(s, c, x1, y1, z1, x2, y2, z2, b=0):                  # b: bevel on the top edges
        x1, x2 = sorted((x1, x2)); y1, y2 = sorted((y1, y2)); z1, z2 = sorted((z1, z2)); r = lambda d, z: [(x1 + d, y1 + d, z), (x2 - d, y1 + d, z), (x2 - d, y2 - d, z), (x1 + d, y2 - d, z)]
        L = [r(0, z1), r(0, z2 - b)] + ([r(b, z2)] if b else []); f = [(3, 2, 1, 0), tuple(4 * (len(L) - 1) + i for i in range(4))]
        for k in range(len(L) - 1): f += [(4 * k + i, 4 * k + (i + 1) % 4, 4 * k + 4 + (i + 1) % 4, 4 * k + 4 + i) for i in range(4)]
        return s.poly(c, sum(L, []), f)
    def cyl(s, c, x, y, z, r, h, axis="z", n=28, r2=None):       # starts at x, y, z and runs h along the axis
        r2 = r if r2 is None else r2; P = lambda a, q, t: {"z": (x + q * math.cos(a), y + q * math.sin(a), z + t), "y": (x + q * math.sin(a), y + t, z + q * math.cos(a)), "x": (x + t, y + q * math.cos(a), z + q * math.sin(a))}[axis]
        A = [2 * math.pi * (i + .5) / n for i in range(n)]; return s.poly(c, [P(a, r, 0) for a in A] + [P(a, r2, h) for a in A], [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])
    def ring(s, c, x, y, z, r1, r2, h, n=36):
        p = []; A = [2 * math.pi * i / n for i in range(n)]
        for q, t in ((r1, 0), (r2, 0), (r2, h), (r1, h)): p += [(x + q * math.cos(a), y + q * math.sin(a), z + t) for a in A]
        return s.poly(c, p, [(k * n + i, k * n + (i + 1) % n, (k + 1) % 4 * n + (i + 1) % n, (k + 1) % 4 * n + i) for k in range(4) for i in range(n)])
    def write(s, d):
        o = ["#VRML V2.0 utf8", "# BattHub, written by gen_models.py"]; seen = set()
        for c, pts, faces in s.f:
            shiny = c in ("metal", "gold", "steel"); m = "material USE %s" % c if c in seen else "material DEF %s Material { diffuseColor %g %g %g specularColor %s shininess %g }" % ((c,) + COL[c] + ("0.7 0.7 0.7" if shiny else "0.1 0.1 0.1", .6 if shiny else .2)); seen.add(c)
            o.append("Shape { appearance Appearance { %s } geometry IndexedFaceSet { solid FALSE creaseAngle 0.6 coord Coordinate { point [%s] } coordIndex [%s] } }" %
                     (m, ", ".join("%.4f %.4f %.4f" % tuple(v / 2.54 for v in p) for p in pts), " ".join(",".join(map(str, f)) + ",-1," for f in faces)))
        open(os.path.join(d, s.name + ".wrl"), "w").write("\n".join(o) + "\n")
ALL = []
def new(n): ALL.append(M(n)); return ALL[-1]

def terminals():
    T = {"2.54": (1.2, 10.1, 6.6, 1.9), "3.5": (1.2, 9.2, 7.2, 1.0), "5.08": (1.3, 12.2, 8.6, 1.0)}
    for pitch, n in [("2.54", n) for n in (2, 3, 4, 5, 6)] + [("3.5", 2), ("5.08", 2), ("5.08", 3), ("5.08", 4)]:
        rear, depth, H, ex = T[pitch]; p = float(pitch); W = n * p + ex; x0 = (n - 1) * p / 2 - W / 2; x1 = x0 + W; y0, y1 = rear, rear - depth; t = .8; m = new("KF2EDGR-%s-%dP" % (pitch, n)); q = .3 if p < 3 else .5
        m.box("green", x0, y0, 0, x1, y0 - 2.6, H).box("green", x0, y0 - 2.6, 0, x1, y1, t).box("green", x0, y0 - 2.6, H - t, x1, y1, H).box("green", x0, y0 - 2.6, t, x0 + t, y1, H - t).box("green", x1 - t, y0 - 2.6, t, x1, y1, H - t)
        for i in range(n):
            x = i * p; m.box("metal", x - q, -q, -3, x + q, q, .5).box("metal", x - q, y0 - 2.6, H / 2 - q, x + q, y1 + 1.2, H / 2 + q)
            m.box("green", x - p * .28, y0 - 2, H, x + p * .28, y1, H + .5)
    n, p, W, D, H, t = 4, 5.08, 4 * 5.08 + 1, 8.4, 12, .8; x0 = 1.5 * p - W / 2; x1 = x0 + W; y0, y1 = 1.3, 1.3 - D; m = new("KF2EDGV-5.08-4P")
    m.box("green", x0, y0, 0, x1, y1, 3.2).box("green", x0, y0, 3.2, x1, y0 - t, H).box("green", x0, y1, 3.2, x1, y1 + t, H).box("green", x0, y0 - t, 3.2, x0 + t, y1 + t, H).box("green", x1 - t, y0 - t, 3.2, x1, y1 + t, H)
    for i in range(n): m.box("metal", i * p - .5, -.5, -3, i * p + .5, .5, .5).box("metal", i * p - .5, (y0 + y1) / 2 - .5, 3, i * p + .5, (y0 + y1) / 2 + .5, H - 1.5); m.box("green", i * p - 1.3, y1, 0, i * p + 1.3, y1 - .5, H)

def flat(name, w, h, z, pads, dot=True, exposed=None):            # QFN style: body, metal pad ends, pin 1 mark
    m = new(name); m.box("black", -w / 2, -h / 2, .03, w / 2, h / 2, z, .04)
    for x, y, a, b in pads: m.box("metal", x - a / 2, y - b / 2, 0, x + a / 2, y + b / 2, .22)
    if dot: m.cyl("grey", -w / 2 + .5, h / 2 - .5, z - .01, .18, .02)
    return m
def ics():
    side = lambda n, p, x, l=.4, w=.24: [(s * x, (i - (n - 1) / 2) * p, l, w) for i in range(n) for s in (-1, 1)]; swap = lambda P: [(y, x, b, a) for x, y, a, b in P]
    flat("QFN-18_TCPP02", 3.5, 3.5, .9, side(5, .5, 1.57) + swap(side(4, .5, 1.57))); flat("QFN-16_3x3", 3, 3, .9, side(4, .5, 1.32) + swap(side(4, .5, 1.32)))
    flat("QFN-36_5x6", 5, 6, .9, side(10, .5, 2.32) + swap(side(8, .5, 2.82))); flat("VQFN-29_RRX", 6, 6, .95, side(10, .5, 2.82) + swap(side(9, .5, 2.82)))
    flat("WSON-12_DRR", 3, 3, .8, side(6, .5, 1.32)); flat("VSON-10_DRC", 3, 3, .9, side(5, .5, 1.32))
    def gull(name, w, h, z, n, p, span, skip=()):
        m = new(name); m.box("black", -w / 2, -h / 2, .1, w / 2, h / 2, z, .12); m.cyl("grey", -w / 2 + .6, h / 2 - .6, z - .01, .25, .02)
        for i in range(2 * n):
            if i + 1 in skip: continue
            s = -1 if i < n else 1; y = (n - 1) * p / 2 - p * (i if i < n else 2 * n - 1 - i); a = span / 2; m.box("metal", s * a, y - .11, 0, s * (a - .6), y + .11, .15).box("metal", s * (a - .6), y - .11, 0, s * (a - .75), y + .11, z * .55).box("metal", s * (a - .6), y - .11, z * .55 - .15, s * (w / 2), y + .11, z * .55)
    gull("VSSOP-19_DGX", 3, 5.1, 1.05, 10, .5, 4.9, (16,)); gull("HTSSOP-38_DCP", 4.4, 9.7, 1.15, 19, .5, 6.4)

def passives():
    def ind(name, w, h, z, pw, ph): m = new(name); m.box("grey", -w / 2, -h / 2, .1, w / 2, h / 2, z, .5); [m.box("metal", s * (w / 2 + .05), -ph / 2, 0, s * (w / 2 - pw), ph / 2, 1.6) for s in (-1, 1)]
    ind("L_Bourns_SRP1265A", 13.5, 12.5, 6.2, 2.3, 4.5); ind("L_Bourns_SRP7028A", 7.3, 6.6, 2.8, 1.5, 3)
    m = new("L_Bourns_SRN8040TA"); m.prism("grey", [(-4, -2.6), (-2.6, -4), (2.6, -4), (4, -2.6), (4, 2.6), (2.6, 4), (-2.6, 4), (-4, 2.6)], .2, 4); m.cyl("black", 0, 0, 3.99, 3.2, .06); [m.box("metal", s * 4, -2.4, 0, s * 2, 2.4, .25) for s in (-1, 1)]
    for name, w, h, z, c in (("Fuse_1812", 4.5, 3.2, .8, "green"), ("Fuse_NANO2", 6.1, 2.7, 2.7, "white")):
        m = new(name); m.box(c, -w / 2 + .7, -h / 2 + .03, 0, w / 2 - .7, h / 2 - .03, z - .04); [m.box("metal", s * w / 2, -h / 2, 0, s * (w / 2 - .9), h / 2, z) for s in (-1, 1)]
    m = new("PicoBlade_53048-0410"); m.box("white", -1.5, 1.05, 0, 5.25, -1.6, 3.4).box("white", -1.5, -1.6, 0, 5.25, -4.45, .7).box("white", -1.5, -1.6, 2.7, 5.25, -4.45, 3.4).box("white", -1.5, -1.6, .7, -.9, -4.45, 2.7).box("white", 5.25, -1.6, .7, 4.65, -4.45, 2.7)
    for i in range(4): m.box("metal", i * 1.25 - .16, -1, 1.5, i * 1.25 + .16, -4, 1.85).box("metal", i * 1.25 - .16, -.16, -2, i * 1.25 + .16, .16, .3)
    m = new("Relay_G6K-2F"); m.box("white", -3.25, -5, .3, 3.25, 5, 5.2, .2).box("grey", -2.6, 3.9, 5.19, 2.6, 4.2, 5.22)
    for i in range(4):
        for s in (-1, 1): y = 3.81 - 2.54 * i; m.box("metal", s * 4.3, y - .2, 0, s * 3.2, y + .2, .25).box("metal", s * 3.4, y - .2, 0, s * 3.2, y + .2, 2)

def power():
    for k, plus, minus, L in (("M", 7.2, 0, 16.35), ("F", -7.2, 0, 15.35)):
        c = (plus + minus) / 2; s = 1 if plus > 0 else -1; m = new("XT60PW-" + k); X = lambda x: c + s * x; h = 8.1
        def shell(x, y1, y2, z1, z2, ch):                         # end profile in x, z with the two cut corners on the minus side
            p = [(X(-x), z1 + ch), (X(-x + ch), z1), (X(x), z1), (X(x), z2), (X(-x + ch), z2), (X(-x), z2 - ch)]; n = len(p); return [(a, y1, b) for a, b in p] + [(a, y2, b) for a, b in p], [tuple(range(n)), tuple(range(n, 2 * n))[::-1]] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        m.box("yellow", c - 7.75, -1.85, .3, c + 7.75, 6.5, 8.6, .3)
        if k == "M":
            P, F = shell(7.75, 6.5, L, .3, 8.6, 2.2); Q, G = shell(6.9, 7, L, 1.1, 7.8, 1.9); n = 6
            m.poly("yellow", P + Q, [f for f in F[2:]] + [tuple(j + 12 for j in f) for f in G[2:]] + [(6 + i, 6 + (i + 1) % n, 18 + (i + 1) % n, 18 + i) for i in range(n)]).poly("yellow", Q, [G[0]])
        else: m.poly("yellow", *shell(6.8, 6.5, L, 1.2, 7.7, 1.9))
        for x in (plus, minus):
            m.cyl("gold", x, 0, -2.6, 1.2, 3.2)
            if k == "M": m.cyl("gold", x, 7, 4.45, 1.75, L - 8.5, "y")
            else: m.cyl("gold", x, L - .05, 4.45, 2.2, .12, "y").cyl("hole", x, L + .02, 4.45, 1.75, .1, "y")
            m.box("metal", x + (3.15 if x == max(plus, minus) else -3.15) - .3, 5.2, -2, x + (3.15 if x == max(plus, minus) else -3.15) + .3, 6.8, .4)
        m = new("Lugs_M4_" + k)
        for x, o, col in ((plus, s, "red"), (minus, -s, "black" if k == "M" else "red")):     # the F one is the switch: both of its leads carry battery plus
            x += 3.8 * o; m.ring("metal", x, 2, .05, 2.15, 4.3, 1).box("metal", x - 2, 5.7, .05, x + 2, 9, 1.05).cyl("metal", x, 8.6, 2.1, 2.1, 1.2, "y").cyl(col, x, 9.6, 2.2, 2.9, 8, "y").cyl(col, x, 17.4, 2.2, 2.1, 7, "y")
            m.ring("steel", x, 2, 1.05, 2.1, 4, .8).cyl("steel", x, 2, 1.85, 3.9, 3, n=6).cyl("steel", x, 2, 4.8, 2, 2, n=24).cyl("steel", x, 2, -5, 3.9, 3.2, n=6)

if __name__ == "__main__":
    d = sys.argv[1]; os.makedirs(d, exist_ok=True); terminals(); ics(); passives(); power()
    for m in ALL: m.write(d)
    print("wrote %d models" % len(ALL))
