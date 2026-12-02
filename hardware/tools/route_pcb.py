#!/usr/bin/env python3
"""Routing pipeline for sa818-radio-board.kicad_pcb (KiCad 7 pcbnew python).

    route_pcb.py prep    -> net classes, layer setup, hand-routed RF lines + via fences,
                            GND planes, Specctra DSN export (out/board.dsn)
    (run Freerouting on out/board.dsn -> out/board.ses)
    route_pcb.py finish  -> import SES, stitching vias, fill zones, DRC report (out/drc.txt)
"""
import json
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, "..", "sa818-radio-board"))
PCB = os.path.join(PRJ, "sa818-radio-board.kicad_pcb")
PRO = os.path.join(PRJ, "sa818-radio-board.kicad_pro")
OUT = os.path.join(PRJ, "out")
OX, OY = 50.0, 50.0
W, H = 100.0, 100.0

W_RF = 0.38
NETCLASSES = [
    # name, track, clearance, via dia, via drill, patterns
    ("Default", 0.20, 0.15, 0.50, 0.25, []),
    ("Power", 0.50, 0.20, 0.60, 0.30,
     ["*VSW", "*VSYS", "*VIN", "VBUS", "*VBUS_C*", "*VDC_*", "+BATT", "*BAT_N", "*BAT_IN", "*SPK_*", "*FS_D*"]),
    # power nets that must enter 0.5 mm pitch pins (QFN/VSON/VSSOP)
    ("PowerFine", 0.30, 0.15, 0.50, 0.25, ["+3V3", "*CHG_SW", "*CHG_PMID", "*BB_L*", "VAMP"]),
    # SA818 supplies are copper zones on In2 (not autorouted)
    ("RFSupply", 0.80, 0.15, 0.60, 0.30, ["VRF_*"]),
    ("RF", W_RF, 0.25, 0.50, 0.25, ["*RF_*", "*CPL_*"]),
]
NOT_ROUTED = {"GND"}   # planes / zones + fan-out vias


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def write_project_rules():
    d = json.load(open(PRO))
    base = d["net_settings"]["classes"][0]
    classes = []
    for name, tw, cl, vd, vh, _ in NETCLASSES:
        c = dict(base)
        c.update(name=name, track_width=tw, clearance=cl, via_diameter=vd, via_drill=vh)
        classes.append(c)
    d["net_settings"]["classes"] = classes
    d["net_settings"]["netclass_patterns"] = [
        {"netclass": name, "pattern": pat} for name, *_, pats in NETCLASSES for pat in pats]
    r = d["board"]["design_settings"]["rules"]
    r.update(min_clearance=0.15, min_track_width=0.15, min_via_diameter=0.45, min_through_hole_diameter=0.25,
             min_copper_edge_clearance=0.3, min_hole_clearance=0.25)
    r["min_through_hole_diameter"] = 0.2  # QFN thermal vias (JLC 4-layer allows 0.15-0.2 mm)
    d["board"]["design_settings"]["track_widths"] = [0.0, 0.2, 0.38, 0.6, 1.0]
    d["board"]["design_settings"]["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0},
                                                       {"diameter": 0.5, "drill": 0.25},
                                                       {"diameter": 0.6, "drill": 0.3}]
    json.dump(d, open(PRO, "w"), indent=2)


def pad_xy(board, ref, num):
    fp = board.FindFootprintByReference(ref)
    for p in fp.Pads():
        if p.GetNumber() == num:
            v = p.GetPosition()
            return pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY, p.GetNet()
    raise KeyError(ref + "." + num)


def track(board, pts_mm, net, width=W_RF, layer=pcbnew.F_Cu):
    for (x0, y0), (x1, y1) in zip(pts_mm, pts_mm[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pt(x0, y0))
        t.SetEnd(pt(x1, y1))
        t.SetWidth(mm(width))
        t.SetLayer(layer)
        t.SetNet(net)
        board.Add(t)


def obstacles(board):
    """Rectangles (mm) of every non-GND pad and every existing track, for via placement checks."""
    obs = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.IsOnLayer(pcbnew.F_Cu):
                pass
            b = p.GetBoundingBox()
            obs.append((pcbnew.ToMM(b.GetLeft()) - OX, pcbnew.ToMM(b.GetTop()) - OY,
                        pcbnew.ToMM(b.GetRight()) - OX, pcbnew.ToMM(b.GetBottom()) - OY))
        # module bodies (castellated SA818 area) are fine for vias only outside the courtyard
        if fp.GetReference() in ("U101", "U201"):
            b = fp.GetBoundingBox(False, False)
            obs.append((pcbnew.ToMM(b.GetLeft()) - OX, pcbnew.ToMM(b.GetTop()) - OY,
                        pcbnew.ToMM(b.GetRight()) - OX, pcbnew.ToMM(b.GetBottom()) - OY))
    for ref in ("DC101", "DC201"):
        obs.append(coupler_rect(board, ref))
    for t in board.GetTracks():
        if t.GetClass() == "PCB_TRACK":
            b = t.GetBoundingBox()
            obs.append((pcbnew.ToMM(b.GetLeft()) - OX, pcbnew.ToMM(b.GetTop()) - OY,
                        pcbnew.ToMM(b.GetRight()) - OX, pcbnew.ToMM(b.GetBottom()) - OY))
    return obs


def via_ok(x, y, obs, r=0.25, clear=0.25):
    if x < 1.0 or y < 1.0 or x > W - 1.0 or y > H - 1.0:
        return False
    rr = r + clear
    for (x0, y0, x1, y1) in obs:
        if x0 - rr < x < x1 + rr and y0 - rr < y < y1 + rr:
            return False
    return True


def add_via(board, x, y, net, dia=0.5, drill=0.25):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pt(x, y))
    v.SetWidth(mm(dia))
    v.SetDrill(mm(drill))
    v.SetNet(net)
    board.Add(v)


def coupler_bbox(board, ref, m=0.3):
    b = board.FindFootprintByReference(ref).GetBoundingBox(False, False)
    return (pcbnew.ToMM(b.GetLeft()) - OX - m, pcbnew.ToMM(b.GetTop()) - OY - m,
            pcbnew.ToMM(b.GetRight()) - OX + m, pcbnew.ToMM(b.GetBottom()) - OY + m)


def fence(board, path, gnd, obs, offset=1.0, step=1.6):
    """GND vias on both sides of an RF path (grounded coplanar line)."""
    n = 0
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-6:
            continue
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -uy, ux
        k = 0.0
        while k <= L:
            for s in (-1, 1):
                x = x0 + ux * k + s * nx * offset
                y = y0 + uy * k + s * ny * offset
                if via_ok(x, y, obs):
                    add_via(board, x, y, gnd)
                    obs.append((x - 0.25, y - 0.25, x + 0.25, y + 0.25))
                    n += 1
            k += step
    return n


def add_zone(board, layer, net, priority=0, clearance=0.25):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetAssignedPriority(priority) if hasattr(z, "SetAssignedPriority") else z.SetPriority(priority)
    z.SetLocalClearance(mm(clearance))
    z.SetMinThickness(mm(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetThermalReliefGap(mm(0.3))
    z.SetThermalReliefSpokeWidth(mm(0.35))
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((0.3, 0.3), (W - 0.3, 0.3), (W - 0.3, H - 0.3), (0.3, H - 0.3)):
        ol.Append(mm(OX + x), mm(OY + y))
    board.Add(z)
    return z


def rf_routes(board):
    """Hand routes of both RF chains. Returns list of (path, net) for fencing."""
    paths = []
    for b, sma, dc, f2, f1, mod in (("V", "J101", "DC101", "FL102", "FL101", "U101"),
                                    ("U", "J201", "DC201", "FL202", "FL201", "U201")):
        xs, ys, n_ant = pad_xy(board, sma, "1")
        x2, y2, _ = pad_xy(board, dc, "2")
        p1 = [(xs, ys), (x2, y2)]
        track(board, p1, n_ant)
        x1, y1, n_filt = pad_xy(board, dc, "1")
        fx3, fy3, _ = pad_xy(board, f2, "3")
        track(board, [(x1, y1), (fx3, fy3)], n_filt)
        fx1, fy1, n_mid = pad_xy(board, f2, "1")
        gx3, gy3, _ = pad_xy(board, f1, "3")
        track(board, [(fx1, fy1), (gx3, gy3)], n_mid)
        gx1, gy1, n_sa = pad_xy(board, f1, "1")
        ax, ay, _ = pad_xy(board, mod, "12")
        p4 = [(gx1, gy1), (gx1, ay), (ax, ay)]
        track(board, p4, n_sa)
        paths += [p1, [(x1, y1), (fx3, fy3)], [(fx1, fy1), (gx3, gy3)], p4]
        # coupler side ports: short stubs straight out of the coupler, rest by the router
    return paths


COUPLER_KEEPOUTS = []


def coupler_rect(board, ref):
    """Coupled-line section of a coupler (pads excluded), in mm board coordinates."""
    x1, y1, _ = pad_xy(board, ref, "1")
    x2, y2, _ = pad_xy(board, ref, "2")
    if abs(x1 - x2) < 0.01:      # vertical
        lo, hi = sorted((y1, y2))
        return (x1 - 2.5, lo - 0.7, x1 + 2.5, hi + 0.7)
    lo, hi = sorted((x1, x2))
    return (lo - 0.7, y1 - 2.5, hi + 0.7, y1 + 2.5)


def coupler_stubs(board, ref, length=1.25):
    """Short RF stubs leading the four coupled ports out of the coupler keepout."""
    x1, y1, _ = pad_xy(board, ref, "1")
    x2, y2, _ = pad_xy(board, ref, "2")
    vertical = abs(x1 - x2) < 0.01
    for num in ("3", "4", "5", "6"):
        x, y, net = pad_xy(board, ref, num)
        if vertical:
            d = 1 if x > x1 else -1
            end = (x + d * length, y)
        else:
            d = 1 if y > y1 else -1
            end = (x, y + d * length)
        track(board, [(x, y), end], net, width=W_RF)


def add_coupler_keepout(board, ref):
    x0, y0, x1, y1 = coupler_rect(board, ref)
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowCopperPour(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    z.SetLayer(pcbnew.F_Cu)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ol.Append(mm(OX + x), mm(OY + y))
    board.Add(z)


def vrf_trunk(board, fb, mod, width=1.0):
    """SA818 supply trunk: ferrite output -> via -> 1 mm track on In2 -> via -> module VBAT pad."""
    fx, fy, net = pad_xy(board, fb, "2")
    mx, my, _ = pad_xy(board, mod, "8")
    ax, ay = fx, fy - 1.3
    bx, by = mx, my - 2.6
    track(board, [(fx, fy), (ax, ay)], net, width=0.6)
    add_via(board, ax, ay, net, 0.6, 0.3)
    track(board, [(ax, ay), (ax, by), (bx, by)], net, width=width, layer=pcbnew.In2_Cu)
    add_via(board, bx, by, net, 0.6, 0.3)
    track(board, [(bx, by), (mx, my)], net, width=0.8)


def add_edge_keepouts(board, w=0.6):
    """No tracks/vias in a strip along the board edge (SMA areas excepted)."""
    strips = [(0, H - w, W, H), (0, 0, w, H), (W - w, 0, W, H),
              (0, 0, 19.5, w), (30.5, 0, 82.5, w), (93.5, 0, W, w)]
    for x0, y0, x1, y1 in strips:
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowCopperPour(False)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET()
        for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
            ls.AddLayer(l)
        z.SetLayerSet(ls)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ol.Append(mm(OX + x), mm(OY + y))
        board.Add(z)


def prep():
    write_project_rules()
    board = pcbnew.LoadBoard(PCB)
    # expects a freshly placed board from build_pcb.py (no tracks or zones yet)
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    board.SetLayerName(pcbnew.In1_Cu, "In1.Cu")
    gnd = board.FindNet("GND")
    paths = rf_routes(board)
    for dc in ("DC101", "DC201"):
        coupler_stubs(board, dc)
        add_coupler_keepout(board, dc)
    add_edge_keepouts(board)
    vrf_trunk(board, "FB3", "U101")
    vrf_trunk(board, "FB4", "U201")
    print("GND fan-out before routing:", gnd_fanout(board))
    nv = 0  # fence vias are added after routing (finish), so the router never collides with them
    # planes: In1 solid GND (RF reference); outer layers and In2 get GND fill after routing
    # only the In1 plane goes to the autorouter; outer/In2 GND fills would look like full-layer obstacles
    add_zone(board, pcbnew.In1_Cu, gnd, 0)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(PCB)
    os.makedirs(OUT, exist_ok=True)
    dsn = os.path.join(OUT, "board.dsn")
    ok = pcbnew.ExportSpecctraDSN(board, dsn)
    fix_dsn(dsn)
    print(f"prep: RF routed, {nv} fence vias, DSN export {'ok' if ok else 'FAILED'}")


def fix_dsn(path):
    """Make the DSN autorouter friendly.

    - The In1 GND plane is replaced by a wire keepout: no traces on In1, but vias may pass
      (Freerouting treats a plane as a solid obstacle for other nets' vias).
    - GND is removed from the routed nets: GND pads get their own vias afterwards.
    - Hand-routed RF wires are protected so the router keeps them.
    """
    import re
    s = open(path).read()
    # drop In1 from the router's view entirely: layer, plane and every per-layer shape/keepout on it
    sys.path.insert(0, HERE)
    from kisexp import parse, dump
    s = s.replace('(string_quote ")', "(string_quote QUOTECHAR)")
    tree = parse(s)[0]

    def on_in1(node):
        if not isinstance(node, list) or not node:
            return False
        if node[0] == "layer" and len(node) > 1 and node[1] == "In1.Cu":
            return True
        if node[0] in ("shape", "keepout", "plane", "via_keepout", "wire_keepout"):
            return any(isinstance(c, list) and len(c) > 1 and c[1] == "In1.Cu" for c in node)
        return False

    def netname(node):
        for c in node:
            if isinstance(c, list) and c and c[0] == "net" and len(c) > 1:
                return c[1].strip('"')
        return None

    def prune(node):
        out = []
        for c in node:
            if on_in1(c):
                continue
            if isinstance(c, list) and c:
                if c[0] == "net" and len(c) > 1 and c[1].strip('"') in NOT_ROUTED and any(
                        isinstance(x, list) and x and x[0] == "pins" for x in c):
                    continue  # GND is not routed: planes + fan-out vias (kept below as fixed copper)
                if c[0] in ("via", "wire") and netname(c) in NOT_ROUTED:
                    c = [["type", "protect"] if isinstance(x, list) and x and x[0] == "type" else x for x in c]
                if c[0] == "class":
                    c = [x for x in c if isinstance(x, list) or x.strip('"') not in NOT_ROUTED]
                if c[0] == "wire" and any(k in (netname(c) or "") for k in ("RF_", "CPL_")):
                    c = [["type", "protect"] if isinstance(x, list) and x and x[0] == "type" else x for x in c]
                c = prune(c)
            out.append(c)
        return out
    s = dump(prune(tree)).replace("(string_quote QUOTECHAR)", '(string_quote ")')
    open(path, "w").write(s)


def stitch(board, step=5.0):
    """Sprinkle GND stitching vias on a grid wherever there is room."""
    gnd = board.FindNet("GND")
    obs = obstacles(board)
    for v in board.GetTracks():
        if v.GetClass() == "PCB_VIA":
            p = v.GetPosition()
            x, y = pcbnew.ToMM(p.x) - OX, pcbnew.ToMM(p.y) - OY
            obs.append((x - 0.3, y - 0.3, x + 0.3, y + 0.3))
    n = 0
    y = 2.0
    while y < H - 1:
        x = 2.0
        while x < W - 1:
            if via_ok(x, y, obs, clear=0.35):
                add_via(board, x, y, gnd)
                obs.append((x - 0.25, y - 0.25, x + 0.25, y + 0.25))
                n += 1
            x += step
        y += step
    return n


def obstacles_all(board):
    """Pads, tracks (as thin segments sampled into boxes) and vias, in mm."""
    obs = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            b = p.GetBoundingBox()
            obs.append((pcbnew.ToMM(b.GetLeft()) - OX, pcbnew.ToMM(b.GetTop()) - OY,
                        pcbnew.ToMM(b.GetRight()) - OX, pcbnew.ToMM(b.GetBottom()) - OY))
        if fp.GetReference() in ("U101", "U201"):
            b = fp.GetBoundingBox(False, False)
            obs.append((pcbnew.ToMM(b.GetLeft()) - OX, pcbnew.ToMM(b.GetTop()) - OY,
                        pcbnew.ToMM(b.GetRight()) - OX, pcbnew.ToMM(b.GetBottom()) - OY))
    for ref in ("DC101", "DC201"):
        obs.append(coupler_rect(board, ref))
    for t in board.GetTracks():
        w = pcbnew.ToMM(t.GetWidth()) / 2
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            x, y = pcbnew.ToMM(p.x) - OX, pcbnew.ToMM(p.y) - OY
            obs.append((x - w, y - w, x + w, y + w))
            continue
        a, b = t.GetStart(), t.GetEnd()
        x0, y0 = pcbnew.ToMM(a.x) - OX, pcbnew.ToMM(a.y) - OY
        x1, y1 = pcbnew.ToMM(b.x) - OX, pcbnew.ToMM(b.y) - OY
        L = max(math.hypot(x1 - x0, y1 - y0), 1e-6)
        k = 0.0
        while k <= L:
            x, y = x0 + (x1 - x0) * k / L, y0 + (y1 - y0) * k / L
            obs.append((x - w, y - w, x + w, y + w))
            k += max(w, 0.1)
        obs.append((x1 - w, y1 - w, x1 + w, y1 + w))
    return obs


def gnd_fanout(board, netname="GND"):
    """Give every SMD pad of a plane net a via right next to the pad (GND -> In1, VRF -> In2 zone)."""
    gnd = board.FindNet(netname)
    obs = obstacles_all(board)
    n = 0
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() != netname or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            c = p.GetPosition()
            cx, cy = pcbnew.ToMM(c.x) - OX, pcbnew.ToMM(c.y) - OY
            b = p.GetBoundingBox()
            hx = (pcbnew.ToMM(b.GetWidth())) / 2
            hy = (pcbnew.ToMM(b.GetHeight())) / 2
            # obstacles without this pad itself
            own = (cx - hx - 0.01, cy - hy - 0.01, cx + hx + 0.01, cy + hy + 0.01)
            local = [o for o in obs if not (o[0] >= own[0] and o[1] >= own[1] and o[2] <= own[2] and o[3] <= own[3])]
            done = False
            for d, vd, vh in ((0.55, 0.5, 0.25), (0.8, 0.5, 0.25), (1.1, 0.5, 0.25),
                              (0.5, 0.45, 0.2), (0.8, 0.45, 0.2), (1.2, 0.45, 0.2), (1.6, 0.45, 0.2)):
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
                    x = cx + dx * (hx + d)
                    y = cy + dy * (hy + d)
                    if not via_ok(x, y, local, r=vd / 2, clear=0.2):
                        continue
                    # the short connecting track must not touch other copper either
                    mx, my = (cx + x) / 2, (cy + y) / 2
                    if dx and dy:
                        continue
                    seg_ok = all(not (o[0] - 0.3 < mx < o[2] + 0.3 and o[1] - 0.3 < my < o[3] + 0.3) for o in local
                                 if not (o[0] <= cx <= o[2] and o[1] <= cy <= o[3]))
                    if not seg_ok and d > 0.6:
                        continue
                    add_via(board, x, y, gnd, vd, vh)
                    track(board, [(cx, cy), (x, y)], gnd, width=0.25)
                    obs.append((x - 0.25, y - 0.25, x + 0.25, y + 0.25))
                    n += 1
                    done = True
                    break
                if done:
                    break
    return n


def import_ses(board, path):
    """Minimal Specctra session importer (KiCad 7 python cannot import SES without the GUI).

    Wires of hand-routed RF nets are skipped: they are already on the board.
    """
    sys.path.insert(0, HERE)
    from kisexp import parse, find, find1
    root = parse(open(path).read().replace('(string_quote ")', ""))[0]
    routes = find1(root, "routes")
    res = find1(routes, "resolution")
    scale = 1.0 / (1000.0 * float(res[2])) if res else 1.0 / 10000.0   # units -> mm
    layers = {"F.Cu": pcbnew.F_Cu, "In1.Cu": pcbnew.In1_Cu, "In2.Cu": pcbnew.In2_Cu, "B.Cu": pcbnew.B_Cu}
    nw = nv = 0
    for net in find(find1(routes, "network_out"), "net"):
        name = net[1].strip('"')
        ni = board.FindNet(name)
        if ni is None:
            print("unknown net in SES:", name)
            continue
        for w in find(net, "wire"):
            path_ = find1(w, "path")
            if any(isinstance(x, list) and x[:2] == ["type", "protect"] for x in w):
                continue  # hand-routed wire, already on the board
            layer, width = path_[1], float(path_[2]) * scale
            xy = [float(v) * scale for v in path_[3:] if not isinstance(v, list)]
            pts = [(xy[i] - OX, -xy[i + 1] - OY) for i in range(0, len(xy) - 1, 2)]
            track(board, pts, ni, width=width, layer=layers[layer])
            nw += len(pts) - 1
        for v in find(net, "via"):
            if any(isinstance(x, list) and x[:2] == ["type", "protect"] for x in v):
                continue
            ps = v[1].strip('"')
            x, y = float(v[2]) * scale - OX, -float(v[3]) * scale - OY
            dia, drill = (0.6, 0.3) if "600" in ps else (0.5, 0.25)
            add_via(board, x, y, ni, dia, drill)
            nv += 1
    return nw, nv


def set_outline(z, pts):
    ol = z.Outline()
    ol.RemoveAllContours()
    ol.NewOutline()
    for x, y in pts:
        ol.Append(mm(OX + x), mm(OY + y))


def stitch_islands(board):
    """Every separate piece of an outer-layer GND fill gets at least one via to In1."""
    gnd = board.FindNet("GND")
    obs = obstacles_all(board)
    n = 0
    for i in range(board.GetAreaCount()):
        z = board.GetArea(i)
        if z.GetIsRuleArea() or z.GetNetname() != "GND" or z.GetLayer() not in (pcbnew.F_Cu, pcbnew.B_Cu):
            continue
        polys = z.GetFilledPolysList(z.GetLayer())
        for k in range(polys.OutlineCount()):
            ol = polys.Outline(k)
            bb = ol.BBox()
            x0, y0 = pcbnew.ToMM(bb.GetLeft()) - OX, pcbnew.ToMM(bb.GetTop()) - OY
            x1, y1 = pcbnew.ToMM(bb.GetRight()) - OX, pcbnew.ToMM(bb.GetBottom()) - OY
            # does it already contain a GND via?
            has = False
            for t in board.GetTracks():
                if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND" and ol.PointInside(t.GetPosition()):
                    has = True
                    break
            if has:
                continue
            done = False
            y = y0 + 0.4
            while y < y1 and not done:
                x = x0 + 0.4
                while x < x1 and not done:
                    p = pt(x, y)
                    m = 0.3
                    if ol.PointInside(p) and ol.PointInside(pt(x + m, y)) and ol.PointInside(pt(x - m, y)) \
                            and ol.PointInside(pt(x, y + m)) and ol.PointInside(pt(x, y - m)) \
                            and via_ok(x, y, obs, r=0.225, clear=0.15):
                        add_via(board, x, y, gnd, 0.45, 0.2)
                        obs.append((x - 0.25, y - 0.25, x + 0.25, y + 0.25))
                        n += 1
                        done = True
                    x += 0.15
                y += 0.15
    return n


def ep_ties(board):
    """Tie the GND pins of the TPS63001 to its exposed pad with short F.Cu tracks."""
    fp = board.FindFootprintByReference("U3")
    ep = [p for p in fp.Pads() if p.GetNumber() == "11" and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    if not ep:
        ep = [p for p in fp.Pads() if p.GetNumber() == "11"]
    c = fp.GetPosition()
    cx, cy = pcbnew.ToMM(c.x) - OX, pcbnew.ToMM(c.y) - OY
    gnd = board.FindNet("GND")
    n = 0
    for p in fp.Pads():
        if p.GetNumber() in ("3", "9"):
            v = p.GetPosition()
            x, y = pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY
            d = 1 if cx > x else -1
            track(board, [(x + d * 0.15, y), (cx - d * 0.3, y)], gnd, width=0.2)
            n += 1
    return 0


def bridge_orphan_gnd_pads(board, reach=6.0):
    """F.Cu GND fill pieces without a via: join their pad to the nearest GND via by a short track."""
    gnd = board.FindNet("GND")
    vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]
    z = [board.GetArea(i) for i in range(board.GetAreaCount())
         if not board.GetArea(i).GetIsRuleArea() and board.GetArea(i).GetNetname() == "GND"
         and board.GetArea(i).GetLayer() == pcbnew.F_Cu]
    if not z:
        return 0
    polys = z[0].GetFilledPolysList(pcbnew.F_Cu)
    obs = obstacles_all(board)
    n = 0
    for k in range(polys.OutlineCount()):
        ol = polys.Outline(k)
        if any(ol.PointInside(v.GetPosition()) for v in vias):
            continue
        # GND pads touching this fragment
        for fp in board.GetFootprints():
            for p in fp.Pads():
                if p.GetNetname() != "GND" or not p.IsOnLayer(pcbnew.F_Cu):
                    continue
                if not ol.PointInside(p.GetPosition()) and not ol.Collide(p.GetPosition(), mm(0.4)):
                    continue
                c = p.GetPosition()
                cx, cy = pcbnew.ToMM(c.x) - OX, pcbnew.ToMM(c.y) - OY
                best = None
                for v in vias:
                    vp = v.GetPosition()
                    vx, vy = pcbnew.ToMM(vp.x) - OX, pcbnew.ToMM(vp.y) - OY
                    d = math.hypot(vx - cx, vy - cy)
                    if d > reach or (best and d >= best[0]):
                        continue
                    pb = p.GetBoundingBox()
                    own = (pcbnew.ToMM(pb.GetLeft()) - OX - 0.05, pcbnew.ToMM(pb.GetTop()) - OY - 0.05,
                           pcbnew.ToMM(pb.GetRight()) - OX + 0.05, pcbnew.ToMM(pb.GetBottom()) - OY + 0.05)
                    ok = True
                    steps = max(2, int(d / 0.1))
                    for i in range(1, steps):
                        x = cx + (vx - cx) * i / steps
                        y = cy + (vy - cy) * i / steps
                        if own[0] <= x <= own[2] and own[1] <= y <= own[3]:
                            continue
                        if math.hypot(x - vx, y - vy) < 0.35:
                            continue
                        for o in obs:
                            if o[0] - 0.28 < x < o[2] + 0.28 and o[1] - 0.28 < y < o[3] + 0.28 and \
                                    not (o[0] <= vx <= o[2] and o[1] <= vy <= o[3]):
                                ok = False
                                break
                        if not ok:
                            break
                    if ok:
                        best = (d, vx, vy)
                if best:
                    track(board, [(cx, cy), (best[1], best[2])], gnd, width=0.25)
                    n += 1
                    break
    return n


def finish():
    board = pcbnew.LoadBoard(PCB)
    ses = os.path.join(OUT, "board.ses")
    nw, nv = import_ses(board, ses)
    print(f"SES import: {nw} track segments, {nv} vias")
    # the coupler keepouts only guided the autorouter; the copper rules handle the rest
    for z in [board.GetArea(i) for i in range(board.GetAreaCount())]:
        if z.GetIsRuleArea() and z.GetLayer() == pcbnew.F_Cu and not z.IsOnLayer(pcbnew.B_Cu):
            board.Remove(z)
    gnd = board.FindNet("GND")
    nf = 0
    # SA818 supplies: In2 copper areas under each radio, reached by vias next to every pad
    vrf_v = add_zone(board, pcbnew.In2_Cu, board.FindNet("VRF_V"), 2)
    set_outline(vrf_v, [(0.8, 21.0), (24.0, 21.0), (24.0, 73.0), (0.8, 73.0)])
    vrf_u = add_zone(board, pcbnew.In2_Cu, board.FindNet("VRF_U"), 2)
    set_outline(vrf_u, [(62.0, 21.0), (99.2, 21.0), (99.2, 73.0), (62.0, 73.0)])
    nf += gnd_fanout(board, "VRF_V") + gnd_fanout(board, "VRF_U")
    obs = obstacles_all(board)
    paths = []
    for b, sma, dc, f2, f1, mod in (("V", "J101", "DC101", "FL102", "FL101", "U101"),
                                    ("U", "J201", "DC201", "FL202", "FL201", "U201")):
        paths.append([pad_xy(board, sma, "1")[:2], pad_xy(board, dc, "2")[:2]])
        paths.append([pad_xy(board, dc, "1")[:2], pad_xy(board, f1, "1")[:2]])
    obs += [coupler_bbox(board, "DC101"), coupler_bbox(board, "DC201")]
    nv = sum(fence(board, p, gnd, obs) for p in paths)
    nv += ep_ties(board)
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu):
        add_zone(board, layer, gnd, 0)
    n = stitch(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    n += stitch_islands(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    n += bridge_orphan_gnd_pads(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    print(f"fan-out vias: {nf}, RF fence vias: {nv}")
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(PCB)
    rep = os.path.join(OUT, "drc.txt")
    pcbnew.WriteDRCReport(board, rep, pcbnew.EDA_UNITS_MILLIMETRES, True)
    print(f"finish: {n} stitching vias, DRC report -> {rep}")


if __name__ == "__main__":
    {"prep": prep, "finish": finish}[sys.argv[1]]()
