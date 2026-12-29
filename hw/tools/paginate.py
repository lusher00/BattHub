"""Drawing style: one circuit, whole, on one page. A4 if it fits, otherwise A3; the title block and the notes grow with the page.

Takes a checked sheet and spreads its circuits evenly over one page.
A net that is on more than one page of a board gets a global label, a net that stays on one page a local one.
"""
import math, random, textwrap
import numpy as np
from scipy.ndimage import binary_dilation
from scipy.signal import fftconvolve
import kicad_lib as bb
from kicad_lib import Sheet, r4, tbox, lbox, pin_pos

W, H = 297.0, 210.0
X0, Y0, X1, Y1 = 13.0, 13.5, 284.0, 196.0           # drawing area
TBX, TBY = 155.0, 160.0                              # corner of the area kept free for the title block
NOTE = 2.0                                           # height of the notes' type
U = 2.54
PAPER = {"A4": (1, 297.0, 210.0), "A3": (1.35, 420.0, 297.0)}      # scale of the notes, width, height
TB = (130.0, 34.0)                                   # title block, the same on every page: KiCad has one drawing sheet per project
up = lambda v, g=2.54: math.ceil(v / g - 1e-6) * g

class Piece:
    def __init__(s): s.comps, s.labels, s.segs, s.ncs, s.texts = [], [], [], [], []
    def items(s):
        b = []
        for c in s.comps:
            q = c["sym"].bbox; b.append((c["x"] + q[0], c["y"] - q[3], c["x"] + q[2], c["y"] - q[1]))
            b += [tbox(t, x, y, j) for t, x, y, j, hid in bb.text_items(c) if not hid]
        b += [lbox(l) for l in s.labels]
        b += [(min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])) for p, q in s.segs]
        b += [bb.note_box(*t) for t in s.texts]
        return b
    def box(s):
        b = s.items(); return min(q[0] for q in b), min(q[1] for q in b), max(q[2] for q in b), max(q[3] for q in b)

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

def squeeze(s, axis, at, d, lo=-1e9, hi=1e9):
    """Take d mm out of an empty stretch: everything beyond the line moves back, if lo < its other coordinate < hi."""
    i = 0 if axis == "x" else 1; m = lambda q: tuple(r4(v - d) if n == i and v > at and lo < q[1 - i] < hi else v for n, v in enumerate(q))
    for c in s.comps:
        beyond = (c["x"], c["y"])[i] > at and lo < (c["x"], c["y"])[1 - i] < hi; c["x"], c["y"] = m((c["x"], c["y"]))
        if beyond and isinstance(c["txt"], tuple): t = list(c["txt"]); t[i] -= d; t[3 + i] -= d; c["txt"] = tuple(t)
    for l in s.labels: l["x"], l["y"] = m((l["x"], l["y"]))
    s.segs = [(m(a), m(b)) for a, b in s.segs]; s.ncs = [m(q) for q in s.ncs]; s.texts = [(t[0],) + m(t[1:3]) + tuple(t[3:]) for t in s.texts]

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

def mask(p, b, solid=True):
    """The grid cells that a piece covers. Gaps between its parts count as covered, so that nothing else is put inside a circuit; open corners stay free."""
    i0, j0 = math.floor(b[0] / U), math.floor(b[1] / U); w, h = math.ceil(b[2] / U) - i0, math.ceil(b[3] / U) - j0; m = np.zeros((h, w), bool)
    for q in p.items(): m[int(q[1] / U - j0):max(math.ceil(q[3] / U - j0), int(q[1] / U - j0) + 1), int(q[0] / U - i0):max(math.ceil(q[2] / U - i0), int(q[0] / U - i0) + 1)] = True
    A = np.maximum.accumulate; m |= A(m, 1) & A(m[:, ::-1], 1)[:, ::-1] & A(m, 0) & A(m[::-1], 0)[::-1]
    return m, i0, j0

def arrange(ps, paper, note, gap, seed, sheet):
    """Puts every piece on one page, near its place in the original drawing. None if they do not fit with this gap."""
    k, pw, ph = paper; cols, rows = int((pw - 24.2) / U), int((ph - 24.2) / U); rnd = random.Random(seed); occ = np.zeros((rows, cols), bool)
    occ[int((ph - 13 - TB[1]) / U) - 5:, int((pw - 13 - TB[0]) / U) - 6:] = True      # title block
    out = []; todo = [(p, *mask(p, b), b) for p, b in ps]; todo.sort(key=lambda t: -t[1].size * (rnd.uniform(.5, 1.5) if seed else 1))
    if note:                                                # the notes go to the bottom left
        m = np.ones((math.ceil(note[2] / U), math.ceil(note[1] / U)), bool); j = rows - m.shape[0]
        if j < 0 or m.shape[1] > cols or occ[j:, :m.shape[1]].any(): return None
        occ[j:, :m.shape[1]] = True; out.append((None, 0, j))
    sx0, sy0, sx1, sy1 = sheet
    for p, m, i0, j0, b in todo:
        g = np.pad(m, gap); g = binary_dilation(g, iterations=gap) if gap else g; h, w = m.shape
        if h > rows or w > cols: return None
        o = np.pad(occ, gap); free = fftconvolve(o.astype(float), g[::-1, ::-1].astype(float), "valid") < .5
        fx, fy = (b[0] - sx0) / max(sx1 - sx0 - (b[2] - b[0]), 1), (b[1] - sy0) / max(sy1 - sy0 - (b[3] - b[1]), 1)
        tx, ty = fx * (cols - w), fy * (rows - h)
        if seed >= 1: tx, ty = min(max(tx + rnd.gauss(0, cols / 4), 0), cols - w), min(max(ty + rnd.gauss(0, rows / 4), 0), rows - h)
        J, I = np.nonzero(free)
        if not len(I): return None
        q = np.argmin(abs(I - tx) + 1.3 * abs(J - ty)); i, j = I[q], J[q]; occ[j:j + h, i:i + w] |= m; out.append((p, i - i0, j - j0))
    return out

TRIES = 40
def center(r, B, paper, note):
    """Moves the circuits together towards the middle of the page, as far as the notes and the title block allow."""
    k, pw, ph = paper; cols, rows = int((pw - 24.2) / U), int((ph - 24.2) / U); b = {id(p): q for p, q in B}; bad = np.zeros((rows, cols), bool)
    bad[int((ph - 13 - TB[1]) / U) - 5:, int((pw - 13 - TB[0]) / U) - 6:] = True
    if note: j = rows - math.ceil(note[2] / U); bad[j - 3:, :math.ceil(note[1] / U) + 3] = True
    M = [(m, i0 + i, j0 + j) for p, i, j in r if p for m, i0, j0 in [mask(p, b[id(p)])]]; x0, x1 = min(i for m, i, j in M), max(i + m.shape[1] for m, i, j in M); y0, y1 = min(j for m, i, j in M), max(j + m.shape[0] for m, i, j in M)
    best = (0, 0); ty = rows if not note else rows - math.ceil(note[2] / U)
    for fx in range(10, -1, -1):
        for fy in range(10, -1, -1):
            dx, dy = round((cols - x1 - x0) / 2 * fx / 10), max(round((max(ty, y1) - y1 - y0) / 2 * fy / 10), -y0)
            if fx + fy > best[0] + best[1] and all(j + dy >= 0 and j + dy + m.shape[0] <= rows and not (bad[j + dy:j + dy + m.shape[0], i + dx:i + dx + m.shape[1]] & m).any() for m, i, j in M): best = (fx, fy); D = (dx, dy)
    return [(p, i + D[0], j + D[1]) if p else (p, i, j) for p, i, j in r] if sum(best) else r

def layout(ps, notes, keep=False):
    """The smallest page that takes everything, with the widest gaps that fit. The notes come along if there is room, otherwise they get a page of their own."""
    B = [(p, p.box()) for p in ps]; sheet = (min(b[0] for _, b in B), min(b[1] for _, b in B), max(b[2] for _, b in B), max(b[3] for _, b in B))
    names = {id(p): {l["name"] for l in p.labels} for p, _ in B}; size = {id(p): (b[2] - b[0], b[3] - b[1], b[0], b[1]) for p, b in B}
    count = {}
    for v in names.values():
        for n in v: count[n] = count.get(n, 0) + 1
    def spread(r):                                          # how far apart the circuits are that share nets; a net on two of them weighs more than one on many
        at = [(p, i * U + size[id(p)][2] + size[id(p)][0] / 2, j * U + size[id(p)][3] + size[id(p)][1] / 2) for p, i, j in r if p]
        return sum(sum(1 / (count[n] - 1) for n in names[id(a[0])] & names[id(c[0])]) * (abs(a[1] - c[1]) + abs(a[2] - c[2])) for k, a in enumerate(at) for c in at[:k])
    def attempt(paper, note, gaps):
        for gap in gaps:
            if not any(arrange(B, paper, note, gap, seed / 100 if keep else seed, sheet) for seed in range(12)): continue
            if keep: return center(next(x for seed in range(12) for x in [arrange(B, paper, note, gap, seed / 100, sheet)] if x), B, paper, note)
            all_ = [x for g in (gap, max(gap - 1, 2), max(gap - 2, 2)) for seed in range(TRIES if len(B) > 2 else 1) for x in [arrange(B, paper, note, g, seed, sheet)] if x]
            return center(min(all_, key=spread), B, paper, note)
    for with_notes in ((True, False) if notes else (False,)):
        for name, paper in PAPER.items():
            k, pw, ph = paper; gaps = range(8, 2, -1) if with_notes else range(8, 1, -1)
            if not with_notes: r = attempt(paper, None, gaps); note = None
            else:
                r = None
                for width in (pw - 30 - TB[0] - 16, (pw - 30) * .42, (pw - 30) * .33):
                    t = wrap(notes, width, NOTE * k); note = (t, max(len(l) for l in t.split("\n")) * bb.CW / 1.27 * NOTE * k + 2, (t.count("\n") + 1) * 1.65 * NOTE * k + 2.5)
                    r = attempt(paper, note, gaps)
                    if r: break
            if r: return name, paper, r, note
    raise ValueError("does not fit on one page: %s" % [tuple(round(v) for v in (b[2] - b[0], b[3] - b[1])) for _, b in B])

def paginate(s, short, cuts=(), parts=(), extra={}, tight=(), keep=False, apart=False):
    """keep: repeated circuits stay in their order. apart: the notes always get their own page."""
    """parts: (title, references) of circuits that get their own page. extra: label name -> room for its flag and page numbers, from an earlier round."""
    for c in cuts: cut(s, *c)
    for q in sorted(tight, key=lambda q: -q[1]): squeeze(s, *q)
    for l in s.labels: l["extra"] = extra.get(l["name"], 9.0)
    ps, notes = pieces(s); groups = [(short, ps)]
    if parts:
        refs = lambda p: {c["ref"] for c in p.comps}; groups = [(title, [p for p in ps if refs(p) & set(want.split())]) for title, want in parts[:-1]]
        used = [id(p) for _, g in groups for p in g]; assert len(used) == len(set(used)), "a circuit on two pages"; groups.append((parts[-1][0], [p for p in ps if id(p) not in used]))
    out = []
    for n, (title, ps) in enumerate(groups):
        name, (k, pw, ph), r, note = layout(ps, notes if n == len(groups) - 1 and not apart else "", keep); sh = Sheet(s.name if n == 0 else "%s_%d" % (s.name, n + 1), "", base=s.base, paper=(name, pw, ph)); out.append(sh); sh.section = short; sh.title = title; sh.scale = k
        for p, i, j in r:
            if p is None: sh.texts.append((note[0], 13 + 2, 13 + j * U, NOTE * k)); notes = ""; continue
            dx, dy = i * U + 12.7, j * U + 12.7; m = lambda q: (round(q[0] + dx, 2), round(q[1] + dy, 2))
            for c in p.comps:
                c["x"], c["y"] = m((c["x"], c["y"]))
                if isinstance(c["txt"], tuple): t = c["txt"]; c["txt"] = (t[0] + dx, t[1] + dy, t[2], t[3] + dx, t[4] + dy, t[5])
                sh.comps.append(c)
            for l in p.labels: l["x"], l["y"] = m((l["x"], l["y"])); sh.labels.append(l)
            sh.wires += [(m(a), m(c)) for a, c in p.segs]; sh.ncs += [m(q) for q in p.ncs]
            for t in p.texts: sh.texts.append((t[0],) + m(t[1:3]) + (t[3],))
        sh.wires = merge(sh.wires)
    if notes:                                               # a page of their own, in the largest type that fits
        sh = Sheet(s.name + "_notes", "", base=s.base, paper=("A4", W, H)); sh.section = short; sh.title = short + ", notes"; sh.isnotes = True; sh.scale = 1; out.append(sh)
        for z, right, bottom in [(z / 10, *e) for z in range(28, 19, -2) for e in ((X1, TBY), (TBX, Y1))]:
            t = wrap(notes, right - X0 - 12, z)
            if (t.count("\n") + 1) * z * 1.65 < bottom - Y0 - 8: break
        else: raise AssertionError("notes too long: " + s.name)
        sh.texts.append((t, X0 + 6, Y0 + 6, z))
    for p in out:
        p.stubbed = True; k, pw, ph = p.scale, *p.paper[1:]; p.sheetboxes.append(("title block", (pw - 11 - TB[0], ph - 11 - TB[1], pw - 13, ph - 13)))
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

def drawing_sheet():
    """KiCad's frame with a larger title block."""
    T = lambda s, x, y, size, bold=0: '  (tbtext "%s" (name "") (pos %g %g) (font (size %g %g)%s))' % (s, x, y, size, size, " bold" if bold else "")
    L = lambda x1, y1, x2, y2: '  (line (name "") (start %g %g) (end %g %g))' % (x1, y1, x2, y2)
    w, h = TB; return "\n".join(["(kicad_wks (version 20220228) (generator batthub)", "  (setup (textsize 1.5 1.5)(linewidth 0.15)(textlinewidth 0.15)", "  (left_margin 10)(right_margin 10)(top_margin 10)(bottom_margin 10))",
        '  (rect (name "") (start 0 0 ltcorner) (end 0 0))', '  (rect (name "") (start %g %g) (end 0 0))' % (w, h), L(w, 21, 0, 21), L(w, 9, 0, 9), L(45, 9, 45, 0),
        T("${COMPANY}  ${COMMENT1}", w - 3, 27.5, 4, 1), T("${TITLE}", w - 3, 15, 4.4, 1), T("Rev ${REVISION}    ${ISSUE_DATE}    Draft", w - 3, 4.5, 2.6), T("Page ${#} of ${##}", 42, 4.5, 3, 1), ")", ""])
