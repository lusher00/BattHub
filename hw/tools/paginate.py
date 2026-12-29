"""Drawing style: one circuit, whole, on one page. A4 if it fits, otherwise A3; the title block and the notes grow with the page.

Takes a checked sheet and spreads its circuits evenly over one page.
A net that is on more than one page of a board gets a global label, a net that stays on one page a local one.
"""
import math, re, textwrap
import kicad_lib as bb
from kicad_lib import Sheet, r4, tbox, lbox, pin_pos

NOTE = 2.7                                           # height of the notes' type
PAPER = ("A3", 420.0, 297.0)
SCALES = (2, 1.75, 1.5, 1.25, 1)                     # a drawing gets as large as its page allows. The page is laid out in unscaled units; scaled() enlarges the written file
TB = (130.0, 34.0)                                   # title block, the same on every page: KiCad has one drawing sheet per project
up = lambda v, g=2.54: math.ceil(v / g - 1e-6) * g

class Piece:
    def __init__(s): s.comps, s.labels, s.segs, s.ncs, s.texts = [], [], [], [], []
    def move(s, dx, dy):
        m = lambda q: (r4(q[0] + dx), r4(q[1] + dy))
        for c in s.comps:
            c["x"], c["y"] = m((c["x"], c["y"]))
            if isinstance(c["txt"], tuple): t = c["txt"]; c["txt"] = (t[0] + dx, t[1] + dy, t[2], t[3] + dx, t[4] + dy, t[5])
        for l in s.labels: l["x"], l["y"] = m((l["x"], l["y"]))
        s.segs = [(m(a), m(b)) for a, b in s.segs]; s.ncs = [m(q) for q in s.ncs]; s.texts = [(t[0],) + m(t[1:3]) + tuple(t[3:]) for t in s.texts]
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

def rehang(s, refs, y, at, step):
    """s: a circuit. Hangs branches (a part, its ground and their wires) straight from the wire at height y, from x = at on, and drops the side wires they hung on."""
    own = [next(c for c in s.comps if c["ref"] == r) for r in refs]; rng = {}
    for o in own:                               # each branch: from its top down to its ground
        gnd = min((c for c in s.comps if c["txt"] == "pwr" and c["x"] == o["x"] and c["y"] > o["y"]), key=lambda c: c["y"]); top = o["y"]
        while True:
            up = [min(p[1], q[1]) for p, q in s.segs if p[0] == q[0] == o["x"] and min(p[1], q[1]) < top <= max(p[1], q[1]) + 3.82]
            if not up: break
            top = min(up)
        rng[o["ref"]] = (top, gnd["y"])
    inside = lambda o, p: p[0] == o["x"] and rng[o["ref"]][0] <= p[1] <= rng[o["ref"]][1]
    lead = [[sg for sg in s.segs if inside(o, sg[0]) and inside(o, sg[1])] for o in own]; rest = [sg for sg in s.segs if not any(sg in l for l in lead)]
    todo = [(o["x"], rng[o["ref"]][0]) for o in own if rng[o["ref"]][0] != y]; seen = set(todo)
    while todo:                                 # the side wires, up to the main wire
        p = todo.pop()
        for sg in [q for q in rest if p in q or q[0][1] == q[1][1] == p[1] and min(q[0][0], q[1][0]) <= p[0] <= max(q[0][0], q[1][0]) or q[0][0] == q[1][0] == p[0] and min(q[0][1], q[1][1]) <= p[1] <= max(q[0][1], q[1][1])]:
            if sg[0][1] == sg[1][1] == y: continue
            rest.remove(sg); new = [q for q in sg if q[1] != y and q not in seen]; seen.update(new); todo += new
    grounds = [next(c for c in s.comps if c["txt"] == "pwr" and (c["x"], c["y"]) == (o["x"], rng[o["ref"]][1])) for o in own]
    for i, (o, g) in enumerate(zip(own, grounds)):
        x1, d = r4(at + i * step), y - rng[o["ref"]][0]; m = lambda q: (x1, r4(q[1] + d)); rest += [(m(p), m(q)) for p, q in lead[i]]
        for c in (o, g): c["x"], c["y"] = m((c["x"], c["y"]))
        o["txt"] = "auto"
        rest = [q for p, r in rest for q in ([(p, (x1, y)), ((x1, y), r)] if p[1] == r[1] == y and min(p[0], r[0]) < x1 < max(p[0], r[0]) else [(p, r)])]
    s.segs = rest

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
    P = list(G.values())
    out = [p for p in P if p.comps or len({l["name"] for l in p.labels}) > 1]; notes = ""     # a wire between two labels of one name is not needed
    for t in s.texts:
        if t[0].startswith("NOTES"): notes = t[0]; continue
        def far(p):                                         # a caption belongs to the circuit right below it
            b = p.box(); return max(b[0] - t[1], t[1] - b[2], 0) + max(b[1] - t[2], 0) + 5 * max(t[2] - b[1], 0)
        p = min(out, key=far); p.texts.append(tuple(t[:3]) + (1.8,)) if s.name not in ("module_ports", "switches") else setattr(p, "caption", t[0])
    return out, notes

def wrap(notes, width, size=NOTE):
    n = int(width / (bb.CW / 1.27 * size)); out = []
    for ln in notes.split("\n"):
        if ln.startswith("   ") and out: out[-1] += " " + ln.strip()
        elif ln.strip(): out.append(ln.strip())
    return "\n".join("\n".join(textwrap.wrap(p, n, subsequent_indent="     " if p[:1].isdigit() else "")) for p in out)

edge = lambda k: up(11.4 / k, 1.27)                          # margin in unscaled units
PAD, HEAD, GAP = 2.54, 5.08, 5.08                           # inside a frame: border, title line, between two circuits

class Block:
    """A framed part of the page with a title. It holds one or more circuits, or the notes."""
    def __init__(s, title, ps):
        s.title, s.ps, s.shapes = title, ps, []; B = [p.box() for p in ps]; grid = lambda v: up(v, 1.27)
        for n in range(1, len(ps) + 1):                     # n circuits side by side, in columns of equal width where that costs little
            rows = [list(range(r, min(r + n, len(ps)))) for r in range(0, len(ps), n)]; col = [max(B[r[c]][2] - B[r[c]][0] for r in rows if c < len(r)) for c in range(n)]
            y, at = 0, []
            for r in rows:
                x = 0
                for c, q in enumerate(r): at.append((q, x, y)); x = grid(x + col[c] + GAP)
                y = grid(y + max(B[q][3] - B[q][1] for q in r) + GAP)
            w, h = sum(grid(c + GAP) for c in col) - GAP, y - GAP; s.shapes.append((max(w + 2 * PAD, len(title) * bb.CW / 1.27 * 2.1 + 6), h + 2 * PAD + (HEAD if title else 0), at, w, h))

def tile(sizes, W, H):
    """Cuts the page into frames, one for each list of possible (width, height). The last one is the title block. Returns the frames and the size picked for each."""
    n = len(sizes); best = {}
    def prune(c):
        c.sort(key=lambda q: (q[0], q[1])); out = []
        for q in c:
            if q[0] <= W and q[1] <= H and (not out or q[1] < out[-1][1] - 1): out.append(q)
        return out if len(out) <= 10 else [out[round(i * (len(out) - 1) / 9)] for i in range(10)]
    for i, z in enumerate(sizes): best[1 << i] = prune([(q[0], q[1], ("leaf", i, k)) for k, q in enumerate(z)])
    for m in sorted(range(1, 1 << n), key=lambda m: bin(m).count("1")):
        if m in best: continue
        c = []; a = (m - 1) & m
        while a:
            b = m ^ a
            if a > b:
                for p in best[a]:
                    for q in best[b]:
                        if p[0] + q[0] <= W: c.append((p[0] + q[0], max(p[1], q[1]), ("h", p, q, a, b)))
                        if p[1] + q[1] <= H: c.append((max(p[0], q[0]), p[1] + q[1], ("v", p, q, a, b)))
            a = (a - 1) & m
        best[m] = prune(c)
    if not best[(1 << n) - 1]: return None
    T = 1 << (n - 1); low = lambda m: m & -m
    def place(node, x, y, w, h, out):
        kind = node[2][0]
        if kind == "leaf": out[node[2][1]] = (x, y, w, h, node[2][2]); return
        _, p, q, a, b = node[2]
        if (a & T) or (not b & T and low(b) < low(a)): p, q, a, b = q, p, b, a
        i = 0 if kind == "h" else 1; size = (w, h)[i]; spare = size - p[i] - q[i]; f = 1 if b == T else p[i] / (p[i] + q[i]); d = up(p[i] + spare * f, 1.27) if spare > 1.3 else p[i]
        if i == 0: place(p, x, y, d, h, out); place(q, x + d, y, w - d, h, out)
        else: place(p, x, y, w, d, out); place(q, x, y + d, w, h - d, out)
    def waste(out): return sum(max(0, w / (sizes[i][k][0]) - 1) ** 2 + max(0, h / (sizes[i][k][1]) - 1) ** 2 for i, (x, y, w, h, k) in out.items() if i < n - 1)
    res = []
    for node in best[(1 << n) - 1]: out = {}; place(node, 0, 0, W, H, out); res.append(out)
    return min(res, key=waste)

def layout(blocks, notes):
    """The largest scale at which all frames fit. Notes stay on the page if the drawing is still large enough to read beside them."""
    def on_page(k, with_notes):
        W, H = PAPER[1] / k - 2 * edge(k), PAPER[2] / k - 2 * edge(k); z = NOTE / k; sizes = [[(s[0], s[1]) for s in b.shapes] for b in blocks]; N = []
        if with_notes:
            for f in (.25, .33, .42, .5, .62): t = wrap(notes, W * f - 2 * PAD, z); N.append((max(len(l) for l in t.split("\n")) * bb.CW / 1.27 * z + 2 * PAD, (t.count("\n") + 1) * 1.65 * z + 2 * PAD, t))
            sizes.append([q[:2] for q in N])
        r = tile(sizes + [[((TB[0] + .5) / k, (TB[1] + .5) / k)]], W, H); return r and (k, r, N)
    alone = next((q for k in SCALES for q in [on_page(k, False)] if q), None)
    if not alone: raise ValueError("does not fit on one page: %s" % [(b.title, [tuple(round(v) for v in s[:2]) for s in b.shapes[:3]]) for b in blocks])
    if notes:
        for k in SCALES:
            if k > alone[0] or k < min(alone[0], 1.5): continue
            q = on_page(k, True)
            if q: return q
    return alone

def paginate(s, short, cuts=(), extra={}, tight=(), blocks=(), hang=()):
    """blocks: (title, parts), one part or ~label of each circuit in the frame. extra: label name -> room for its flag and page numbers, from an earlier round."""
    for c in cuts: cut(s, *c)
    for q in sorted(tight, key=lambda q: -q[1]): squeeze(s, *q)
    for l in s.labels: l["extra"] = extra.get(l["name"], 9.0)
    ps, notes = pieces(s)
    for (gap, wide), refs, *h in hang: p = next(p for p in ps if any(c["ref"] in refs for c in p.comps)); squeeze(p, "x", gap, -wide); rehang(p, refs, *h)
    left = list(ps); B = []
    if blocks == "captions":                                # each output with its switch input, then the rest
        names = [p.caption for p in ps if hasattr(p, "caption") and not p.caption.endswith(" SWITCH")]; blocks = [(n[0] + n[1:].lower() if n != "USB-C" else n, "^%s ^%s_SWITCH" % (n, n)) for n in names] + [("Switch plug and RUN", "J1701 ~RUN,SWRET")]
    pages = blocks if blocks and isinstance(blocks[0][1], list) else [(short, blocks)]; out = []
    for num, (name, blocks) in enumerate(pages):
        B = []
        for title, want in blocks:
            g = []
            for w in want.split():
                for p in list(left):
                    if (w[0] == "^" and getattr(p, "caption", "").replace(" ", "_") == w[1:]) or (w[0] == "~" and {l["name"] for l in p.labels} == set(w[1:].split(","))) or any(c["ref"] == w for c in p.comps): g.append(p); left.remove(p)
            if g: B.append(Block(title, g))
        last = num == len(pages) - 1
        if blocks and left and last: raise ValueError("in no block: %s" % [[c["ref"] for c in p.comps][:5] + [l["name"] for l in p.labels][:4] for p in left])
        if not blocks: B = [Block("", [p]) for p in left]
        k, frames, N = layout(B, notes if last else ""); m0 = edge(k); sh = Sheet(s.name if num == 0 else "%s_%d" % (s.name, num + 1), "", base=s.base, paper=("A3", PAPER[1] / k, PAPER[2] / k)); sh.section = sh.title = name; sh.scale = k; out.append(sh); sh.frames = []
        for n, (x, y, w, h, pick) in sorted(frames.items()):
            x += m0; y += m0
            if n == len(frames) - 1: continue
            if len(frames) > 2: sh.frames.append((x + .635, y + .635, x + w - .635, y + h - .635))
            if n >= len(B): sh.texts.append((N[pick][2], x + PAD, y + PAD, NOTE / k)); notes = ""; continue
            b = B[n]; _, _, at, cw, ch = b.shapes[pick]; head = HEAD if b.title else 0; ox, oy = x + (w - cw) / 2, y + head + (h - head - ch) / 2          # the whole drawing, labels and all, sits in the middle of its frame
            if b.title: sh.texts.append((b.title, x + 2.54, y + 1.9, min(2.1, max(1.8, 2.6 / k))))
            for q, dx, dy in at:
                p = b.ps[q]; z = p.box(); g = lambda v: round(v / 1.27) * 1.27; p.move(r4(g(ox + dx - z[0])), r4(g(oy + dy - z[1])))
                sh.comps += p.comps; sh.labels += p.labels; sh.wires += p.segs; sh.ncs += p.ncs; sh.texts += [tuple(t) for t in p.texts]
        sh.wires = merge(sh.wires)
    if notes:                                               # a page of their own, in the largest type that fits
        sh = Sheet(s.name + "_notes", "", base=s.base, paper=PAPER); sh.section = short; sh.title = short + ", notes"; sh.isnotes = True; sh.scale = 1; sh.frames = []; out.append(sh); W, H = PAPER[1:]
        for z, wide, bottom in [(z / 10, *e) for z in range(40, 24, -2) for e in ((W - 60, H - 13 - TB[1]), (W - TB[0] - 45, H - 15))]:
            t = wrap(notes, min(wide, 110 * bb.CW / 1.27 * z), z)
            if (t.count("\n") + 1) * z * 1.65 < bottom - 30: break
        else: raise AssertionError("notes too long: " + s.name)
        sh.texts.append((t, 24, 24, z))
    for p in out:
        p.stubbed = True; p.margin = 10.8 / p.scale; k, pw, ph = p.scale, *p.paper[1:]; p.sheetboxes.append(("title block", (pw - 11 - TB[0] / k, ph - 11 - TB[1] / k, pw - 13 / k, ph - 13 / k)) if k == 1 else ("title block", (pw - (11 + TB[0]) / k, ph - (11 + TB[1]) / k, pw - 13 / k, ph - 13 / k)))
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

tag = lambda k: "" if k == 1 else "_x%g" % (k * 100)
def scaled(text, k, lib=False):
    """Enlarges a written page or symbol library k times: places, sizes, line widths and symbols alike."""
    num = lambda v: bb.n(float(v) * k)
    head = 0 if lib else text.index("(lib_symbols"); a, b = text[:head], text[head:]
    b = re.sub(r'"(?:[^"\\]|\\.)*"|\((at|xy|start|end|mid|center|size|radius|length|offset|width)((?: -?[\d.]+)+)', lambda m: "(%s %s" % (m[1], " ".join([num(v) for v in m[2].split()[:2]] + m[2].split()[2:])) if m[1] else m[0], b)
    if not lib:                                             # the symbols of an enlarged page have names of their own
        b = re.sub(r'\(symbol "([^":]+)_(\d+_\d+)"', lambda m: '(symbol "%s%s_%s"' % (m[1], tag(k), m[2]), b); b = re.sub(r'"BusBar:([^"]+)"', lambda m: '"BusBar:%s%s"' % (m[1], tag(k)), b)
    return a + b
