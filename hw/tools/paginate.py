"""Drawing style: many small pages rather than a few large ones.

Takes a checked sheet, cuts it where asked, and spreads its pieces evenly over A4 pages with notes in 2 mm type.
A net that is on more than one page of a board gets a global label, a net that stays on one page a local one.
"""
import math, textwrap
import kicad_lib as bb
from kicad_lib import Sheet, r4, tbox, lbox, pin_pos

W, H = 297.0, 210.0
X0, Y0, X1, Y1 = 13.0, 13.5, 284.0, 196.0           # drawing area
TBX, TBY = 175.0, 163.5                              # corner of the area kept free for the title block
NOTE = 2.0                                           # height of the notes' type
GAP = 13.0
up = lambda v, g=2.54: math.ceil(v / g - 1e-6) * g

class Piece:
    def __init__(s): s.comps, s.labels, s.segs, s.ncs, s.texts = [], [], [], [], []
    def box(s):
        b = []
        for c in s.comps:
            q = c["sym"].bbox; b.append((c["x"] + q[0], c["y"] - q[3], c["x"] + q[2], c["y"] - q[1]))
            b += [tbox(t, x, y, j) for t, x, y, j, hid in bb.text_items(c) if not hid]
        b += [lbox(l) for l in s.labels]
        b += [(min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])) for p, q in s.segs]
        b += [bb.note_box(*t) for t in s.texts]
        return min(q[0] for q in b), min(q[1] for q in b), max(q[2] for q in b), max(q[3] for q in b)

def _groups(s, segs):
    par = {}
    def f(x):
        par.setdefault(x, x)
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for a, b in segs: par[f(a)] = f(b)
    return f

def _netname(s, segs):
    """For every connected group of wires: (label name, intended net, is a power net)."""
    f = _groups(s, segs); out = {}
    for c in s.comps:
        for p in c["sym"].unit_pins(c["unit"]):
            g = f(pin_pos(c, p))
            if c["txt"] == "pwr":
                if c["value"] != "PWR_FLAG": out[g] = (c["value"], c["value"], True)
            elif c["nets"].get(p[0]): out.setdefault(g, (c["nets"][p[0]], c["nets"][p[0]], False))
    for l in s.labels:
        g = f((l["x"], l["y"]))
        if not out.get(g, (0, 0, False))[2]: out[g] = (l["name"], l["net"], False)
    return lambda pt: out[f(pt)]

def cut(s, axis, at, lo=-1e9, hi=1e9):
    """Cut every wire that crosses the line x = at (axis 'x') or y = at (axis 'y') between lo and hi, and label both ends."""
    name = _netname(s, s.segs); i = 0 if axis == "x" else 1; new = []; ends = []
    for a, b in s.segs:
        if a[1 - i] == b[1 - i] and min(a[i], b[i]) < at < max(a[i], b[i]) and lo < a[1 - i] < hi:
            a, b = sorted((a, b)); nm, net, pw = name(a); assert not pw, ("cut through a power net", nm, a, b)
            m, m2 = [((r4(at + e), a[1]) if i == 0 else (a[0], r4(at + e))) for e in (0, .001)]             # .001 keeps the two ends apart until they are placed
            ends += [(a, m, nm, net, (0, 270)[i]), (b, m2, nm, net, (180, 90)[i])]
        else: new.append((a, b))
    s.segs = new; assert ends, ("nothing to cut", s.name, axis, at)
    for node, m, nm, net, ang in ends:
        f = _groups(s, s.segs); deg = sum(node in sg for sg in s.segs)
        if deg >= 2 and any(l["name"] == nm and f((l["x"], l["y"])) == f(node) for l in s.labels): continue       # this side has the label already
        s.segs.append((node, m)); s.labels.append(dict(name=nm, shape="passive", x=m[0], y=m[1], ang=ang, net=net))

def pieces(s):
    f = _groups(s, s.segs)
    par = {}
    def h(x):
        par.setdefault(x, x)
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for i, c in enumerate(s.comps):
        for p in c["sym"].unit_pins(c["unit"]): par[h(f(pin_pos(c, p)))] = h(("c", i))
    for i, l in enumerate(s.labels): par[h(f((l["x"], l["y"])))] = h(("l", i))
    G = {}
    for i, c in enumerate(s.comps): G.setdefault(h(("c", i)), Piece()).comps.append(c)
    for i, l in enumerate(s.labels): G.setdefault(h(("l", i)), Piece()).labels.append(l)
    for sg in s.segs: G[h(f(sg[0]))].segs.append(sg)
    for p in s.ncs: G[h(f((r4(p[0]), r4(p[1]))))].ncs.append((r4(p[0]), r4(p[1])))
    out = [p for p in G.values() if p.comps or len({l["name"] for l in p.labels}) > 1]; notes = ""     # a wire between two labels of one name is not needed
    for t in s.texts:
        if t[0].startswith("NOTES"): notes = t[0]; continue
        def far(p):                                         # a caption belongs to the circuit right below it
            b = p.box(); return max(b[0] - t[1], t[1] - b[2], 0) + max(b[1] - t[2], 0) + 5 * max(t[2] - b[1], 0)
        p = min(out, key=far); p.texts.append(tuple(t[:3]) + (1.8,))
    return out, notes

def wrap(notes, width, size=NOTE):
    n = int(width / (bb.CW / 1.27 * size)); out = []
    for ln in notes.split("\n"):
        if ln.startswith("   ") and out: out[-1] += " " + ln.strip()
        elif ln.strip(): out.append(ln.strip())
    return "\n".join("\n".join(textwrap.wrap(p, n, subsequent_indent="     " if p[:1].isdigit() else "")) for p in out)

def hgt(r): return max(b[3] - b[1] for _, b in r)
def wid(r): return sum(b[2] - b[0] for _, b in r) + GAP * (len(r) - 1)
class Page:
    """Rows of pieces, filled in reading order. Beside one tall piece, the space above the title block takes small ones."""
    def __init__(s): s.rows, s.side = [], []
    def fits(s, rows, side):
        y = Y0; edge = TBX if side else X1
        if side and (len(rows) != 1 or sum(hgt([t]) + GAP for t in side) - GAP > TBY - Y0): return False
        if side and wid(rows[0]) + GAP + max(wid([t]) for t in side) > X1 - X0 - 8: return False
        for r in rows:
            y2 = y + hgt(r)
            if y2 > Y1 or wid(r) > ((TBX if y2 > TBY else X1) - X0): return False
            y = y2 + GAP
        return True
    def add(s, t):
        opts = [(s.rows[:i] + [s.rows[i] + [t]] + s.rows[i + 1:], s.side) for i in range(len(s.rows))] + [(s.rows + [[t]], s.side)]
        if s.rows and hgt(s.rows[0]) > 90 and len(s.rows[0]) == 1: opts.append((s.rows, s.side + [t]))
        for rows, side in opts:
            if s.fits(rows, side): s.rows, s.side = rows, side; return True
        return False

def place(ps, order=None):
    boxes = [(p, p.box()) for p in ps]
    boxes.sort(key=lambda t: (round(t[1][1] / 25), t[1][0]))
    if order: boxes = [boxes[i] for i in order]
    pages, big = [], []
    for t in boxes:
        if any(p.add(t) for p in pages): continue            # the first page with room
        p = Page()
        if p.add(t): pages.append(p)
        else: big.append("piece too large: %s %.0f x %.0f at %.0f,%.0f" % ([c["ref"] for c in t[0].comps if not c["sym"].power][:3] + [l["name"] for l in t[0].labels][:3], t[1][2] - t[1][0], t[1][3] - t[1][1], t[1][0], t[1][1]))
    if big: raise ValueError("\n    ".join(big))
    return pages

def paginate(s, short, cuts=(), order=None, extra={}):
    """extra: label name -> room for its flag and page numbers, from an earlier round."""
    for c in cuts: cut(s, *c)
    for l in s.labels: l["extra"] = extra.get(l["name"], 9.0)
    ps, notes = pieces(s); pages = place(ps, order); out = []
    for k, pg in enumerate(pages):
        rows = pg.rows; sh = Sheet(s.name if k == 0 else "%s_%d" % (s.name, k + 1), "", base=s.base, paper=("A4", W, H)); out.append(sh); sh.section = short
        used = sum(hgt(r) for r in rows); note = None; free = Y1 - Y0 - used - GAP * len(rows)
        if notes and k == len(pages) - 1 and not pg.side:   # notes go under the circuit if there is room beside the title block, otherwise on their own page
            t = wrap(notes, TBX - X0 - 6); hn = (t.count("\n") + 1) * NOTE * 1.65
            if hn < free - 6: note, notes = (t, hn), ""
        pos = None; y1 = Y1 - (note[1] + GAP if note else 0)
        while pos is None:
            pos = []; sp = (y1 - Y0 - used) / (len(rows) + 1); y = Y0 + sp; assert sp >= 0, s.name; y1 -= 2
            for r in rows:
                h = hgt(r); right = TBX if y + h > TBY else X1
                if pg.side: sx = (X1 - X0 - wid(r) - max(wid([t]) for t in pg.side)) / 3; sx = min(sx, TBX - X0 - wid(r)) if y + h > TBY else sx; right = X0 + wid(r) + 2 * sx
                sx = (right - X0 - sum(b[2] - b[0] for _, b in r)) / (len(r) + 1); x = X0 + sx
                if sx < 0: pos = None; break
                if y + h > TBY and x + sum(b[2] - b[0] for _, b in r) > TBX: pos = None; break
                for p, b in r: pos.append((p, b, x, y + (h - (b[3] - b[1])) / 2 * (len(r) > 1))); x += b[2] - b[0] + sx
                y += h + sp
        if pg.side:
            sp = (TBY - Y0 - sum(hgt([t]) for t in pg.side)) / (len(pg.side) + 1); y = Y0 + sp; x0 = max(x_ + b[2] - b[0] for p, b, x_, _ in pos)
            for p, b in pg.side: pos.append((p, b, x0 + (X1 - x0 - (b[2] - b[0])) / 2, y)); y += hgt([(p, b)]) + sp
        for p, b, x, y in pos:
            dx, dy = round((x - b[0]) / 2.54) * 2.54, round((y - b[1]) / 2.54) * 2.54; m = lambda q: (round(q[0] + dx, 2), round(q[1] + dy, 2))
            for c in p.comps:
                c["x"], c["y"] = m((c["x"], c["y"]))
                if isinstance(c["txt"], tuple): t = c["txt"]; c["txt"] = (t[0] + dx, t[1] + dy, t[2], t[3] + dx, t[4] + dy, t[5])
                sh.comps.append(c)
            for l in p.labels: l["x"], l["y"] = m((l["x"], l["y"])); sh.labels.append(l)
            sh.wires += [(m(a), m(c)) for a, c in p.segs]; sh.ncs += [m(q) for q in p.ncs]
            for t in p.texts: sh.texts.append((t[0],) + m(t[1:3]) + (t[3],))
        if note: sh.texts.append((note[0], X0 + 3, Y1 - note[1], NOTE))
        sh.wires = merge(sh.wires)
    if notes:                                               # a page of their own, in the largest type that fits
        sh = Sheet(s.name + "_notes", "", base=s.base, paper=("A4", W, H)); sh.section = short; sh.isnotes = True; out.append(sh)
        for z, right, bottom in [(z / 10, *e) for z in range(28, 19, -2) for e in ((X1, TBY), (TBX, Y1))]:
            t = wrap(notes, right - X0 - 12, z)
            if (t.count("\n") + 1) * z * 1.65 < bottom - Y0 - 8: break
        else: raise AssertionError("notes too long: " + s.name)
        sh.texts.append((t, X0 + 6, Y0 + 6, z))
    n = len([p for p in out if not getattr(p, "isnotes", 0)])
    for i, p in enumerate(out):
        p.stubbed = True; p.title = short + (", notes" if getattr(p, "isnotes", 0) else " (%d of %d)" % (i + 1, n) if n > 1 else "")
        p.sheetboxes.append(("title block", (TBX + 2, TBY + 2, W - 13, H - 13)))
    return out

def merge(wires):
    """Join straight pieces of wire that touch end to end, so that the file has no needless breaks. Junctions are worked out again later."""
    lines = {}
    for a, b in wires:
        a, b = sorted((a, b)); k = ("v", a[0]) if a[0] == b[0] else ("h", a[1]); lines.setdefault(k, []).append((a[1], b[1]) if k[0] == "v" else (a[0], b[0]))
    out = []; hp = {p for a, b in wires if a[1] == b[1] for p in (a, b)}; vp = {p for a, b in wires if a[0] == b[0] for p in (a, b)}; corner = hp & vp
    for (d, c), l in lines.items():
        l.sort(); cur = list(l[0])
        for a, b in l[1:] + [(1e9, 1e9)]:
            if a == cur[1] and ((c, a) if d == "v" else (a, c)) not in corner: cur[1] = b
            else: out.append(((c, cur[0]), (c, cur[1])) if d == "v" else ((cur[0], c), (cur[1], c))); cur = [a, b]
    return out
