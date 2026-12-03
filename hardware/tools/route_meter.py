#!/usr/bin/env python3
"""Route the PWR/SWR meter board.

usage:
    /usr/bin/python3 route_meter.py prep      # rules, RF line, keep-outs, DSN export
    xvfb-run -a java -jar freerouting.jar -de out/board.dsn -do out/board.ses -mp 60 -mt 0
    /usr/bin/python3 route_meter.py finish    # SES import, GND vias, pours, fences, DRC

2 layers: F.Cu signals + GND pour, B.Cu mostly a solid GND plane. No B.Cu tracks under the RF
section (y < 22 mm), so the 50 ohm line and the couplers always see an unbroken ground.
"""
import json
import os
import shutil
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import boardcfg as cfg  # noqa: E402

PRJ = os.path.normpath(os.path.join(HERE, "..", "pwr-swr-meter"))
NAME = "pwr-swr-meter"
cfg.PRJ, cfg.PCB, cfg.PRO = PRJ, os.path.join(PRJ, NAME + ".kicad_pcb"), os.path.join(PRJ, NAME + ".kicad_pro")
cfg.W, cfg.H = 96.0, 69.0
cfg.MODULES, cfg.COUPLERS, cfg.CHAINS, cfg.EDGE_GAPS = [], [], [], []
import route_pcb as rp  # noqa: E402
import inspect  # noqa: E402

# JLCPCB 2-layer: every via 0.6 / 0.3 mm
_add_via = rp.add_via


def _via(board, x, y, net, dia=0.6, drill=0.3):
    _add_via(board, x, y, net, 0.6, 0.3)


rp.add_via = _via
_src = inspect.getsource(rp.gnd_fanout).replace(
    "((0.55, 0.5, 0.25), (0.8, 0.5, 0.25), (1.1, 0.5, 0.25),\n"
    "                              (0.5, 0.45, 0.2), (0.8, 0.45, 0.2), (1.2, 0.45, 0.2), (1.6, 0.45, 0.2))",
    "((0.6, 0.6, 0.3), (0.9, 0.6, 0.3), (1.2, 0.6, 0.3), (1.6, 0.6, 0.3))")
_src2 = inspect.getsource(rp.stitch_islands).replace("r=0.225, clear=0.15", "r=0.3, clear=0.2")
_src = _src.replace("            c = p.GetPosition()\n",
                    "            c = p.GetPosition()\n"
                    "            if (fp.GetReference(), p.GetNumber()) in SKIP_FANOUT:\n"
                    "                continue\n", 1)
assert "SKIP_FANOUT" in _src
rp.SKIP_FANOUT = set()
assert "(0.6, 0.6, 0.3)" in _src and "r=0.3, clear=0.2" in _src2
exec(_src, rp.__dict__)
exec(_src2, rp.__dict__)

W_RF = 2.6
rp.NETCLASSES = [
    ("Default", 0.25, 0.20, 0.60, 0.30, []),
    ("Power", 0.50, 0.20, 0.60, 0.30, ["VIN_*", "VBUS*", "BUCK_SW", "BUCK_OUT", "+5V", "MCU_5V", "CYD_5V"]),
    ("PowerFine", 0.35, 0.20, 0.60, 0.30, ["+3V3", "+5VA", "+3.3VA"]),
    ("RF", W_RF, 1.50, 0.60, 0.30, ["RF_*"]),
    ("CPL", 0.80, 0.40, 0.60, 0.30, ["CPL_*"]),
]
RF_ZONE_Y = 22.0
Y_RF = 12.0
_obstacles, _obstacles_all = rp.obstacles, rp.obstacles_all


def _extra():
    W, H, n = cfg.W, cfg.H, 5.6
    return [(0.0, Y_RF - 3.0, W, Y_RF + 3.0),          # F.Cu via keep-out along the RF line
            (-1, -1, n, n), (W - n, -1, W + 1, n), (-1, H - n, n, H + 1), (W - n, H - n, W + 1, H + 1)]


rp.obstacles = lambda board: _obstacles(board) + _extra()
rp.obstacles_all = lambda board: _obstacles_all(board) + _extra()      # no B.Cu tracks above this line
OUT = os.path.join(PRJ, "out")
DRU = """(version 1)

# Panel N jacks: the centre-pin pad starts at the board edge by design.
(rule "N jack pads at the board edge"
\t(constraint edge_clearance (min 0mm))
\t(condition "A.insideCourtyard('J101') || A.insideCourtyard('J102')"))

# Printed couplers / tap: copper drawn inside the footprints (net ties) is intentional.
(rule "coupler copper"
\t(constraint clearance (min 0.2mm))
\t(condition "A.insideCourtyard('DC101') || A.insideCourtyard('DC102') || A.insideCourtyard('CT101')"))
"""


def project_files():
    src = os.path.join(HERE, "..", "sa818-single", "sa818-single.kicad_pro")
    if not os.path.exists(cfg.PRO):
        d = json.load(open(src))
        d["meta"]["filename"] = NAME + ".kicad_pro"
        d.get("sheets", []).clear()
        json.dump(d, open(cfg.PRO, "w"), indent=2)
    rp.write_project_rules()
    d = json.load(open(cfg.PRO))
    d["board"]["design_settings"]["track_widths"] = [0.0, 0.25, 0.5, 0.8, W_RF]
    d["board"]["design_settings"]["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0},
                                                       {"diameter": 0.6, "drill": 0.3}]
    r = d["board"]["design_settings"]["rules"]
    r.update(min_through_hole_diameter=0.3, min_via_diameter=0.5, min_clearance=0.2, min_track_width=0.2)
    json.dump(d, open(cfg.PRO, "w"), indent=2)
    open(os.path.join(PRJ, NAME + ".kicad_dru"), "w").write(DRU)


CPL_LINKS = [("DC101", "3", "R201", "1"), ("DC101", "3", "R202", "1"), ("DC101", "4", "R101", "1"),
             ("DC102", "3", "R102", "1"), ("DC102", "4", "R206", "1"), ("DC102", "4", "R207", "1")]
# GND pads in tight spots: their fan-out via is found before autorouting and its room is reserved
RESERVE = {("U401", "1"), ("U401", "3"), ("C401", "2")}
rp.NOT_ROUTED = {"GND", "CPL_FWD", "CPL_REF", "/RF/CPL_FWD_T", "/RF/CPL_REF_T"}


def reserve_fanout(board):
    """Find the GND fan-out via spots now, then swap each via and stub for a small keepout so the
    autorouter leaves the room free; finish() removes the keepouts and places the vias for real."""
    pads = {}
    for ref, num in RESERVE:
        p = [q for q in board.FindFootprintByReference(ref).Pads() if q.GetNumber() == num][0]
        pads[(p.GetPosition().x, p.GetPosition().y)] = (ref, num)
    rp.gnd_fanout(board)
    fan = [t for t in board.GetTracks() if t.GetNetname() == "GND" and t.GetClass() in ("PCB_VIA", "PCB_TRACK")]
    keep_ends = set()
    for t in fan:
        if t.GetClass() == "PCB_TRACK" and (t.GetStart().x, t.GetStart().y) in pads:
            keep_ends.add((t.GetEnd().x, t.GetEnd().y))
    gnd_items = []
    for t in fan:
        if t.GetClass() == "PCB_TRACK" and (t.GetStart().x, t.GetStart().y) in pads or \
                t.GetClass() == "PCB_VIA" and (t.GetPosition().x, t.GetPosition().y) in keep_ends:
            gnd_items.append(t)
        else:
            board.Remove(t)      # ordinary fan-out is redone after routing
    import json
    rec = [{"via": t.GetClass() == "PCB_VIA", "s": [t.GetStart().x, t.GetStart().y],
            "e": [t.GetEnd().x, t.GetEnd().y], "w": t.GetWidth(),
            "drill": t.GetDrillValue() if t.GetClass() == "PCB_VIA" else 0} for t in gnd_items]
    os.makedirs(OUT, exist_ok=True)
    json.dump(rec, open(os.path.join(OUT, "fanout.json"), "w"))
    n = 0
    for t in gnd_items:
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            r = t.GetWidth() / 2 + rp.mm(0.22)
            box = (p.x - r, p.y - r, p.x + r, p.y + r)
            layers = (pcbnew.F_Cu, pcbnew.B_Cu)
        else:
            w = t.GetWidth() / 2 + rp.mm(0.12)
            s, e = t.GetStart(), t.GetEnd()
            # start the box at the pad edge, not the pad centre: neighbouring pins stay reachable
            import math
            L = math.hypot(e.x - s.x, e.y - s.y)
            k = min(rp.mm(0.5), L * 0.5) / L if L else 0
            s = pcbnew.VECTOR2I(int(s.x + (e.x - s.x) * k), int(s.y + (e.y - s.y) * k))
            box = (min(s.x, e.x) - w, min(s.y, e.y) - w, max(s.x, e.x) + w, max(s.y, e.y) + w)
            layers = (pcbnew.F_Cu,)
        for layer in layers:
            z = pcbnew.ZONE(board)
            z.SetIsRuleArea(True)
            z.SetZoneName("fanout")
            z.SetLayer(layer)
            z.SetDoNotAllowTracks(True)
            z.SetDoNotAllowVias(True)
            z.SetDoNotAllowCopperPour(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            ol = z.Outline()
            ol.NewOutline()
            for x, y in ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])):
                ol.Append(int(x), int(y))
            board.Add(z)
        board.Remove(t)
        n += 1
    print("prep: reserved", n, "GND fan-out items")


def cpl_links(board):
    """Coupler ports to their termination / attenuator resistors: short hand-drawn 0.8 mm tracks."""
    def port(ref, num):     # several pads share a number (vias, compensation); the port is the lowest one
        f = board.FindFootprintByReference(ref)
        p = max((p for p in f.Pads() if p.GetNumber() == num), key=lambda p: p.GetPosition().y)
        return pcbnew.ToMM(p.GetPosition().x) - rp.OX, pcbnew.ToMM(p.GetPosition().y) - rp.OY, p.GetNet()

    for a, pa, b, pb in CPL_LINKS:
        xa, ya, net = port(a, pa)
        xb, yb, _ = rp.pad_xy(board, b, pb)
        rp.track(board, [(xa, ya), (xb, ya + 0.6), (xb, yb)] if abs(xa - xb) > 0.1 else [(xa, ya), (xb, yb)],
                 net, width=0.8)


def rf_line(board):
    segs = [("J101", "1", "DC101", "1"), ("DC101", "2", "DC102", "1"), ("DC102", "2", "J102", "1")]
    for a, pa, b, pb in segs:
        xa, ya, net = rp.pad_xy(board, a, pa)
        xb, yb, _ = rp.pad_xy(board, b, pb)
        if a == "J101":
            xa -= 0.9           # cover the N jack pad, round end stays 0.3 mm inside the edge
        if b == "J102":
            xb += 0.9
        rp.track(board, [(xa, ya), (xb, yb)], net, width=W_RF)


def keepout_rect(board, layer, x0, y0, x1, y1, tracks=True, vias=False, pour=False):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetLayer(layer)
    z.SetDoNotAllowTracks(tracks)
    z.SetDoNotAllowVias(vias)
    z.SetDoNotAllowCopperPour(pour)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ol.Append(rp.mm(rp.OX + x), rp.mm(rp.OY + y))
    board.Add(z)


def prep():
    project_files()
    board = pcbnew.LoadBoard(cfg.PCB)
    rf_line(board)
    cpl_links(board)
    keepout_rect(board, pcbnew.B_Cu, 0.0, 0.0, cfg.W, RF_ZONE_Y)
    # no vias of other nets inside the RF line's ground gap
    keepout_rect(board, pcbnew.F_Cu, 0.0, Y_RF - 3.0, cfg.W, Y_RF + 3.0, tracks=False, vias=True)
    reserve_fanout(board)
    board.Save(cfg.PCB)
    os.makedirs(OUT, exist_ok=True)
    dsn = os.path.join(OUT, "board.dsn")
    ok = pcbnew.ExportSpecctraDSN(board, dsn)
    rp.fix_dsn(dsn)
    print("prep: RF line routed, DSN export", "ok" if ok else "FAILED")


def finish():
    board = pcbnew.LoadBoard(cfg.PCB)
    nw, nv = rp.import_ses(board, os.path.join(OUT, "board.ses"))
    print(f"SES import: {nw} track segments, {nv} vias")
    gnd = board.FindNet("GND")
    for z in [z for z in board.Zones() if z.GetZoneName() == "fanout"]:
        board.Remove(z)
    import json
    nf = 0
    for it in json.load(open(os.path.join(OUT, "fanout.json"))):
        if it["via"]:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(*it["s"]))
            v.SetWidth(it["w"]); v.SetDrill(it["drill"])
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(gnd)
            board.Add(v)
            nf += 1
        else:
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(*it["s"])); t.SetEnd(pcbnew.VECTOR2I(*it["e"]))
            t.SetWidth(it["w"]); t.SetLayer(pcbnew.F_Cu); t.SetNet(gnd)
            board.Add(t)
    rp.SKIP_FANOUT = set(RESERVE)
    nf += rp.gnd_fanout(board)
    # GND fence along the RF line (both sides where there is room)
    obs = rp.obstacles_all(board)
    for ref in ("DC101", "DC102", "CT101"):
        obs.append(rp.coupler_bbox(board, ref, m=0.6))
    y = Y_RF
    nfence = rp.fence(board, [(1.0, y), (95.0, y)], gnd, obs, offset=3.6, step=2.5)
    rp.add_zone(board, pcbnew.F_Cu, gnd, 0)
    rp.add_zone(board, pcbnew.B_Cu, gnd, 0)
    for z in [board.GetArea(i) for i in range(board.GetAreaCount())]:
        if not z.GetIsRuleArea():
            rp.set_outline(z, outline())
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    n = rp.stitch(board, step=4.0)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    n += rp.stitch_islands(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    n += rp.bridge_orphan_gnd_pads(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    ni, left = island_vias(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # pad_vias() kept for boards where a fan-out spot could not be reserved
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    print(f"island vias: {ni}, islands still without a via: {left}")
    print(f"dropped: {drop_orphans(board)} dangling GND vias / via-less pour islands")
    board.Save(cfg.PCB)
    rep = os.path.join(OUT, "drc.txt")
    pcbnew.WriteDRCReport(board, rep, pcbnew.EDA_UNITS_MILLIMETRES, True)
    print(f"finish: {nf} fan-out vias, {nfence} fence vias, {n} stitching vias, DRC -> {rep}")


def pad_vias(board, pads):
    """Give a GND pad that only touches a via-less pour island its own via: search a ring of spots
    around it for one inside the B.Cu GND fill whose F.Cu stub is clear of all other copper."""
    import math
    gnd = board.FindNet("GND")
    bz = [z for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "GND" and z.GetLayer() == pcbnew.B_Cu][0]
    bp = bz.GetFilledPolysList(pcbnew.B_Cu)
    others = []
    for t in board.GetTracks():
        if t.GetNetname() != "GND" and t.IsOnLayer(pcbnew.F_Cu):
            others.append(("seg", t))
    for f in board.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() != "GND" and p.IsOnLayer(pcbnew.F_Cu):
                others.append(("pad", p))
    n = 0
    for ref, num in pads:
        f = board.FindFootprintByReference(ref)
        p = [q for q in f.Pads() if q.GetNumber() == num][0]
        c = p.GetPosition()
        best = None
        for rr in [x / 10 for x in range(8, 36, 2)]:
            for a in range(0, 360, 10):
                vx = int(c.x + rp.mm(rr) * math.cos(math.radians(a)))
                vy = int(c.y + rp.mm(rr) * math.sin(math.radians(a)))
                v = pcbnew.VECTOR2I(vx, vy)
                ring = [pcbnew.VECTOR2I(int(vx + rp.mm(0.36) * math.cos(k * math.pi / 4)),
                                        int(vy + rp.mm(0.36) * math.sin(k * math.pi / 4))) for k in range(8)]
                if not any(all(bp.Outline(i).PointInside(q) for q in ring) for i in range(bp.OutlineCount())):
                    continue
                seg = pcbnew.SEG(c, v)
                ok = True
                for kind, o in others:
                    if kind == "seg":
                        if o.GetClass() == "PCB_VIA":
                            d = seg.Distance(o.GetPosition()) - o.GetWidth() / 2
                        else:
                            d = seg.Distance(pcbnew.SEG(o.GetStart(), o.GetEnd())) - o.GetWidth() / 2
                    else:
                        d = o.GetEffectivePolygon().Outline(0).Collide(seg, rp.mm(0.55)) and 0 or rp.mm(1)
                    if d < rp.mm(0.3 + 0.25):
                        ok = False
                        break
                if ok:
                    best = v
                    break
            if best:
                break
        if best:
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(c); t.SetEnd(best); t.SetWidth(rp.mm(0.3)); t.SetLayer(pcbnew.F_Cu); t.SetNet(gnd)
            board.Add(t)
            rp.add_via(board, pcbnew.ToMM(best.x) - rp.OX, pcbnew.ToMM(best.y) - rp.OY, gnd)
            n += 1
        else:
            print("pad_vias: no spot for", ref, num)
    return n


def drop_orphans(board):
    """Delete GND vias that touch no track and are not inside the GND fill on both layers, and remove
    F.Cu pour islands that hold no GND via or PTH pad (their SMD pads are tied by tracks anyway)."""
    fills = {}
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == "GND":
            fills[z.GetLayer()] = z
    def in_fill(layer, pos):
        fp = fills[layer].GetFilledPolysList(layer)
        return any(fp.Outline(i).PointInside(pos) for i in range(fp.OutlineCount()))
    ends = set()
    for t in board.GetTracks():
        if t.GetClass() == "PCB_TRACK" and t.GetNetname() == "GND":
            ends |= {(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)}
    n = 0
    for v in [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]:
        p = v.GetPosition()
        if (p.x, p.y) not in ends and not (in_fill(pcbnew.F_Cu, p) and in_fill(pcbnew.B_Cu, p)):
            board.Remove(v)
            n += 1
    anchors = [t.GetPosition() for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]
    anchors += [p.GetPosition() for f in board.GetFootprints() for p in f.Pads()
                if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    z = fills[pcbnew.F_Cu]
    fp = z.GetFilledPolysList(pcbnew.F_Cu)
    for i in reversed(range(fp.OutlineCount())):
        if not any(fp.Outline(i).PointInside(a) for a in anchors):
            fp.DeletePolygon(i)
            n += 1
    z.SetFilledPolysList(pcbnew.F_Cu, fp)
    return n


def island_vias(board):
    """A 0.6 mm GND via inside every F.Cu pour island that has none (the island fill already keeps
    clearance from other copper, so a via whose whole pad lies inside the fill is DRC clean)."""
    import math
    gnd = board.FindNet("GND")
    vias = [t.GetPosition() for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]
    vias += [p.GetPosition() for f in board.GetFootprints() for p in f.Pads()
             if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    bfill = []
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetLayer() == pcbnew.B_Cu and z.GetNetname() == "GND":
            bp = z.GetFilledPolysList(pcbnew.B_Cu)
            bfill += [bp.Outline(k) for k in range(bp.OutlineCount())]
    n = 0
    left = []
    for z in board.Zones():
        if z.GetIsRuleArea() or z.GetLayer() != pcbnew.F_Cu:
            continue
        fp = z.GetFilledPolysList(pcbnew.F_Cu)
        for i in range(fp.OutlineCount()):
            ol = fp.Outline(i)
            if any(ol.PointInside(v) for v in vias):
                continue
            bb = ol.BBox()
            done = False
            x = bb.GetLeft()
            while x <= bb.GetRight() and not done:
                y = bb.GetTop()
                while y <= bb.GetBottom() and not done:
                    c = pcbnew.VECTOR2I(int(x), int(y))
                    pts = [c] + [pcbnew.VECTOR2I(int(x + rp.mm(0.36) * math.cos(a * math.pi / 4)),
                                                 int(y + rp.mm(0.36) * math.sin(a * math.pi / 4))) for a in range(8)]
                    if all(ol.PointInside(p) for p in pts) and any(all(b.PointInside(p) for p in pts) for b in bfill):
                        rp.add_via(board, pcbnew.ToMM(x) - rp.OX, pcbnew.ToMM(y) - rp.OY, gnd)
                        n += 1
                        done = True
                    y += rp.mm(0.1)
                x += rp.mm(0.1)
            if not done:
                left.append((round(pcbnew.ToMM(bb.GetCenter().x) - rp.OX, 1), round(pcbnew.ToMM(bb.GetCenter().y) - rp.OY, 1)))
    return n, left


def outline(m=0.3, n=5.0):
    W, H = cfg.W, cfg.H
    return [(n + m, m), (W - n - m, m), (W - n - m, n + m), (W - m, n + m), (W - m, H - n - m),
            (W - n - m, H - n - m), (W - n - m, H - m), (n + m, H - m), (n + m, H - n - m),
            (m, H - n - m), (m, n + m), (n + m, n + m)]


if __name__ == "__main__":
    {"prep": prep, "finish": finish}[sys.argv[1]]()
