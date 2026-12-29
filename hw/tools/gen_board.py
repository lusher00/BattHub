#!/usr/bin/env python3
"""Writes the KiCad board of each module: outline, mounting holes, and every part with its nets, at the place given in placement.json.

python3 hw/tools/gen_board.py hw <KiCad footprint folder> [board ...] [--force]
Needs KiCad's Python module (pcbnew) and kicad-cli. A board file that exists is left alone unless --force is given, so that later routing is not lost.
"""
import json, os, re, subprocess, sys, tempfile
import pcbnew
MM = lambda v: pcbnew.FromMM(float(v)); V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
OX, OY = 60.0, 50.0                                          # where the board's top left corner sits on the page
TITLES = {"core": "Battery core", "usbc": "USB-C module", "lowvolt": "Low-voltage module", "adjustable": "Adjustable module", "passthrough": "Pass-through module", "motor": "Motor module"}

K = "${KICAD7_3DMODEL_DIR}/"; B = "${KIPRJMOD}/../BattHub.3dshapes/"
MODEL = {                                                    # footprints from KiCad's library whose 3D model KiCad does not have: model, or (model, offset in mm)
    "VSONP-8-1EP_5x6_P1.27mm": K + "Package_TO_SOT_SMD.3dshapes/TDSON-8-1.wrl", "USB_C_Receptacle_HRO_TYPE-C-31-M-12": (K + "Connector_USB.3dshapes/USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.wrl", (0, .365, 0)),
    "Molex_PicoBlade_53048-0410_1x04_P1.25mm_Horizontal": B + "PicoBlade_53048-0410.wrl", "Fuse_1812_4532Metric": B + "Fuse_1812.wrl", "Fuse_Littelfuse-NANO2-451_453": B + "Fuse_NANO2.wrl",
    "L_Bourns_SRN8040TA": B + "L_Bourns_SRN8040TA.wrl", "L_Bourns_SRP7028A_7.3x6.6mm": B + "L_Bourns_SRP7028A.wrl", "QFN-16-1EP_3x3mm_P0.5mm_EP1.45x1.45mm": B + "QFN-16_3x3.wrl",
    "QFN-36-1EP_5x6mm_P0.5mm_EP3.6x4.1mm": B + "QFN-36_5x6.wrl", "Texas_DRC0010J": B + "VSON-10_DRC.wrl"}

def netlist(sch):
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "n.net"); subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", out, sch], check=True, capture_output=True); t = open(out).read()
    comps, nets = {}, {}
    for blk in re.split(r"\n    \(comp ", t[:t.index("\n  (libparts")])[1:]:
        g = lambda k: (re.search(r'\(%s "([^"]*)"\)' % k, blk) or [0, ""])[1]
        sp = re.search(r'\(sheetpath \(names "[^"]*"\) \(tstamps "([^"]*)"\)\)', blk)[1]; ts = re.findall(r'\n      \(tstamps "([^"]*)"\)', blk)[0]
        comps[g("ref")] = (g("value"), g("footprint"), sp + ts)
    for n in re.finditer(r'\(net \(code "[^"]*"\) \(name "([^"]*)"\)(.*?)(?=\n    \(net |\Z)', t, re.S):
        for m in re.finditer(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"', n[2]): nets[m[1], m[2]] = n[1]
    return comps, nets

def build(name, hw, lib, place, force):
    path = os.path.join(hw, name, "BattHub-%s.kicad_pcb" % name)
    if os.path.exists(path) and not force: print("%-12s exists, left alone" % name); return True
    P = place[name]; W, H = P["size"]; comps, nets = netlist(path.replace(".kicad_pcb", ".kicad_sch")); assert set(comps) == set(P["parts"]), set(comps) ^ set(P["parts"])
    b = pcbnew.BOARD(); b.SetCopperLayerCount(4); b.GetDesignSettings().SetBoardThickness(MM(1.6)); tb = b.GetTitleBlock(); tb.SetTitle(TITLES[name]); tb.SetCompany("BattHub"); tb.SetRevision("A0"); b.SetTitleBlock(tb)
    codes = {}
    for i, n in enumerate(sorted(set(nets.values()))): k = pcbnew.NETINFO_ITEM(b, n, i + 1); b.Add(k); codes[n] = k
    def load(fp):
        l, n = fp.split(":", 1); f = pcbnew.FootprintLoad(os.path.join(hw, "BattHub.pretty") if l == "BattHub" else os.path.join(lib, l + ".pretty"), n); assert f, fp
        if n in MODEL:
            q = MODEL[n]; q = q if isinstance(q, tuple) else (q, (0, 0, 0)); m = pcbnew.FP_3DMODEL(); m.m_Filename = q[0]; m.m_Offset = pcbnew.VECTOR3D(*q[1]); f.Models().clear(); f.Add3DModel(m)
        f.SetFPID(pcbnew.LIB_ID(l, n)); return f
    for ref, (val, fp, tp) in comps.items():
        f = load(fp); f.SetReference(ref); f.SetValue(val); f.SetPath(pcbnew.KIID_PATH(tp)); x, y, r = P["parts"][ref]; b.Add(f); f.SetPosition(V(OX + x, OY + y)); f.SetOrientationDegrees(90 * r)
        t = f.Reference(); t.SetTextSize(V(.8, .8)); t.SetTextThickness(MM(.13)); t.SetKeepUpright(True)
        c = f.GetBoundingBox(False, False).GetCenter() if ref[0] in "RCD" or ref[:2] == "RT" else None
        if c: t.SetPosition(c); t.SetLayer(pcbnew.F_Fab); t.SetTextSize(V(.5, .5)); t.SetTextThickness(MM(.08))   # small parts: their names go on the assembly drawing, not on the board
        for p in f.Pads():
            n = nets.get((ref, p.GetNumber()))
            if n: p.SetNet(codes[n])
    for i, (x, y) in enumerate(P["holes"]):
        f = load("MountingHole:MountingHole_2.7mm_M2.5"); f.SetReference("H%d" % (i + 1)); f.Reference().SetVisible(False); b.Add(f); f.SetPosition(V(OX + x, OY + y)); f.SetAttributes(f.GetAttributes() | pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    R = 2.0; import math; s = R * (1 - math.sqrt(.5))
    def seg(a, c):
        g = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT); g.SetStart(V(OX + a[0], OY + a[1])); g.SetEnd(V(OX + c[0], OY + c[1])); g.SetLayer(pcbnew.Edge_Cuts); g.SetWidth(MM(.1)); b.Add(g)
    def arc(a, m, c):
        g = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_ARC); g.SetArcGeometry(*[V(OX + q[0], OY + q[1]) for q in (a, m, c)]); g.SetLayer(pcbnew.Edge_Cuts); g.SetWidth(MM(.1)); b.Add(g)
    seg((R, 0), (W - R, 0)); seg((W, R), (W, H - R)); seg((W - R, H), (R, H)); seg((0, H - R), (0, R))
    arc((0, R), (s, s), (R, 0)); arc((W - R, 0), (W - s, s), (W, R)); arc((W, H - R), (W - s, H - s), (W - R, H)); arc((R, H), (s, H - s), (0, H - R))
    open(os.path.join(hw, name, "fp-lib-table"), "w").write('(fp_lib_table\n  (version 7)\n  (lib (name "BattHub")(type "KiCad")(uri "${KIPRJMOD}/../BattHub.pretty")(options "")(descr "Footprints KiCad does not have, written by hw/tools/gen_footprints.py"))\n)\n')
    b.BuildListOfNets(); b.BuildConnectivity(); pcbnew.SaveBoard(path, b, True)
    print("%-12s %3d parts, %g x %g mm" % (name, len(comps), W, H)); return True

if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--force"]; hw, lib = a[:2]
    place = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "placement.json")))
    for n in a[2:] or list(place): build(n, hw, lib, place, "--force" in sys.argv)
