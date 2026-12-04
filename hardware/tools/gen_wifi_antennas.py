#!/usr/bin/env python3
"""2.4 GHz WiFi PCB antennas: 10-element Yagi, biquad and double biquad (KiCad 7 boards).

Dimensions come from NEC2 models (hardware/wifi-antennas/sim/). Copper elements sit on 6 mm
wide FR4 fingers / frames; the free-space element lengths are scaled by FR4_K, the velocity
factor of a 3 mm trace on a 6 mm x 1.6 mm FR4 strip from the 2D field solver.

Outputs per board: <name>.kicad_pcb, production/<name>-gerbers.zip, docs/<name>.png, drc.txt
"""
import math
import os
import shutil
import subprocess
import zipfile

import pcbnew
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.path.dirname(HERE), "wifi-antennas")

FR4_K = 0.925          # free-space length -> length on a 6 mm FR4 finger (3 mm trace)
TRACE = 3.0            # element trace width
FINGER = 6.0           # FR4 finger / frame width
ORG = (100.0, 100.0)   # board origin in the KiCad sheet

# --- NEC2 results (free-space, metres -> mm) ---
YAGI_NEC = dict(lr=59.39, ld=57.82, s1=25.52, s2=12.40, l1=51.90, lN=46.00, sd=29.73, nel=10)
BQ_SIDE_NEC = 30.3     # biquad square side (centre line)
DBQ_SIDE_NEC = 30.6
# --- openEMS (FDTD, FR4 modelled) corrections: FR4_K alone under-estimates the shortening ---
BQ_FDTD = 0.91         # extra side-length factor, verified: S11 < -16 dB 2400-2484 MHz
BQ_STANDOFF = 15.0     # biquad: nylon standoff, reflector board top -> radiator board bottom (mm)
DBQ_STANDOFF = 10.0    # double biquad
MS_W = 2.8             # 50 ohm microstrip, 1.53 mm FR4 (er 4.5)
DSPSL_W = 3.8          # 50 ohm double-sided parallel strip
YAGI_FDTD = 0.91       # extra element-length factor (openEMS, FR4 modelled)
YAGI_XT0 = 4.0         # balun: ground taper start (x, mm; reflector at 0, rear edge at -18)
YAGI_XT1_BACK = 6.0    # balun: taper ends this far before the driven element


def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(ORG[0] + x), pcbnew.FromMM(ORG[1] + y))


class Board:
    def __init__(self, name):
        self.name = name
        self.dir = os.path.join(ROOT, name)
        os.makedirs(self.dir, exist_ok=True)
        self.path = os.path.join(self.dir, name + ".kicad_pcb")
        if os.path.exists(self.path):
            os.remove(self.path)
        self.b = pcbnew.NewBoard(self.path)
        ds = self.b.GetDesignSettings()
        ds.SetBoardThickness(pcbnew.FromMM(1.6))
        self.nets = {}
        self.nref = 0

    def net(self, name):
        if name not in self.nets:
            n = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(n)
            self.nets[name] = n
        return self.nets[name]

    def track(self, p1, p2, w, layer, net):
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(V(*p1))
        t.SetEnd(V(*p2))
        t.SetWidth(pcbnew.FromMM(w))
        t.SetLayer(layer)
        t.SetNet(self.net(net))
        self.b.Add(t)

    def gline(self, p1, p2, w, layer):
        s = pcbnew.PCB_SHAPE(self.b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(*p1))
        s.SetEnd(V(*p2))
        s.SetWidth(pcbnew.FromMM(w))
        s.SetLayer(layer)
        self.b.Add(s)

    def via(self, p, net):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(V(*p))
        v.SetDrill(pcbnew.FromMM(0.4))
        v.SetWidth(pcbnew.FromMM(0.8))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(self.net(net))
        self.b.Add(v)

    def zone(self, pts, layer, net, prio=0):
        z = pcbnew.ZONE(self.b)
        ls = pcbnew.LSET()
        ls.AddLayer(layer)
        z.SetLayerSet(ls)
        z.SetNet(self.net(net))
        o = z.Outline()
        o.NewOutline()
        for x, y in pts:
            o.Append(pcbnew.FromMM(ORG[0] + x), pcbnew.FromMM(ORG[1] + y))
        z.SetLocalClearance(pcbnew.FromMM(0.3))
        z.SetMinThickness(pcbnew.FromMM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
        z.SetAssignedPriority(prio)
        self.b.Add(z)

    def fp(self, ref, at, value=""):
        f = pcbnew.FOOTPRINT(self.b)
        f.SetReference(ref)
        f.SetValue(value or ref)
        f.SetPosition(V(*at))
        f.Reference().SetVisible(False)
        f.Value().SetVisible(False)
        f.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        self.b.Add(f)
        return f

    def smd(self, f, num, at, size, net, bottom=False):
        p = pcbnew.PAD(f)
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetShape(pcbnew.PAD_SHAPE_RECT)
        p.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(size[0]), pcbnew.FromMM(size[1])))
        ls = pcbnew.LSET()
        for l in ((pcbnew.B_Cu, pcbnew.B_Mask) if bottom else (pcbnew.F_Cu, pcbnew.F_Mask)):
            ls.AddLayer(l)
        p.SetLayerSet(ls)
        p.SetNumber(num)
        self.place(f, p, at)
        p.SetNet(self.net(net))
        return p

    def place(self, f, p, at):
        fx, fy = pcbnew.ToMM(f.GetPosition().x) - ORG[0], pcbnew.ToMM(f.GetPosition().y) - ORG[1]
        p.SetPos0(pcbnew.VECTOR2I(pcbnew.FromMM(at[0] - fx), pcbnew.FromMM(at[1] - fy)))
        p.SetPosition(V(*at))
        f.Add(p)

    def hole(self, at, d, plated=False, ring=0.0, net=None):
        self.nref += 1
        f = self.fp(f"H{self.nref}", at, "PTH" if plated else "NPTH")
        p = pcbnew.PAD(f)
        p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        p.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(d), pcbnew.FromMM(d)))
        s = d + 2 * ring if plated else d
        p.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(s), pcbnew.FromMM(s)))
        if plated:
            p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            p.SetLayerSet(p.PTHMask())
            p.SetNumber("1")
        else:
            p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
            p.SetLayerSet(p.UnplatedHoleMask())
            p.SetNumber("")
        self.place(f, p, at)
        if net:
            p.SetNet(self.net(net))
        else:
            self.keepout(at, d / 2 + 0.6)

    def keepout(self, at, r):
        """No-copper rule area around an unplated hole (the v7 filler ignores NPTH here)."""
        z = pcbnew.ZONE(self.b)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowCopperPour(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowTracks(False)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET()
        ls.AddLayer(pcbnew.F_Cu)
        ls.AddLayer(pcbnew.B_Cu)
        z.SetLayerSet(ls)
        o = z.Outline()
        o.NewOutline()
        for k in range(24):
            a = 2 * math.pi * k / 24
            o.Append(pcbnew.FromMM(ORG[0] + at[0] + r * math.cos(a)), pcbnew.FromMM(ORG[1] + at[1] + r * math.sin(a)))
        self.b.Add(z)

    def text(self, s, at, size=1.5, layer=pcbnew.F_SilkS, angle=0):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s)
        t.SetPosition(V(*at))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
        t.SetTextThickness(pcbnew.FromMM(size * 0.15))
        if angle:
            t.SetTextAngle(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
        if layer in (pcbnew.B_SilkS,):
            t.SetMirrored(True)
        self.b.Add(t)

    def outline(self, geom):
        geoms = geom.geoms if hasattr(geom, "geoms") else [geom]
        for g in geoms:
            for ring in [g.exterior] + list(g.interiors):
                c = list(ring.coords)
                for a, b2 in zip(c[:-1], c[1:]):
                    self.gline(a, b2, 0.1, pcbnew.Edge_Cuts)

    def finish(self):
        self.b.BuildConnectivity()
        pcbnew.ZONE_FILLER(self.b).Fill(self.b.Zones())
        self.b.Save(self.path)
        rep = os.path.join(self.dir, "drc.txt")
        pcbnew.WriteDRCReport(self.b, rep, pcbnew.EDA_UNITS_MILLIMETRES, True)
        fab(self.path, self.dir, self.name)
        return rep


def fab(pcb, d, name):
    prod = os.path.join(d, "production")
    gd = os.path.join(prod, "gerbers")
    shutil.rmtree(gd, ignore_errors=True)
    os.makedirs(gd)
    layers = "F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
    subprocess.run(["kicad-cli", "pcb", "export", "gerbers", "--layers", layers,
                    "--subtract-soldermask", "--no-x2", "-o", gd + "/", pcb], check=True, capture_output=True)
    subprocess.run(["kicad-cli", "pcb", "export", "drill", "--format", "excellon",
                    "--excellon-separate-th", "-o", gd + "/", pcb], check=True, capture_output=True)
    with zipfile.ZipFile(os.path.join(prod, name + "-gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(os.listdir(gd)):
            zf.write(os.path.join(gd, f), f)
    docs = os.path.join(d, "docs")
    os.makedirs(docs, exist_ok=True)
    subprocess.run(["node", os.path.join(HERE, "render_pcb.js"), pcb, os.path.join(docs, name + "-top.png"),
                    "F.Cu,F.SilkS,Edge.Cuts", "1600"], check=True, capture_output=True)
    subprocess.run(["node", os.path.join(HERE, "render_pcb.js"), pcb, os.path.join(docs, name + "-bottom.png"),
                    "B.Cu,Edge.Cuts", "1600"], check=True, capture_output=True)


# ---------------------------------------------------------------- Yagi
def yagi():
    p = YAGI_NEC
    nd = p["nel"] - 2
    xs = [0.0, p["s1"]] + [p["s1"] + p["s2"] + k * p["sd"] for k in range(nd)]
    ls = [p["lr"], p["ld"]] + [p["l1"] + (p["lN"] - p["l1"]) * k / (nd - 1) for k in range(nd)]
    ls = [round(l * FR4_K * YAGI_FDTD, 2) for l in ls]
    x_rear, x_end = -18.0, xs[-1] + 8.0
    sp = 6.0                                    # spine half width
    s1 = p["s1"]
    bd = Board("yagi-10el")
    # FR4: spine + fingers + rear tab
    shapes = [box(x_rear, -sp, x_end, sp), box(x_rear, -15, -6, 15)]
    for x, l in zip(xs, ls):
        shapes.append(box(x - FINGER / 2, -(l / 2 + 2), x + FINGER / 2, l / 2 + 2))
    outline = unary_union(shapes).buffer(1.0, join_style=1).buffer(-1.0, join_style=1)
    bd.outline(outline)
    h = TRACE / 2
    # reflector (bottom, part of the feed ground = boom at its voltage null)
    bd.track((0, -(ls[0] / 2 - h)), (0, ls[0] / 2 - h), TRACE, pcbnew.B_Cu, "GND")
    # bottom ground: microstrip ground -> taper -> parallel strip
    xt0, xt1 = YAGI_XT0, s1 - YAGI_XT1_BACK
    bd.zone([(x_rear + 0.5, -sp + 0.5), (xt0, -sp + 0.5), (xt1, -DSPSL_W / 2), (s1 + DSPSL_W / 2, -DSPSL_W / 2),
             (s1 + DSPSL_W / 2, DSPSL_W / 2), (xt1, DSPSL_W / 2), (xt0, sp - 0.5), (x_rear + 0.5, sp - 0.5)],
            pcbnew.B_Cu, "GND")
    # top: microstrip -> width step taper -> parallel strip
    bd.track((x_rear + 4.5, 0), (xt0, 0), MS_W, pcbnew.F_Cu, "RF")
    bd.zone([(xt0, -MS_W / 2), (xt1, -DSPSL_W / 2), (s1 + DSPSL_W / 2, -DSPSL_W / 2),
             (s1 + DSPSL_W / 2, DSPSL_W / 2), (xt1, DSPSL_W / 2), (xt0, MS_W / 2)], pcbnew.F_Cu, "RF")
    # driven element: top arm up (-y), bottom arm down (+y)
    half = ls[1] / 2 - h
    bd.track((s1, 0), (s1, -half), TRACE, pcbnew.F_Cu, "RF")
    bd.track((s1, 0), (s1, half), TRACE, pcbnew.B_Cu, "GND")
    # directors (parasitic, top)
    for i, (x, l) in enumerate(zip(xs[2:], ls[2:])):
        bd.gline((x, -(l / 2 - h)), (x, l / 2 - h), TRACE, pcbnew.F_Cu)
        bd.text(f"D{i + 1}", (x + 4.2, -(l / 2 - 1)), 1.4, angle=90)
    bd.text("R", (4.2, -(ls[0] / 2 - 1)), 1.4)
    bd.text("DE", (s1 + 4.4, -(ls[1] / 2 - 1.5)), 1.4, angle=90)
    # feed: edge SMA / RP-SMA jack or coax pigtail
    f = bd.fp("J1", (x_rear, 0), "RP-SMA edge / coax")
    bd.smd(f, "1", (x_rear + 3.0, 0), (5.0, 1.5), "RF")
    for y in (-3.4, 3.4):
        bd.smd(f, "2", (x_rear + 3.0, y), (5.0, 2.4), "GND")
        bd.smd(f, "2", (x_rear + 3.0, y), (5.0, 2.4), "GND", bottom=True)
        bd.via((x_rear + 1.4, y), "GND")
        bd.via((x_rear + 3.6, y), "GND")
    for x in (x_rear + 7,):
        for y in (-4.4, 4.4):
            bd.via((x, y), "GND")
    bd.track((x_rear + 7, -4.4), (x_rear + 7, -3.4), 0.8, pcbnew.F_Cu, "GND")
    bd.track((x_rear + 7, 4.4), (x_rear + 7, 3.4), 0.8, pcbnew.F_Cu, "GND")
    bd.track((x_rear + 3.6, -3.4), (x_rear + 7, -3.4), 0.8, pcbnew.F_Cu, "GND")
    bd.track((x_rear + 3.6, 3.4), (x_rear + 7, 3.4), 0.8, pcbnew.F_Cu, "GND")
    # mounting: rear tab + two on the spine
    for y in (-11, 11):
        bd.hole((-11.5, y), 3.2)
    for k in (2.5, 5.5):
        bd.hole((xs[2] + k * p["sd"], 0), 3.2)
    bd.text("WiFi 2.4 GHz YAGI 10 el", (xs[2] + 1.5 * p["sd"], 0), 1.2)
    bd.text("~13 dBi  BEAM -->", (xs[2] + 3.5 * p["sd"], 0), 1.2)
    bd.text("ELEMENTS VERTICAL", (xs[2] + 6.5 * p["sd"], 0), 1.2)
    bd.text("COAX", (x_rear + 4.0, -7.2), 1.2)
    rep = bd.finish()
    return dict(name=bd.name, xs=xs, ls=ls, size=(x_end - x_rear, max(ls) + 4), rep=rep)


# ---------------------------------------------------------------- biquads
def bq_paths(q, n, g=4.0):
    """Top and bottom paths (KiCad coords, y down) for n=1 biquad / n=2 double biquad."""
    D = q * math.sqrt(2)
    paths = []
    for side in (-1, 1):
        for sgn in (-1, 1):            # -1: top path (T1), +1: bottom path (T2)
            pts = [(0.0, sgn * (g / 2 + 1.5))]
            for k in range(n):
                x0 = side * k * D
                pts += [(x0 + side * D / 2, sgn * D / 2), (x0 + side * D, 0.0)]
            paths.append(pts)
    return D, paths


def radiator(name, q_nec, n, label):
    q = round(q_nec * FR4_K * BQ_FDTD, 2)
    D, paths = bq_paths(q, n)
    bd = Board(name)
    h = TRACE / 2
    for pts in paths:
        for a, b2 in zip(pts[:-1], pts[1:]):
            bd.track(a, b2, TRACE, pcbnew.F_Cu, "ANT")
    # feed pads T1 (top, coax shield) / T2 (bottom, coax centre) and the coax hole
    f = bd.fp("J1", (0, 0), "coax feed")
    bd.smd(f, "1", (0, -3.5), (3.0, 3.0), "ANT")
    bd.smd(f, "2", (0, 3.5), (3.0, 3.0), "ANT")
    bd.hole((0, 0), 3.0)
    # standoff tabs at the top and bottom corner of every diamond
    tabs = []
    for side in (-1, 1):
        for k in range(n):
            xc = side * (D / 2 + k * D)
            for sgn in (-1, 1):
                tabs.append((xc, sgn * (D / 2 + 6.0)))
    geo = [LineString(pts).buffer(FINGER / 2, join_style=2, mitre_limit=3) for pts in paths]
    geo.append(Point(0, 0).buffer(7.5))
    for (x, y) in tabs:
        geo.append(Point(x, y).buffer(4.5))
        geo.append(LineString([(x, y), (x, y - math.copysign(6.0, y))]).buffer(3.0))
    outline = unary_union(geo).buffer(0.8, join_style=1).buffer(-0.8, join_style=1)
    bd.outline(outline)
    for t in tabs:
        bd.hole(t, 3.2)
    bd.text("UP", (0, -(D / 2 + 3.5)), 1.6)
    bd.text("SHIELD", (0, -6.4), 1.0)
    bd.text("CORE", (0, 6.4), 1.0)
    bd.text(label, (0, D / 2 + 3.5), 1.4)
    minx, miny, maxx, maxy = outline.bounds
    rep = bd.finish()
    return dict(name=name, side=q, D=D, tabs=tabs, size=(maxx - minx, maxy - miny), rep=rep)


def reflector(name, W, H, tabs, label):
    bd = Board(name)
    r = box(-W / 2, -H / 2, W / 2, H / 2).buffer(-4, join_style=1).buffer(4, join_style=1)
    bd.outline(r)
    e = 0.6
    pts = [(-W / 2 + e, -H / 2 + e), (W / 2 - e, -H / 2 + e), (W / 2 - e, H / 2 - e), (-W / 2 + e, H / 2 - e)]
    bd.zone(pts, pcbnew.F_Cu, "GND")
    bd.zone(pts, pcbnew.B_Cu, "GND")
    bd.hole((0, 0), 3.0, plated=True, ring=2.5, net="GND")      # coax passes here, shield soldered
    for t in tabs:
        bd.hole(t, 3.2)                                          # nylon standoffs to the radiator
    mx, my = W / 2 - 7, H / 2 - 7
    for x in (-mx, mx):
        for y in (-my, my):
            bd.hole((x, y), 4.3)                                 # M4 bracket / mast holes
    # stitch both copper sides
    step = 12.0
    nx, ny = int((W - 10) // step), int((H - 10) // step)
    for i in range(nx + 1):
        for j in range(ny + 1):
            x = -nx * step / 2 + i * step
            y = -ny * step / 2 + j * step
            if math.hypot(x, y) < 8 or any(math.hypot(x - tx, y - ty) < 5 for tx, ty in tabs) \
                    or (abs(abs(x) - mx) < 5 and abs(abs(y) - my) < 5):
                continue
            bd.via((x, y), "GND")
    bd.text(label, (0, H / 2 - 4.0), 1.8, layer=pcbnew.B_SilkS)
    bd.text("UP", (0, -H / 2 + 4.0), 1.8, layer=pcbnew.B_SilkS)
    rep = bd.finish()
    return dict(name=name, size=(W, H), rep=rep)


if __name__ == "__main__":
    res = [yagi()]
    rb = radiator("biquad-radiator", BQ_SIDE_NEC, 1, "BIQUAD 2.4G")
    res += [rb, reflector("biquad-reflector", 120, 120, rb["tabs"], "BIQUAD 2.4G REFLECTOR")]
    rd = radiator("dbiquad-radiator", DBQ_SIDE_NEC, 2, "DOUBLE BIQUAD 2.4G")
    res += [rd, reflector("dbiquad-reflector", 235, 130, rd["tabs"], "DOUBLE BIQUAD 2.4G REFLECTOR")]
    for r in res:
        drc = open(r["rep"]).read()
        nv = drc.count("\n[")
        print(r["name"], {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k in ("size", "side", "D")},
              "DRC items:", nv)
    print("yagi x:", [round(x, 2) for x in res[0]["xs"]])
    print("yagi l:", res[0]["ls"])
