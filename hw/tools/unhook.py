"""Drawing rule: ground hangs straight down. A branch that was drawn upwards and hooks back to a ground symbol is turned over.

If there is no room below its wire, the wire itself goes up a step near its chip and the branch hangs from there.
"""
import kicad_lib as bb
from kicad_lib import r4, pin_pos, on_seg

def _copy(s):
    t = bb.Sheet(s.name, s.title, s.base, s.paper); t.__dict__.update(s.__dict__); t.comps = [dict(c) for c in s.comps]; t.labels = [dict(l) for l in s.labels]
    t.wires, t.ncs, t.texts = list(s.wires), list(s.ncs), list(s.texts); t.hooks = [dict(h) for h in s.hooks]; return t

def _errs(s):
    t = _copy(s)
    for l in t.labels: l["extra"] = 14.0                    # the page numbers behind a flag need room too
    return {e for e in bb.finalize(t) if not e.startswith("off sheet: label")}

def _split(wires, pts):
    out = []
    for a, b in wires:
        c = sorted({a, b} | {p for p in pts if on_seg(p, a, b)}); out += list(zip(c, c[1:]))
    return out

def _bare(s, h):
    """The sheet without this branch."""
    t = _copy(s); refs = h["refs"]; t.comps = [c for c in t.comps if c["ref"] not in refs]; w = list(h["wires"])
    for x in w: t.wires.remove(x)
    t.hooks = [k for k in t.hooks if k["refs"] != refs]; return t

def _drop(s, h, pt, side, lead=0):
    """Draws the branch again, hanging down from pt."""
    t = _bare(s, h); n = len(t.comps); old = {c["ref"]: c for c in s.comps}; items = [dict(old[r]) for r in h["refs"]]; y = pt[1] + lead; t.W(pt, (pt[0], y))
    for c, kind in zip(items, h["kinds"]):
        if kind == "w": continue
        c["x"] = pt[0]
        if c["txt"] == "pwr": c["y"] = r4(y); t.comps.append(c); continue
        nm = c["sym"].name; c["y"] = r4(y + 3.81); y += 7.62; c["txt"] = side
        if nm in ("D_V_KT", "DZ_V_KT", "D_V_AT"):
            c["sym"] = bb.SY[{"D_V_KT": "D_V_AT", "D_V_AT": "D_V_KT"}.get(nm, "DZ_V_AT")]
        else: c["sym"] = bb.SY[nm + "F"]
        t.comps.append(c)
    return t

def _run(s, h):
    """Straight wire through the branch's node: (left end, right end)."""
    x, y = h["pt"]; lo = hi = x; W = [(min(a[0], b[0]), max(a[0], b[0])) for a, b in s.wires if a[1] == b[1] == y]; go = True
    while go:
        go = False
        for a, b in W:
            if a <= lo <= b and a < lo: lo = a; go = True
            if a <= hi <= b and b > hi: hi = b; go = True
    return lo, hi

def _flip(s, h, base, slides):
    lo, hi = _run(s, h)
    for dx in slides:
        x = r4(h["pt"][0] + dx)
        if not lo <= x <= hi: continue
        for side in ("auto", "L"):
            for lead in (0, 2.54):
                t = _drop(s, h, (x, h["pt"][1]), side, lead)
                if not _errs(t) - base: return t

def _lift(s, h, d):
    """Moves everything beyond a cut in the wire up by d. One result for each place where the wire can be cut."""
    pins = {pin_pos(c, p) for c in s.comps for p in c["sym"].unit_pins(c["unit"])}
    pts = {p for w in s.wires for p in w} | pins | {(l["x"], l["y"]) for l in s.labels}; W = _split(s.wires, pts); y = h["pt"][1]
    for k, (a, b) in enumerate(W):
        flat = a[1] == b[1]
        if flat and (a[1] != y or abs(a[0] - b[0]) < 2): continue
        par = {}
        def f(x):
            par.setdefault(x, x)
            while par[x] != x: par[x] = par[par[x]]; x = par[x]
            return x
        for i, (p, q) in enumerate(W):
            if i != k: par[f(p)] = f(q)
        for i, c in enumerate(s.comps):
            for p in c["sym"].unit_pins(c["unit"]): par[f(pin_pos(c, p))] = f(("c", i))
        me = f(h["pt"]); ea, eb = f(a) == me, f(b) == me
        if ea == eb: continue
        far, near = (a, b) if ea else (b, a)                # near: the side that stays
        if any(c["sym"].bbox[2] - c["sym"].bbox[0] > 9 and f(("c", i)) == me for i, c in enumerate(s.comps)): continue      # a chip stays where it is
        if not any(c["sym"].bbox[2] - c["sym"].bbox[0] > 9 and f(("c", i)) == f(near) for i, c in enumerate(s.comps)): continue
        if not flat and not (near[1] > far[1]): continue
        up = lambda p: (p[0], r4(p[1] - d)); t = _copy(s); t.wires = []
        for i, w in enumerate(W):
            if i == k: continue
            t.wires.append(tuple(up(p) for p in w) if f(w[0]) == me else w)
        if flat:
            xs = r4(near[0] + (2.54 if far[0] > near[0] else -2.54) * (abs(far[0] - near[0]) > 5)); t.W(near, (xs, y), (xs, y - d), up(far))
        else: t.W(near, up(far))
        for i, c in enumerate(t.comps):
            if f(("c", i)) == me:
                c["y"] = r4(c["y"] - d)
                if isinstance(c["txt"], tuple): q = c["txt"]; c["txt"] = (q[0], q[1] - d, q[2], q[3], q[4] - d, q[5])
        for l in t.labels:
            if f((l["x"], l["y"])) == me: l["y"] = r4(l["y"] - d)
        t.ncs = [up(p) if p in par and f(p) == me else p for p in t.ncs]
        for g in t.hooks:
            if f(g["pt"]) == me: g["pt"] = up(g["pt"]); g["wires"] = [tuple(up(p) for p in w) for w in _split(g["wires"], pts)]
            else: g["wires"] = _split(g["wires"], pts)
        yield t

def unhook(s, verbose=False):
    pts = {p for w in s.wires for p in w}
    base = _errs(s); left = []
    near = [0] + [r4(q * 1.27 * k) for k in range(1, 9) for q in (1, -1)]
    while s.hooks:
        h = s.hooks[0]; t = _flip(s, h, base, near[:9])
        if not t:
            for d in (2.54, 5.08, 7.62, 10.16, 12.7, 15.24):
                for u in _lift(s, h, d):
                    g = next(k for k in u.hooks if k["refs"] == h["refs"]); bare = u
                    for k in list(u.hooks): bare = _bare(bare, k)
                    if _errs(bare) - base: continue
                    t = u; done = True
                    mine = [k for k in u.hooks if k["pt"][1] == g["pt"][1] and k["pt"] != next(o for o in s.hooks if o["refs"] == k["refs"])["pt"]]
                    for k in mine:
                        t = _flip_rough(t, k, near[:9])
                        if not t: break
                    if t and not {e for e in _errs(_strip(t)) - base}: break
                    t = None
                if t: break
        if not t: t = _flip(s, h, base, near)
        if t: s = t
        else: left.append((s.name, h["refs"], h["pt"])); s = _copy(s); s.hooks.pop(0)
    if left: print("    ground still hooked:", *left)
    return s

def _strip(s):
    t = s
    for k in list(s.hooks): t = _bare(t, k)
    return t
def _flip_rough(s, h, slides):
    """As _flip, while other branches are still in the way."""
    others = [k for k in s.hooks if k["refs"] != h["refs"]]; lo, hi = _run(s, h); b = _strip(s); base = _errs(b)
    for dx in slides:
        x = r4(h["pt"][0] + dx)
        if not lo <= x <= hi: continue
        for side in ("auto", "L"):
            for lead in (0, 2.54):
                t = _drop(s, h, (x, h["pt"][1]), side, lead)
                if not _errs(_strip(t)) - base: return t
