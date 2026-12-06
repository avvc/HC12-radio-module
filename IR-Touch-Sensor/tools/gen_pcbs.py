#!/usr/bin/env python3
"""
gen_pcbs.py - places, routes (tools/router.py) and writes the KiCad 7 boards.

  python3 tools/gen_schematics.py && python3 tools/gen_footprints.py && python3 tools/gen_pcbs.py [board ...]

Boards: segment-5mm, segment-10mm, controller.  All 4-layer 1.6 mm (F.Cu / In1 = GND plane /
In2 = signals / B.Cu), JLCPCB rules.
"""
import os
import random
import re
import subprocess
import sys
import time

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from router import Router, negotiate  # noqa: E402
from schlib import uid      # noqa: E402

ROOT = os.path.dirname(HERE)
K = os.path.join(ROOT, "kicad")
STD = "/usr/share/kicad/footprints"
OX, OY = 100.0, 100.0
mm = pcbnew.FromMM

OPT_Y = 1.4      # optics: pad centre line; the lens tip ends 0.05 mm inside the board edge
POWER = {"GND": 0.25, "+5V": 0.25, "+3V3": 0.25, "/VBUS": 0.4, "/VBUS_F": 0.4,
         "/VEXT": 0.6, "/VEXT_F": 0.6}
DRU = """(version 1)

# JLCPCB 2-layer standard capabilities
(rule "track width" (constraint track_width (min 0.127mm)))
(rule "clearance" (constraint clearance (min 0.127mm)))
(rule "via" (constraint via_diameter (min 0.45mm)) (constraint hole_size (min 0.3mm)))
(rule "edge" (constraint edge_clearance (min 0.3mm)))

# Side-looking optics: the lens is meant to sit at the board edge.
(rule "optics at the edge"
  (constraint edge_clearance (min 0mm))
  (condition "A.Reference == 'OP*'"))
"""


def netlist(project):
    out = f"/tmp/ir-touch/{project}.net"
    os.makedirs("/tmp/ir-touch", exist_ok=True)
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", out, f"{project}.kicad_sch"],
                   cwd=f"{K}/{project}", check=True, stdout=subprocess.DEVNULL)
    t = open(out).read()
    comps = {}
    for m in re.finditer(r'\(comp \(ref "([^"]+)"\)(.*?)\(sheetpath', t, re.S):
        ref, body = m.groups()
        comps[ref] = dict(value=re.search(r'\(value "([^"]*)"\)', body).group(1),
                          fp=re.search(r'\(footprint "([^"]*)"\)', body).group(1))
    pin_net = {}
    i = t.index("(nets")
    for b in re.split(r'\n\s*\(net ', t[i:])[1:]:
        n = re.search(r'\(name "([^"]*)"\)', b).group(1)
        for r, p in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', b):
            pin_net[(r, p)] = n
    return comps, pin_net


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(K, "lib", "ir_touch.pretty") if lib == "ir_touch" else f"{STD}/{lib}.pretty"
    fp = pcbnew.FootprintLoad(path, name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


# ----------------------------------------------------------------- layouts --
def anode_bus(P):
    """+5V for all LED anodes: stub + via under every anode pad, straight lane on In2"""
    pre, yv = [], 2.65
    xs = [P / 2 + P * k - 1.65 for k in range(8)]          # pad 2 = anode, left of the lens
    for x in xs:
        pre.append(("track", "+5V", 0, x, OPT_Y, x, yv, 0.4))
        pre.append(("via", "+5V", x, yv))
    pre.append(("track", "+5V", 1, xs[0], yv, xs[-1], yv, 0.4))
    return pre


def emitter_layout(P):
    L, W, yc = 8 * P, 18.0, 10.4
    r = L - 40
    pl = {f"D{k + 1}": (P / 2 + P * k, OPT_Y, 0) for k in range(8)}
    if P == 10:     # 80 mm: connectors face each other in the middle (70 mm jumper)
        c = L / 2
        pl.update({"J1": (c - 3.1, yc, 270), "J2": (c + 3.1, yc, 90),
                   "U1": (26.0, yc, 0), "R1": (27.0, 15.6, 0), "C1": (23.2, 15.6, 0),
                   "U9": (52.0, yc, 0), "C8": (50.0, 14.6, 90), "C9": (54.0, 14.6, 90),
                   "C2": (57.5, yc - 1.5, 90), "C3": (57.5, 14.6, 90),
                   "TP1": (61.0, 15.6, 0), "TP2": (64.5, 15.6, 0)})
        return L, W, pl, []
    pl.update({"J1": (16.9, yc, 270), "J2": (L - 16.9, yc, 90),
               "U1": (6.0, yc, 0), "R1": (7.0, 15.6, 0), "C1": (3.2, 15.6, 0),
               "U9": (r + 32.0, yc, 0), "C8": (r + 30.0, 14.6, 90), "C9": (r + 34.0, 14.6, 90),
               "C2": (r + 37.5, yc - 1.5, 90), "C3": (r + 37.5, 14.6, 90),
               "TP1": (r + 30.5, 5.0, 0), "TP2": (r + 34.0, 5.0, 0)})
    return L, W, pl, []


def receiver_layout(P):
    L, W, yc = 8 * P, 20.5, 13.0
    r = L - 40
    pl = {}
    for k in range(8):
        x = P / 2 + P * k
        pl[f"Q{k + 1}"] = (x, OPT_Y, 0)
        pl[f"R{k + 1}"] = (x - 1.65, 4.45, 90)                 # pull-up below the optic
    if P == 10:
        c = L / 2
        pl.update({"J1": (c - 3.1, yc, 270), "J2": (c + 3.1, yc, 90),
                   "U1": (22.0, yc, 0), "C1": (19.0, 18.4, 0), "C3": (51.0, 17.8, 0),
                   "U2": (51.5, yc - 1.0, 0), "U9": (56.0, yc - 1.0, 0),
                   "C2": (58.6, 17.0, 90), "C8": (54.6, 17.8, 90), "C9": (56.6, 17.8, 90),
                   "TP1": (25.5, 18.6, 0), "TP2": (28.5, 18.6, 0)})
        return L, W, pl, []
    pl.update({"J1": (16.9, yc, 270), "J2": (L - 16.9, yc, 90),
               "U1": (6.0, yc, 0), "C1": (3.0, 18.4, 0), "C3": (r + 31.0, 17.8, 0),
               "U2": (r + 31.5, yc - 1.0, 0), "U9": (r + 36.0, yc - 1.0, 0),
               "C2": (r + 38.6, 17.0, 90), "C8": (r + 34.6, 17.8, 90), "C9": (r + 36.6, 17.8, 90),
               "TP1": (7.5, 18.6, 0), "TP2": (10.5, 18.6, 0)})
    return L, W, pl, []


def controller_layout():
    L, W = 80.0, 50.0
    cx, cy = 26.5, 24.0
    pl = {"U1": (cx, cy, 90)}             # Pico 2: USB at the left edge, pins 1-20 along the bottom
    pin_x = {p: cx - 24.13 + (p - 1) * 2.54 for p in range(1, 21)}
    for i, p in enumerate((4, 5, 6, 7, 9, 10, 11, 12, 14)):   # GP2..GP10 series resistors
        pl[f"R{i + 1}"] = (round(pin_x[p], 2), 39.0, 90)
    pl.update({"F1": (10.0, 6.0, 0), "D1": (16.5, 6.0, 0), "R10": (21.0, 8.0, 90),
               "R13": (24.0, 8.0, 90), "R14": (27.0, 8.0, 90), "SW1": (33.0, 7.0, 0),
               "R11": (38.5, 8.0, 90), "U2": (43.0, 8.0, 0), "R12": (47.5, 8.0, 90),
               "C6": (50.0, 8.0, 90), "C5": (43.0, 4.0, 0),
               "J1": (66.0, 45.1, 0),
               "C1": (59.5, 11.0, 90), "C2": (62.0, 11.0, 90),
               "J3": (72.0, 22.0, 0), "F2": (64.0, 20.0, 90), "D2": (64.0, 28.0, 90),
               "H1": (3.5, 3.5, 0), "H2": (76.5, 3.5, 0), "H3": (3.5, 46.5, 0), "H4": (45.0, 46.5, 0)})
    keep = [("pico", cx - 25.5, cy - 8.0, cx + 25.5, cy + 8.0),
            # Pico 2 W antenna (14 x 9 mm, end opposite USB) + margin: no copper on any layer
            ("antenna", cx + 25.5 - 9.5, cy - 7.0, cx + 25.5 + 4.0, cy + 7.0)]
    return L, W, pl, keep


# ------------------------------------------------------------------- build --
def build(project):
    comps, pin_net = netlist(project)
    pre = []
    if project.startswith(("emitter", "receiver")):
        P = int(project.split("-")[1].rstrip("mm"))
        L, W, pl, keep = (emitter_layout if project.startswith("emitter") else receiver_layout)(P)
        if project.startswith("emitter"):
            pre = anode_bus(P)
    else:
        L, W, pl, keep = controller_layout()

    board = pcbnew.BOARD()
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(4)
    board.SetCopperLayerCount(4)
    nc = ds.m_NetSettings.m_DefaultNetClass
    nc.SetClearance(mm(0.15)); nc.SetTrackWidth(mm(0.2)); nc.SetViaDiameter(mm(0.6)); nc.SetViaDrill(mm(0.3))

    nets = {}
    def net(name):
        if name not in nets:
            ni = pcbnew.NETINFO_ITEM(board, name)
            board.Add(ni)
            nets[name] = ni
        return nets[name]

    fps = {}
    for ref, c in comps.items():
        if ref not in pl:
            raise SystemExit(f"{project}: no placement for {ref}")
        fp = load_fp(c["fp"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH("/" + uid(project, "sym", ref)))
        x, y, rot = pl[ref][:3]
        board.Add(fp)
        if len(pl[ref]) > 3 and pl[ref][3] == "B":
            fp.Flip(fp.GetPosition(), False)
        fp.SetPosition(pcbnew.VECTOR2I(mm(OX + x), mm(OY + y)))
        fp.SetOrientationDegrees(rot)
        rf = fp.Reference()
        rf.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        rf.SetTextThickness(mm(0.12))
        if ref[0] in "RCDQH" or ref.startswith("TP"):
            rf.SetVisible(False)
        for pad in fp.Pads():
            n = pin_net.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(net(n))
        fps[ref] = fp

    # board outline
    for (x1, y1, x2, y2) in ((0, 0, L, 0), (L, 0, L, W), (L, W, 0, W), (0, W, 0, 0)):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pcbnew.VECTOR2I(mm(OX + x1), mm(OY + y1)))
        s.SetEnd(pcbnew.VECTOR2I(mm(OX + x2), mm(OY + y2)))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        board.Add(s)

    # ------------------------------------------------------------ routing ---
    names = sorted(nets)
    code = {n: i + 1 for i, n in enumerate(names)}

    def make_router():
        r = Router(L, W, clearance=0.15, edge=0.3, nl=3, via_cost=1.2)
        for ref, fp in fps.items():
            for pad in fp.Pads():
                bb = pad.GetBoundingBox()
                x0 = pcbnew.ToMM(bb.GetLeft()) - OX; x1 = pcbnew.ToMM(bb.GetRight()) - OX
                y0 = pcbnew.ToMM(bb.GetTop()) - OY; y1 = pcbnew.ToMM(bb.GetBottom()) - OY
                th = pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
                layers = (0, 1, 2) if th else ((0,) if pad.IsOnLayer(pcbnew.F_Cu) else (2,))
                nn = pad.GetNetname()
                term = None
                if pad.GetShape() in (pcbnew.PAD_SHAPE_OVAL, pcbnew.PAD_SHAPE_CIRCLE,
                                      pcbnew.PAD_SHAPE_ROUNDRECT):
                    k = min(x1 - x0, y1 - y0) / 2 * 0.35      # stay off the rounded corners
                    if x1 - x0 > y1 - y0:
                        term = (x0 + (y1 - y0) / 2, y0 + k, x1 - (y1 - y0) / 2, y1 - k)
                    else:
                        term = (x0 + k, y0 + (x1 - x0) / 2, x1 - k, y1 - (x1 - x0) / 2)
                r.add_pad(code[nn] if nn in code else -1, layers, x0, y0, x1, y1, smd=not th,
                          name=f"{ref}.{pad.GetNumber()}", term=term)
        for it in pre:
            if it[0] == "track":
                _, nn, lay, x1, y1, x2, y2, w = it
                r.add_pad(code[nn], (lay,), min(x1, x2) - w / 2, min(y1, y2) - w / 2,
                          max(x1, x2) + w / 2, max(y1, y2) + w / 2, smd=False, name="pre")
            else:
                _, nn, x, y = it
                r.add_pad(code[nn], (0, 1, 2), x - 0.3, y - 0.3, x + 0.3, y + 0.3, smd=False, name="pre")
        for name, x0, y0, x1, y1 in keep:
            r.keepout(x0, y0, x1, y1, tracks_layers=(0, 1, 2) if name == "antenna" else (0,), vias=False)
        # optics: no copper between the lenses and the edge on top
        return r

    jnets = {pin_net[(r_, p_)] for (r_, p_) in pin_net if r_ in ("J1", "J2")}

    def order_key(n):
        if n == "/ANA":
            return (-1, n)
        if n == "GND":
            return (9, n)
        if n in jnets and n not in POWER:
            return (0, n)
        if n.startswith("/SIG"):
            return (1, n)
        if n in POWER:
            return (2, n)
        return (3, n)

    order = sorted(names, key=order_key)
    r = make_router()
    t0 = time.time()
    failed, conflicts = negotiate(r, [(code[n], POWER.get(n, 0.2), n == "GND") for n in order],
                                  iterations=int(os.environ.get("ITER", "40")))
    inv0 = {v: k for k, v in code.items()}
    failed = [inv0[f] for f in failed]
    print(f"  routed in {time.time() - t0:.0f}s, conflicts left {conflicts}, unrouted {failed}")
    inv = {v: k for k, v in code.items()}
    for it in pre:
        if it[0] == "track":
            _, nn, lay, x1, y1, x2, y2, w = it
            r.tracks.append((code[nn], lay, [(x1, y1), (x2, y2)], w))
        else:
            r.vias.append((code[it[1]], it[2], it[3]))
    for netc, layer, pts, w in r.tracks:
        lay = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)[layer]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(mm(OX + x1), mm(OY + y1)))
            t.SetEnd(pcbnew.VECTOR2I(mm(OX + x2), mm(OY + y2)))
            t.SetWidth(mm(w)); t.SetLayer(lay); t.SetNet(nets[inv[netc]])
            board.Add(t)
    seen = set()
    for netc, x, y in r.vias:
        if (x, y) in seen:
            continue
        seen.add((x, y))
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(mm(OX + x), mm(OY + y)))
        v.SetDrill(mm(0.3)); v.SetWidth(mm(0.6)); v.SetNet(nets[inv[netc]])
        board.Add(v)

    for name, x0, y0, x1, y1 in keep:
        if name != "antenna":
            continue
        ra = pcbnew.ZONE(board)
        ra.SetIsRuleArea(True)
        ra.SetLayerSet(pcbnew.LSET.AllCuMask())
        ra.SetDoNotAllowCopperPour(True); ra.SetDoNotAllowTracks(True); ra.SetDoNotAllowVias(True)
        ra.SetDoNotAllowPads(False); ra.SetDoNotAllowFootprints(False)
        ra.SetZoneName("Pico2W_antenna_keepout")
        o = ra.Outline(); o.NewOutline()
        g = 0.4      # rule area slightly inside the router keep-out (track width)
        for x, y in ((x0 + g, y0 + g), (x1 - g, y0 + g), (x1 - g, y1 - g), (x0 + g, y1 - g)):
            o.Append(mm(OX + x), mm(OY + y))
        board.Add(ra)
        txt = pcbnew.PCB_TEXT(board)
        txt.SetText("Pico 2 W\nANTENNA\nkeep-out")
        txt.SetLayer(pcbnew.F_SilkS)
        txt.SetTextSize(pcbnew.VECTOR2I(mm(1.0), mm(1.0))); txt.SetTextThickness(mm(0.15))
        txt.SetPosition(pcbnew.VECTOR2I(mm(OX + x1 + 3.5), mm(OY + (y0 + y1) / 2)))
        board.Add(txt)

    # GND pours on both layers
    for lay in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        ls = pcbnew.LSET(); ls.AddLayer(lay)
        z.SetLayerSet(ls)
        z.SetNet(nets["GND"])
        o = z.Outline()
        o.NewOutline()
        for x, y in ((0.3, 0.3), (L - 0.3, 0.3), (L - 0.3, W - 0.3), (0.3, W - 0.3)):
            o.Append(mm(OX + x), mm(OY + y))
        z.SetLocalClearance(mm(0.25))
        z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetThermalReliefGap(mm(0.25))
        z.SetThermalReliefSpokeWidth(mm(0.3))
        board.Add(z)

    # silkscreen label on the back
    t = pcbnew.PCB_TEXT(board)
    t.SetText(f"IR TOUCH {project.upper()} rev A   E [ ]  R [ ]")
    t.SetLayer(pcbnew.B_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(mm(1.0), mm(1.0)))
    t.SetTextThickness(mm(0.15))
    t.SetPosition(pcbnew.VECTOR2I(mm(OX + L / 2), mm(OY + W - 1.6)))
    t.SetMirrored(True)
    board.Add(t)

    d = os.path.join(K, project)
    path = os.path.join(d, f"{project}.kicad_pcb")
    board.Save(path)
    fill(path)
    open(os.path.join(d, f"{project}.kicad_dru"), "w").write(DRU)
    open(os.path.join(d, "fp-lib-table"), "w").write(
        '(fp_lib_table\n  (lib (name "ir_touch")(type "KiCad")(uri "${KIPRJMOD}/../lib/ir_touch.pretty")'
        '(options "")(descr "IR touch frame footprints"))\n)\n')
    print(f"{project}: saved, unrouted nets: {failed}")
    return failed


def fill(path):
    b = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)


if __name__ == "__main__":
    which = sys.argv[1:] or ["emitter-5mm", "receiver-5mm", "emitter-10mm", "receiver-10mm", "controller"]
    for p in which:
        build(p)
