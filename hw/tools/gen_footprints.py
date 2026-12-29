#!/usr/bin/env python3
"""Writes hw/BattHub.pretty: the footprints that KiCad's own library does not have.

python3 hw/tools/gen_footprints.py hw/BattHub.pretty
Dimensions are in mm, from the maker's drawing named in each description. Every footprint is seen from the top, pin 1 at the top left.
"""
import os, sys
N = lambda v: ("%.4f" % v).rstrip("0").rstrip(".") if abs(v) > 1e-9 else "0"
class FP:
    def __init__(s, name, descr, kind): s.name, s.d, s.kind, s.o, s.pads = name, descr, kind, [], []
    def smd(s, n, x, y, w, h, layers="F.Cu F.Paste F.Mask", rr=None):
        s.pads.append((n, x, y, w, h)); shape = "roundrect" if rr is None or rr else "rect"; r = 0.25 if rr is None else rr
        s.o.append('  (pad "%s" smd %s (at %s %s) (size %s %s) (layers %s)%s)' % (n, shape, N(x), N(y), N(w), N(h), " ".join('"%s"' % l for l in layers.split()), " (roundrect_rratio %s)" % N(min(r, .1 / min(w, h) if w * h > 2 else r)) if shape == "roundrect" else ""))
    def paste(s, x, y, w, h): s.o.append('  (pad "" smd roundrect (at %s %s) (size %s %s) (layers "F.Paste") (roundrect_rratio 0.1))' % (N(x), N(y), N(w), N(h)))
    def hole(s, n, x, y, w, h, d):
        s.pads.append((n, x, y, w, h)); s.o.append('  (pad "%s" thru_hole %s (at %s %s) (size %s %s) (drill %s) (layers "*.Cu" "*.Mask")%s)' % (n, "roundrect" if n == "1" else "oval", N(x), N(y), N(w), N(h), N(d), " (roundrect_rratio 0.15)" if n == "1" else ""))
    def line(s, x1, y1, x2, y2, layer, w): s.o.append('  (fp_line (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (layer "%s"))' % (N(x1), N(y1), N(x2), N(y2), N(w), layer))
    def box(s, x1, y1, x2, y2, layer, w):
        for a in ((x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1)): s.line(*a, layer, w)
    def dot(s, x, y): s.o.append('  (fp_circle (center %s %s) (end %s %s) (stroke (width 0.12) (type solid)) (fill solid) (layer "F.SilkS"))' % (N(x), N(y), N(x + .15), N(y)))
    def body(s, x1, y1, x2, y2, gap=.25):                    # fab outline and courtyard around body and pads
        s.box(x1, y1, x2, y2, "F.Fab", .1); g = lambda v, up: (int(v / .05) + (1 if up else -1) * (abs(v / .05 - round(v / .05)) > 1e-6)) * .05
        X1 = min([x1] + [p[1] - p[3] / 2 for p in s.pads]) - gap; X2 = max([x2] + [p[1] + p[3] / 2 for p in s.pads]) + gap
        Y1 = min([y1] + [p[2] - p[4] / 2 for p in s.pads]) - gap; Y2 = max([y2] + [p[2] + p[4] / 2 for p in s.pads]) + gap
        s.box(g(X1, 0), g(Y1, 0), g(X2, 1), g(Y2, 1), "F.CrtYd", .05); s.lim = (X1, Y1, X2, Y2)
    def text(s):
        x1, y1, x2, y2 = s.lim; x = (x1 + x2) / 2
        f = '(effects (font (size 1 1) (thickness 0.15)))'
        return ['  (fp_text reference "REF**" (at %s %s) (layer "F.SilkS") %s)' % (N(x), N(y1 - .9), f), '  (fp_text value "%s" (at %s %s) (layer "F.Fab") %s)' % (s.name, N(x), N(y2 + .9), f),
                '  (fp_text user "${REFERENCE}" (at %s %s) (layer "F.Fab") %s)' % (N(x), N((y1 + y2) / 2), f)]
    def write(s, d):
        t = ['(footprint "%s" (version 20221018) (generator batthub)' % s.name, '  (layer "F.Cu")', '  (descr "%s")' % s.d, "  (attr %s)" % s.kind] + s.text() + s.o + [")", ""]
        open(os.path.join(d, s.name + ".kicad_mod"), "w").write("\n".join(t))
ALL = []
def fp(*a): ALL.append(FP(*a)); return ALL[-1]

def terminals():
    # pitch: hole, pad (w, h), pins to the rear body edge, body depth right-angle / vertical, extra width
    T = {"2.54": (1.4, 1.9, 2.6, 1.2, 10.1, None, 1.9), "3.5": (1.4, 2.4, 2.8, 1.3, 9.2, None, 1.0), "5.08": (1.6, 3.0, 3.0, 1.3, 12.2, 8.4, 1.0)}
    for k, pitch, n in [("R", "2.54", n) for n in (2, 3, 4, 5, 6)] + [("R", "3.5", 2), ("R", "5.08", 2), ("R", "5.08", 3), ("R", "5.08", 4), ("V", "5.08", 4)]:
        d, w, h, rear, dr, dv, ex = T[pitch]; p = float(pitch); depth = dr if k == "R" else dv; W = n * p + ex; x0 = (n - 1) * p / 2 - W / 2; y0, y1 = -rear, depth - rear
        f = fp("KF2EDG%s-%s-%dP" % (k, pitch, n), "Cixi Kefa KF2EDG%s-%s-%dP header for a pluggable screw terminal, %s. The plug and its wires leave at the bottom edge of this drawing." % (k, pitch, n, "right angle" if k == "R" else "vertical") if k == "R" else
               "Cixi Kefa KF2EDGV-%s-%dP header for a pluggable screw terminal, vertical. The plug goes on from above." % (pitch, n), "through_hole")
        for i in range(n): f.hole(str(i + 1), i * p, 0, w, h, d)
        f.body(x0, y0, x0 + W, y1, .5); a = .11
        for z in ((x0 - a, y0 - a, x0 - a, y1 + a), (x0 - a, y1 + a, x0 + W + a, y1 + a), (x0 + W + a, y1 + a, x0 + W + a, y0 - a)): f.line(*z, "F.SilkS", .12)
        f.dot(x0 - .55, 0)

def ics():
    f = fp("VSSOP-19_DGX", "TI DGX0019A, 19-pin VSSOP, 3 x 5.1 mm, 0.5 mm pitch, no pin 16 (drawing 4226944/A)", "smd")
    for i in range(20):
        if i + 1 != 16: f.smd(str(i + 1), -2.2 if i < 10 else 2.2, -2.25 + .5 * i if i < 10 else 2.25 - .5 * (i - 10), 1.45, .3)
    f.body(-1.5, -2.55, 1.5, 2.55); f.line(-1.3, -2.66, 1.5, -2.66, "F.SilkS", .12); f.line(-1.5, 2.66, 1.5, 2.66, "F.SilkS", .12); f.dot(-2.6, -2.75)
    f = fp("QFN-18_TCPP02", "ST QFN18L, 3.5 x 3.5 mm, 0.5 mm pitch (DS13787 figure 12)", "smd")
    for i in range(5): f.smd(str(i + 1), -1.55, -1 + .5 * i, .5, .3)
    for i in range(4): f.smd(str(i + 6), -.75 + .5 * i, 1.55, .3, .5)
    for i in range(5): f.smd(str(i + 10), 1.55, 1 - .5 * i, .5, .3)
    for i in range(4): f.smd(str(i + 15), .75 - .5 * i, -1.55, .3, .5)
    f.smd("19", 0, 0, 2.2, 2.2, "F.Cu F.Mask", 0)
    for x in (-.55, .55):
        for y in (-.55, .55): f.paste(x, y, .9, .9)
    f.body(-1.75, -1.75, 1.75, 1.75)
    for sx, sy in ((1, 1), (1, -1), (-1, 1)): f.line(sx * 1.86, sy * 1.86, sx * 1.86, sy * 1.4, "F.SilkS", .12); f.line(sx * 1.86, sy * 1.86, sx * 1.2, sy * 1.86, "F.SilkS", .12)
    f.dot(-2.1, -1.6)
    f = fp("WSON-12_DRR0012E", "TI DRR0012E, 12-pin WSON, 3 x 3 mm, 0.5 mm pitch, pad 1.3 x 2.5 mm (drawing 4224874/B)", "smd")
    for i in range(12): f.smd(str(i + 1), -1.39 if i < 6 else 1.39, -1.25 + .5 * i if i < 6 else 1.25 - .5 * (i - 6), .62, .25)
    f.smd("13", 0, 0, 1.3, 2.5, "F.Cu F.Mask", 0)
    for y in (-.63, .63): f.paste(0, y, 1.2, 1.08)
    f.body(-1.5, -1.5, 1.5, 1.5); f.line(-1.3, -1.61, 1.5, -1.61, "F.SilkS", .12); f.line(-1.5, 1.61, 1.5, 1.61, "F.SilkS", .12); f.dot(-1.95, -1.25)
    f = fp("L_Bourns_SRP1265A", "Bourns SRP1265A shielded inductor, 13.5 x 12.5 mm, 6.2 mm tall, maker's recommended layout", "smd")
    for n, x in (("1", -5.55), ("2", 5.55)): f.smd(n, x, 0, 3.1, 5.0, rr=0)
    f.body(-6.75, -6.25, 6.75, 6.25)
    for y in (-1, 1): f.line(-6.86, y * 6.36, 6.86, y * 6.36, "F.SilkS", .12)
    for x in (-1, 1):
        for y in (-1, 1): f.line(x * 6.86, y * 6.36, x * 6.86, y * 2.9, "F.SilkS", .12)

def relay():
    f = fp("Relay_G6K-2F", "Omron G6K-2F DPDT relay, 6.5 x 10 mm, pins numbered 1 to 8 as in Omron's data sheet (KiCad's own footprint names them by contact)", "smd")
    for i in range(4): f.smd(str(i + 1), -3.5, -3.81 + 2.54 * i, 2.0, 0.8); f.smd(str(8 - i), 3.5, -3.81 + 2.54 * i, 2.0, 0.8)
    f.body(-3.35, -5.05, 3.35, 5.05); f.line(-3.35, -5.16, 3.35, -5.16, "F.SilkS", .12); f.line(-3.35, 5.16, 3.35, 5.16, "F.SilkS", .12); f.dot(-4.9, -3.81)

def provisional():
    """Body size and pin count are from the data sheets, the pads are not: TI's package drawings are still to be read."""
    f = fp("HTSSOP-38_DCP", "PROVISIONAL, exposed pad size not checked: TI DCP0038 HTSSOP, 4.4 x 9.7 mm, 0.5 mm pitch", "smd")
    for i in range(38): f.smd(str(i + 1), -2.85 if i < 19 else 2.85, -4.5 + .5 * i if i < 19 else 4.5 - .5 * (i - 19), 1.5, .3)
    f.smd("39", 0, 0, 2.7, 4.7, "F.Cu F.Mask", 0); f.body(-2.2, -4.85, 2.2, 4.85); f.dot(-3.9, -4.5)
    f = fp("VQFN-29_RRX", "PROVISIONAL, do not route: only the 6 x 6 mm body and the pin count of TI RRX0029B are right", "smd")
    for i in range(8): f.smd(str(i + 1), -2.85, -2.275 + .65 * i, .8, .35)
    for i in range(7): f.smd(str(i + 9), -1.95 + .65 * i, 2.85, .35, .8)
    for i in range(7): f.smd(str(i + 16), 2.85, 1.95 - .65 * i, .8, .35)
    for i in range(7): f.smd(str(i + 23), 1.95 - .65 * i, -2.85, .35, .8)
    f.smd("30", 0, 0, 3, 3, "F.Cu F.Mask", 0); f.body(-3, -3, 3, 3); f.dot(-3.6, -2.275)

def main():
    d = sys.argv[1]; os.makedirs(d, exist_ok=True); terminals(); ics(); relay(); provisional()
    for f in ALL: f.write(d)
    print("wrote %d footprints" % len(ALL))
main()
